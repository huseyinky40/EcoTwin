# Demo rehberi (sunum günü)

## Linkler

- **Wokwi projesi (ESP32):** https://wokwi.com/projects/483479621668857857
- **Panel:** http://localhost:8501 (demo çalışırken açılır)

## Sunumdan önce (5 dakika)

1. Bilgisayarda ağır programları kapat. Arka planda başka bir iş çalışırsa yapay zekâ geride kalır.
2. İnternet bağlantısını kontrol et. Wokwi internetsiz çalışmaz.
3. Terminali proje klasöründe aç ve demoyu başlat:
   ```bash
   ./run_demo.sh
   ```
   Terminali kapatma, demo bu pencerede çalışır.
4. Chrome'da **iki ayrı pencere** aç (Cmd + N; sekme değil):
   - **Sol pencere:** Wokwi projesi (yukarıdaki link)
   - **Sağ pencere:** panel, http://localhost:8501
5. Wokwi'de yeşil **▶** butonuna bas. Alttaki ekranda `Connecting to MQTT... connected` yazısını bekle. İlk derleme 30–60 saniye sürebilir.

## Demo sırasında

Demo Pazartesi 07:30'dan başlar. Bir simülasyon günü gerçekte yaklaşık 2,5 dakika sürer.

| Zaman (simülasyon) | Ne gösterilir |
|---|---|
| 07:30–10:00 | **Ön ısıtma:** Odalardaki yapay zekâ çubuğu %70'i geçince EcoTwin, insanlar gelmeden odayı ısıtıyor. Sağdaki "What EcoTwin did" listesinde "R5 AI pre-heat" kararları görünür. |
| Gün içinde | **Kurallar:** pencere açılınca klima kapanıyor (R3), gün ışığı yeterliyse ışık sönüyor (R2), oda boşalınca ışık ve klima kapanıyor (R1). |
| Her an | **Üst şerit:** günün 24 saati, elektrik fiyatının rengiyle. Siyah ibre şu anki saat; yeşil noktalar EcoTwin'in karar verdiği anlar. |
| 17:00 | **Esnek yük planı:** Araç şarjı, termosifon ve bulaşık makinesi pahalı akşam saatlerinden ucuz gece saatlerine kaydırılıyor. "Flexible loads tonight" bölümünde planlanan maliyet ve kazanç görünür. |

**Wokwi kartında iki bölüm var:**
- **Sağdaki LED paneli (9 oda) = ayna:** Sanal binadaki Office 1–6, Meeting A, Meeting B ve Lab'ın ışığını (sarı LED) ve klimasını (mavi LED) kendiliğinden takip eder. Sen dokunmasan da gün boyu yanıp söner.
- **Soldaki sensörlü oda = binadaki Manager odası:** Wokwi çalışırken Manager odasının hareket sensörü ve penceresi Wokwi'dekiler olur; o odada sanal insan yoktur, insan sensöre tıklayan sensin. Kararı binadaki EcoTwin verir, sonuç Wokwi'deki "Manager" (sarı) ve "AC" (mavi) LED'lerine geri gelir. Panelin kat planında oda "Manager (Wokwi)" diye görünür. Wokwi kapanınca 10 saniye içinde oda yine normal simüle edilir.

**Wokwi gösterimi (istediğin an):**
1. Wokwi'de soldaki **hareket sensörüne** (beyaz kubbeli parça) tıkla, **Simulate motion** butonuna bas.
2. Aynı saniyede panelin kat planında **Manager (Wokwi)** odası dolu görünür. EcoTwin oda karanlıksa ışığı, soğuksa klimayı açar (R4 Arrival). Wokwi'deki sarı ve mavi LED'ler de yanar.
3. Kişi son hareketten sonra 15 saniye odada sayılır. Sonra EcoTwin binadaki gibi önce ışığı, biraz sonra klimayı kapatır (R1 Empty room).
4. Klima açıkken **pencere anahtarını** kaydır: binadaki Manager odasının penceresi açılır, EcoTwin klimayı kapatır (R3).
5. Not: Binada saat hızlı aktığı için (1 gerçek saniye = 10 simülasyon dakikası) 15 saniye binada yaklaşık 2,5 saat demek. Ayrıca yapay zekâ bazen odayı önceden ısıtır (R5); bu da Wokwi'deki mavi LED'i yakar.

**Söylenecek cümle:** "Sağdaki LED'ler binadaki dokuz odanın canlı kopyası: EcoTwin bir odada klimayı açınca buradaki mavi LED de yanıyor. Soldaki oda binadaki Manager odası: şimdi odaya ben giriyorum, EcoTwin'in binada ne yaptığını ve kararın karta nasıl geri geldiğini izleyin. Kart sadece sensörleri okuyup gönderiyor ve gelen komutla röleleri çalıştırıyor. Kararları sunucudaki EcoTwin veriyor. Aynı kod gerçek bir ESP32 kartına da yüklenebilir."

## Dikkat

- **Wokwi penceresi ekranda açık kalsın.** Sekme arka plana geçerse simülasyon durur ve panel Wokwi odalarını "offline" gösterir.
- Demo bir sebeple aksarsa **yedek demo videosunu** aç.
- Demoyu bitirmek için terminalde **Ctrl + C** bas.
