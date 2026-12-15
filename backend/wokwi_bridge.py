"""Bridge between the Wokwi ESP32 unit and the local EcoTwin system.

The Wokwi simulator runs in the browser and can only reach brokers on the
internet, so the ESP32 talks to a public MQTT broker. This program copies
  public  <WOKWI_PREFIX>/<room>/telemetry  ->  local  ecotwin/<room>/telemetry
  local   ecotwin/<room>/cmd               ->  public <WOKWI_PREFIX>/<room>/cmd
for the Wokwi rooms only: the hands-on room sends telemetry; the mirror LEDs
(WK1-WK9) only receive commands.

Security note: the public broker is used only because the free Wokwi
simulator cannot reach a local broker. Incoming messages are validated before
they reach the system. A real deployment must use a private broker with TLS
and per-device credentials instead.

Usage: .venv/bin/python -m backend.wokwi_bridge
"""

from __future__ import annotations

import paho.mqtt.client as mqtt

from backend import config as C
from backend.validate import parse_telemetry

PUBLIC_HOST, PUBLIC_PORT = "broker.hivemq.com", 1883


def main() -> None:
    local = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="ecotwin-wokwi-bridge-local")
    public = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    def from_public(client, userdata, msg):
        try:
            forward(msg)
        except Exception as exc:           # never let one bad message stop the bridge
            print(f"Dropped message on {msg.topic}: {exc!r}", flush=True)

    def forward(msg):
        # The public broker has no authentication, so anyone could publish here.
        # Only well-formed messages whose topic and content match a Wokwi room pass.
        parts = msg.topic.split("/")
        t = parse_telemetry(msg.payload, C.DEVICE_ROOMS)
        if len(parts) == 3 and t is not None and parts[1] == t["room"]:
            local.publish(f"{C.TOPIC_ROOT}/{t['room']}/telemetry", msg.payload)

    def from_local(client, userdata, msg):
        room = msg.topic.split("/")[1]
        if room in C.DEVICE_ROOMS or room in C.DEVICE_MIRROR:
            public.publish(f"{C.WOKWI_PREFIX}/{room}/cmd", msg.payload, qos=1)
            if room in C.DEVICE_ROOMS:
                print(f"command -> Wokwi {room}: {msg.payload.decode()}", flush=True)

    def public_connected(client, userdata, flags, reason, props):
        client.subscribe(f"{C.WOKWI_PREFIX}/+/telemetry")
        print(f"Bridge connected to {PUBLIC_HOST} ({C.WOKWI_PREFIX}/#)", flush=True)

    def local_connected(client, userdata, flags, reason, props):
        client.subscribe(f"{C.TOPIC_ROOT}/+/cmd", qos=1)

    public.on_message, public.on_connect = from_public, public_connected
    local.on_message, local.on_connect = from_local, local_connected
    local.connect(C.BROKER_HOST, C.BROKER_PORT)
    public.connect(PUBLIC_HOST, PUBLIC_PORT, keepalive=30)
    local.loop_start()
    try:
        public.loop_forever()          # reconnects automatically
    except KeyboardInterrupt:
        pass
    finally:
        local.loop_stop()


if __name__ == "__main__":
    main()
