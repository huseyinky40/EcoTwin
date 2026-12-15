# EcoTwin

**IoT ve Yapay Zekâ Tabanlı Akıllı Bina Enerji Yönetim Sistemi**

EcoTwin, 10 odalı bir ofis katının dijital ikizidir. Sensör verisiyle odaların durumunu izler, boşa giden enerjiyi kurallarla durdurur, yapay zekâ ile insanların ne zaman geleceğini tahmin edip odayı önceden ısıtır ve bekleyebilen cihazları Türkiye'nin üç zamanlı tarifesine göre en ucuz saatlere kaydırır. Verdiği her kararı nedeniyle birlikte canlı bir panelde gösterir.

Proje, İstanbul Arel Üniversitesi *Mühendislikte Disiplinlerarası Proje* dersi için yapılmıştır (Aralık 2026). Donanım satın alınmamıştır, sistem tamamen simülasyondur: bina Python ile, ESP32 devresi Wokwi'de simüle edilir.

## Sonuçlar

Kasım ayında bir haftalık test, 10 farklı sanal binanın ortalaması:

| | Sistem yok | EcoTwin |
|---|---|---|
| Haftalık elektrik faturası | 1.512 TL | **979 TL (%35,3 tasarruf)** |
| En yüksek güç | 11,6 kW | **7,4 kW (%36 düşük)** |
| Kaçırılan termin (araç şarjı vb.) | – | **0** |

- **Bütün yıl:** yaklaşık 27.131 TL tasarruf (%37,6), 0,12 ton CO₂
- **Konfor:** Sadece kurallar kullanıldığında insanların soğukta veya sıcakta oturduğu saatler %66 artıyor. EcoTwin ise konforu sistemsiz binaya göre %15 iyileştiriyor.
- **Ön ısıtma modeli:** AUC 0,979, doğruluk %92,4
- **Doluluk tespiti (gerçek ofis verisi):** %97,9 ve %99,1, CO₂ sensörü olmadan

Ayrıntılar için final raporuna bakın: [EcoTwin_Final_Report.pdf](EcoTwin_Final_Report.pdf)

## Sistem nasıl çalışıyor

```
Cihaz                 İletişim             Beyin                          Uygulama
Wokwi ESP32 kartı ─┐                       Kayıt (SQLite)
                   ├─ MQTT (Mosquitto) ─── Kurallar R1–R5          ───── Canlı panel
Sanal ofis katı  ──┘   + Wokwi köprüsü     3 yapay zekâ modeli             (Streamlit)
                                           MILP tarife planı
```

- **Sanal bina:** 10 oda, dakika adımlı. İnsan davranışı gerçek ofis verilerinden (Aalborg ve Viyana), iklim MGM ve PVGIS'ten, ısıl model ISO 13790 ve TS 825'ten, konfor sınırı EN 16798-1'den, fiyatlar EPDK'dan alınmıştır. Beyin odadaki gerçek kişi sayısını görmez, sadece sensörleri görür.
- **Wokwi ESP32 kartı:** DHT22, PIR, LDR, pencere anahtarı ve iki röle. Kart binadaki Manager odasının sensörü gibi çalışır. 18 LED'lik panel ise diğer 9 odanın ışığını ve klimasını canlı gösterir. Proje: https://wokwi.com/projects/483479621668857857
- **Kurallar:**

| Kural | Ne yapar |
|---|---|
| R1 Boş oda | 15 dk hareket yoksa ışık, 40 dk hareket yoksa klima kapanır |
| R2 Gün ışığı | Masada 500 lüks gün ışığı varsa ışık kapanır |
| R3 Pencere | Klima açıkken pencere açılırsa klima kapanır |
| R4 Geliş | Wokwi odasına biri girince ışık ve klima açılır |
| R5 YZ ön ısıtma | Oda 90 dk içinde kullanılacaksa klima önceden açılır |

- **Yapay zekâ:** ön ısıtma için LightGBM sınıflandırıcı, kıpırdamadan oturan kişiyi yakalayan "ikinci görüş" modeli ve 24 saatlik enerji tahmini.
- **Tarife planı:** Her iş günü 17:00'de bir MILP modeli (PuLP) araç şarjını, termosifonu ve bulaşık makinesini terminlere ve 20 kW güç sınırına uyarak en ucuz saatlere yerleştirir.

## Klasör yapısı

| Klasör | İçerik |
|---|---|
| `simulator/` | Sanal bina, canlı simülasyon ve bütün deneyler (10 bina, bütün yıl, duyarlılık) |
| `backend/` | Beyin: kurallar, yapay zekâ modelleri (`models/` içinde eğitilmiş hâlleri), MILP planlayıcı, Wokwi köprüsü |
| `dashboard/` | Canlı panel (Streamlit) |
| `firmware/` | Wokwi ESP32 devresi ve Arduino kodu |
| `ml/` | Gerçek veri deneyleri ve analizler. `outputs/` içinde rapordaki bütün sonuçlar ve grafikler var |
| `report/final/` | Final raporunun LaTeX kaynağı |
| `presentation/` | Sunum, konuşma metni ve demo rehberi |

## Çalıştırma

macOS (Apple Silicon) ve Python 3.13 ile test edilmiştir.

```bash
brew install mosquitto
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run_demo.sh
```

Panel http://localhost:8501 adresinde açılır. Wokwi kartını bağlamak için Wokwi projesini açıp ▶ butonuna basın. Durdurmak için terminalde `Ctrl + C`.

`./run_demo.sh 2` yazarsanız simülasyon daha yavaş akar (varsayılan hız 10, yani 1 gerçek saniye = 10 simülasyon dakikası).

Deneyleri yeniden çalıştırmak için örneğin:

```bash
.venv/bin/python -m simulator.experiments   # 10 binalık Kasım testi
.venv/bin/python -m simulator.seasons       # bütün yıl
```

Gerçek veri setleri depoya konmamıştır, `ml/download_data.py` ile indirilir.

## Ekip

| | Bölüm | Görev |
|---|---|---|
| Hüseyin Kaya | Bilgisayar Müh. ve Elektrik-Elektronik Müh. (çift anadal) | IoT, ESP32 devresi ve yazılımı, MQTT, sistem entegrasyonu |
| Ada Şevval Sari | Bilgisayar Müh. | Yapay zekâ modelleri, beyin, panel |
| Burak Değirmenci | Endüstri Müh. | Optimizasyon modeli, maliyet analizi, proje planı |

Danışman: Dr. Öğr. Üyesi Mert Yağcıoğlu · İstanbul Arel Üniversitesi, Mühendislik Fakültesi
