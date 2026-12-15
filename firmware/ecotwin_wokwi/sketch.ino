// EcoTwin - ESP32 firmware (runs in the Wokwi simulator and on a real ESP32 board).
//
// The board has two jobs:
//   1. Hands-on room (Room 10 = the Manager room of the virtual building):
//      real sensors and relays. Its motion sensor and window switch are used
//      as the sensors of the Manager room; EcoTwin's decisions for that room
//      come back to its relays.
//      * every 2 s (and at once when motion or the window changes) it sends
//        the sensor values to             <PREFIX>/WK10/telemetry
//      * it switches the light and AC relays when the EcoTwin back end sends
//        a command to                     <PREFIX>/WK10/cmd   e.g. {"light":1}
//   2. LED panel for rooms 1-9 of the virtual building: one yellow (light) and
//      one blue (AC) LED per room, driven by three 74HC595 shift registers.
//      The back end sends their state to <PREFIX>/WK1/cmd ... <PREFIX>/WK9/cmd.
// All decisions are taken by the EcoTwin back end, not on the board.

#include <WiFi.h>
#include <PubSubClient.h>
#include "DHTesp.h"

const char* WIFI_SSID = "Wokwi-GUEST";       // Wokwi's simulated Wi-Fi
const char* WIFI_PASS = "";
const char* BROKER    = "broker.hivemq.com"; // public MQTT broker
const int   PORT      = 1883;
const char* PREFIX    = "ecotwin-hk7q4m";    // must match WOKWI_PREFIX in backend/config.py

// Hands-on room (linked to the Manager room, R10, by the back end)
const char* ROOM      = "WK10";
const int PIN_DHT     = 16;   // temperature / humidity
const int PIN_PIR     = 27;   // motion
const int PIN_LDR     = 34;   // light sensor (analogue, ADC1)
const int PIN_WIN     = 25;   // window switch (HIGH = open)
const int PIN_LIGHT   = 23;   // relay: room light
const int PIN_AC      = 19;   // relay: air conditioner
const float LAMP_LUX  = 300;  // light added by the room lamp (as a real LDR would see it)

// LED panel: rooms 1-9, bit 2*(room-1) = light, bit 2*(room-1)+1 = AC
const int N_PANEL     = 9;
const int PIN_SR_DATA = 13;   // 74HC595 DS
const int PIN_SR_CLK  = 18;   // 74HC595 SHCP
const int PIN_SR_LATCH = 5;   // 74HC595 STCP
uint32_t panel = 0;

DHTesp dht;
bool lightOn = false, acOn = false;
int lastMotion = -1, lastWindow = -1;
float tempC = NAN, humid = NAN;    // last good DHT22 reading
unsigned long lastDhtRead = 0, lastSend = 0;

WiFiClient net;
PubSubClient mqtt(net);

float readLux() {
  // Conversion for the Wokwi photoresistor module (see Wokwi docs).
  const float GAMMA = 0.7, RL10 = 50;
  float voltage = analogRead(PIN_LDR) / 4095.0 * 3.3;
  if (voltage >= 3.29) return 0;
  float resistance = 2000 * voltage / (1 - voltage / 3.3);
  return pow(RL10 * 1e3 * pow(10, GAMMA) / resistance, 1 / GAMMA);
}

void applyRelays() {
  digitalWrite(PIN_LIGHT, lightOn ? HIGH : LOW);
  digitalWrite(PIN_AC, acOn ? HIGH : LOW);
}

void applyPanel() {
  // The last byte shifted out ends up in the first chip (Q0-Q7 = bits 0-7).
  digitalWrite(PIN_SR_LATCH, LOW);
  for (int chip = 2; chip >= 0; chip--)
    shiftOut(PIN_SR_DATA, PIN_SR_CLK, MSBFIRST, (panel >> (8 * chip)) & 0xFF);
  digitalWrite(PIN_SR_LATCH, HIGH);
}

void fmt(char* out, size_t n, float v) {   // JSON number or null
  if (isnan(v)) snprintf(out, n, "null"); else snprintf(out, n, "%.1f", v);
}

void sendRoom() {
  char t[12], h[12];
  fmt(t, sizeof(t), tempC);
  fmt(h, sizeof(h), humid);
  float lux = readLux() + (lightOn ? LAMP_LUX : 0);
  char topic[64], payload[200];
  snprintf(topic, sizeof(topic), "%s/%s/telemetry", PREFIX, ROOM);
  snprintf(payload, sizeof(payload),
           "{\"room\":\"%s\",\"temp\":%s,\"rh\":%s,\"lux\":%.0f,\"motion\":%d,"
           "\"window\":%d,\"light\":%d,\"ac\":%d}",
           ROOM, t, h, lux, digitalRead(PIN_PIR), digitalRead(PIN_WIN), lightOn, acOn);
  mqtt.publish(topic, payload);
  Serial.println(payload);
}

// Reads the value after "key": in a small JSON text, returns -1 if missing.
int jsonInt(const char* json, const char* key) {
  const char* p = strstr(json, key);
  if (!p) return -1;
  p = strchr(p, ':');
  if (!p) return -1;
  p++;
  while (*p == ' ') p++;
  return (*p >= '0' && *p <= '9') ? *p - '0' : -1;
}

// Called by the MQTT library for every command from the back end.
void onCommand(char* topic, byte* payload, unsigned int len) {
  char msg[100];
  len = len < sizeof(msg) - 1 ? len : sizeof(msg) - 1;
  memcpy(msg, payload, len);
  msg[len] = 0;
  int l = jsonInt(msg, "\"light\"");
  int a = jsonInt(msg, "\"ac\"");

  // topic is <PREFIX>/<room>/cmd: take the room name between the two slashes
  char room[16] = "";
  const char* s = strchr(topic, '/');
  const char* e = s ? strchr(s + 1, '/') : NULL;
  if (!e || e - s - 1 >= (int)sizeof(room)) return;
  memcpy(room, s + 1, e - s - 1);
  room[e - s - 1] = 0;

  if (strcmp(room, ROOM) == 0) {                 // hands-on room: switch the relays
    if (l >= 0) lightOn = l;
    if (a >= 0) acOn = a;
    applyRelays();
    Serial.printf("Command for %s: %s\n", ROOM, msg);
    sendRoom();
    return;
  }
  int n = (strncmp(room, "WK", 2) == 0) ? atoi(room + 2) : 0;
  if (n >= 1 && n <= N_PANEL) {                  // LED panel: rooms 1-9 of the building
    int bit = 2 * (n - 1);
    if (l >= 0) panel = l ? panel | (1UL << bit) : panel & ~(1UL << bit);
    if (a >= 0) panel = a ? panel | (1UL << (bit + 1)) : panel & ~(1UL << (bit + 1));
    applyPanel();
  }
}

void connectMqtt() {
  while (!mqtt.connected()) {
    Serial.print("Connecting to MQTT... ");
    String id = "ecotwin-esp32-" + String((uint32_t)esp_random(), HEX);
    if (mqtt.connect(id.c_str())) {
      char topic[64];
      snprintf(topic, sizeof(topic), "%s/+/cmd", PREFIX);
      mqtt.subscribe(topic);                     // receive the back end's commands
      Serial.println("connected");
    } else {
      Serial.println("failed, retrying");
      delay(1000);
    }
  }
}

void setup() {
  Serial.begin(115200);
  dht.setup(PIN_DHT, DHTesp::DHT22);
  pinMode(PIN_PIR, INPUT);
  pinMode(PIN_WIN, INPUT);
  pinMode(PIN_LIGHT, OUTPUT);
  pinMode(PIN_AC, OUTPUT);
  pinMode(PIN_SR_DATA, OUTPUT);
  pinMode(PIN_SR_CLK, OUTPUT);
  pinMode(PIN_SR_LATCH, OUTPUT);
  applyRelays();
  applyPanel();
  Serial.print("Connecting to Wi-Fi");
  WiFi.begin(WIFI_SSID, WIFI_PASS, 6);
  while (WiFi.status() != WL_CONNECTED) {
    delay(250);
    Serial.print(".");
  }
  Serial.println(" connected");
  mqtt.setServer(BROKER, PORT);
  mqtt.setKeepAlive(60);           // simulation can run slower than real time
  mqtt.setSocketTimeout(30);
  mqtt.setCallback(onCommand);     // every incoming command goes to onCommand()
}

void loop() {
  if (!mqtt.connected()) connectMqtt();
  mqtt.loop();                     // checks for new commands and calls onCommand()
  if (millis() - lastDhtRead > 1200) {
    TempAndHumidity th = dht.getTempAndHumidity();
    if (!isnan(th.temperature)) tempC = th.temperature;
    if (!isnan(th.humidity)) humid = th.humidity;
    lastDhtRead = millis();
  }
  int m = digitalRead(PIN_PIR), w = digitalRead(PIN_WIN);
  bool changed = (m != lastMotion || w != lastWindow);
  lastMotion = m;
  lastWindow = w;
  if (changed || millis() - lastSend > 2000) {
    sendRoom();
    lastSend = millis();
  }
  delay(10);
}
