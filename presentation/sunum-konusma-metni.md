# EcoTwin final sunumu: konuşma metni

Sunum en fazla 7 dakika ve ağırlığı canlı demoda. Sıra hiç değişmiyor. Önce Hüseyin, sonra Ada, en son Burak konuşuyor ve herkes kendi bölümünü ara vermeden bir kerede anlatıyor.

| Konuşmacı | Slaytlar | Süre |
|---|---|---|
| Hüseyin Kaya | 1–8 (giriş, sistem, canlı demo) | ~4,5 dk (3 dk'sı demo) |
| Ada Şevval Sari | 9–13 (kurallar, yapay zekâ) | ~1,25 dk |
| Burak Değirmenci | 14–20 (optimizasyon, sonuçlar) | ~1,25 dk |

**Sunumdan önce:**
- Sunumu **PowerPoint** ile aç. Keynote'ta grafikler görünmüyor.
- Wokwi projesini aç ve **▶** butonuna bas: https://wokwi.com/projects/483479621668857857
- Demoyu sunuma başlamadan hemen önce **normal hızda** başlatın. Giriş kısa olduğu için demo slaytına gelindiğinde binada saat öğleden sonra olur ve demo sırasında saat 17:00'yi geçip akşam planı ekranda görünür.

```bash
./run_demo.sh
```

Metin konuşur gibi yazıldı. Virgülde kısa bir nefes alın, noktada durun. Her slaydın metni bitince **▶ Sonraki slayta geç** yazıyor, o anda slaytı ilerletin. Bölüm giriş slaytlarında (4, 9 ve 14) bir cümle söyleyip hemen geçin.

---

## Slayt 1 — Kapak (Hüseyin, ~10 sn)

Hocam merhaba. Projemizin adı EcoTwin. Bu, IoT ve yapay zekâ tabanlı bir akıllı bina enerji yönetim sistemi. Önce sistemi kısaca anlatacağım, sonra da size canlı olarak göstereceğim.

**▶ Sonraki slayta geç**

## Slayt 2 — Problem (Hüseyin, ~20 sn)

Ofislerde enerjinin bir kısmı boşa gidiyor. Boş odada ışık ve klima açık kalıyor, pencere açıkken klima çalışıyor ve araç şarjı gibi cihazlar akşam en pahalı saatte başlıyor. Türkiye'de akşam elektriği gece elektriğinin iki katından pahalı. Yani bir bina enerjiyi ne zaman harcadığını da yönetirse ciddi para kazanabilir.

**▶ Sonraki slayta geç**

## Slayt 3 — Soru ve hedefler (Hüseyin, ~15 sn)

Bizim sorumuz şuydu. Ucuz bir IoT ve yapay zekâ sistemi, konforu bozmadan bir ofisin elektrik maliyetini düşürebilir mi? Ara raporda bunun için altı hedef koymuştuk ve altısını da karşıladık.

**▶ Sonraki slayta geç**

## Slayt 4 — Bölüm 1: Sistem ve IoT altyapısı (Hüseyin, ~3 sn)

Önce sistemi nasıl kurduğumuza bakalım.

**▶ Sonraki slayta geç**

## Slayt 5 — Mimari (Hüseyin, ~20 sn)

Solda Wokwi'deki ESP32 kartımız ve on odalı sanal ofis binamız var. Veriler MQTT ile ortadaki beyne gidiyor. Beyin kuralları ve yapay zekâyı çalıştırıp karar veriyor ve her kararı nedeniyle birlikte en sağdaki canlı panelde gösteriyor.

**▶ Sonraki slayta geç**

## Slayt 6 — Wokwi kartı (Hüseyin, ~15 sn)

Kartın solundaki sensörlü oda, binadaki müdür odasına bağlı. Sağdaki on sekiz LED de binadaki diğer dokuz odanın ışığını ve klimasını canlı gösteriyor. Kod normal Arduino kodu, yani gerçek bir ESP32'ye de yüklenebilir.

**▶ Sonraki slayta geç**

## Slayt 7 — Sanal bina (Hüseyin, ~15 sn)

Sanal binada hiçbir sayıyı uydurmadık. İnsan davranışını Danimarka ve Viyana'daki gerçek ofis verilerinden, iklimi Meteoroloji Genel Müdürlüğü'nden, fiziksel değerleri de standartlardan aldık.

**▶ Sonraki slayta geç**

## Slayt 8 — Canlı demo (Hüseyin, ~3 dk)

Şimdi sistemi canlı olarak gösteriyorum.

En üstteki şerit günün yirmi dört saatini gösteriyor. Renkler o saatteki elektrik fiyatı, siyah çizgi de şu anki saat. Şeritteki yeşil noktalar sistemin karar verdiği anlar.

Aşağıda binanın on odası var. Her odada kaç kişi olduğunu, sıcaklığı, ışığın, klimanın ve pencerenin durumunu görüyoruz. Her odanın altındaki çubuk da yapay zekânın bu odaya doksan dakika içinde birinin gelip gelmeyeceğine dair tahmini. Bu çubuk yüzde yetmişi geçince sistem insanlar gelmeden klimayı açıp odayı ısıtıyor.

Sağ tarafta sistemin verdiği bütün kararlar listeleniyor. Her kararın yanında hangi kuralın bu kararı verdiği ve neden verdiği yazıyor. Mesela burada pencere açıldığı için ısıtma boşa gidecek diye klimanın kapatıldığını görüyoruz. Pencere kapanınca da odada biri varsa klima geri açılıyor.

Şimdi Wokwi'deki karta bakalım. Sağdaki LED'ler binadaki dokuz odanın canlı kopyası. Sistem bir odada klimayı açınca buradaki mavi LED de yanıyor.

Şimdi bu odaya ben giriyormuşum gibi hareket sensörünü tetikliyorum. Bakın, panelde müdür odası doldu ve sistem oda karanlık olduğu için ışığı, soğuk olduğu için de klimayı açtı. Bu karar karta da geri geldi ve LED'ler yandı. Kart burada kendisi karar vermiyor, sadece sensörleri okuyup gönderiyor ve gelen komutu uyguluyor. Hareket bitince sistem önce ışığı, biraz sonra da klimayı kendisi kapatacak.

Şimdi de pencere anahtarını kaydırıp pencereyi açıyorum. Klima açıkken pencere açıldığı için sistem klimayı hemen kapattı.

Saat beşi geçti ve sistem gece için plan yaptı. Aşağıdaki bölümde araçların şarjı, termosifon ve bulaşık makinesi ucuz gece saatlerine kaydırılmış. Hemen çalışsalar maliyet ne olacaktı, planla ne kadar oldu, burada görüyoruz.

Bu kararları veren beyni şimdi Ada anlatacak.

**▶ Sonraki slayta geç**

---

## Slayt 9 — Bölüm 2: Karar motoru ve yapay zekâ (Ada, ~3 sn)

Teşekkürler Hüseyin.

**▶ Sonraki slayta geç**

## Slayt 10 — Beş kural (Ada, ~20 sn)

Beyin beş kuralla çalışıyor. Boş odada ışığı ve klimayı kapatıyor, gün ışığı yeterliyse ışığı kapatıyor, pencere açılınca klimayı kapatıyor, biri gelince ışığı ve klimayı açıyor. Beşinci kural da yapay zekâ ile klimayı önceden açmak.

**▶ Sonraki slayta geç**

## Slayt 11 — Ön ısıtma modeli (Ada, ~25 sn)

Yapay zekâya şu yüzden ihtiyaç duyduk. Kurallar oda boşalınca klimayı kapatıyor ve insan geri gelince soğuk bir odaya giriyor. Modelimiz bu odanın doksan dakika içinde kullanılıp kullanılmayacağını tahmin ediyor. Modelin hiç görmediği test haftasında doğruluk yüzde doksan iki çıktı.

**▶ Sonraki slayta geç**

## Slayt 12 — İkinci görüş, tahmin, gerçek veri (Ada, ~15 sn)

İki modelimiz daha var. Biri ışığı kapatmadan önce odada kıpırdamadan oturan biri var mı diye kontrol ediyor, diğeri de ertesi günün enerji tüketimini tahmin ediyor. Modellerimizi gerçek ofis verileriyle de kontrol ettik.

**▶ Sonraki slayta geç**

## Slayt 13 — Öğrendiklerimiz (Ada, ~10 sn)

Denediğimiz her şey işe yaramadı. Bazı yöntemleri test edip kullanmadık ve testlerde bulduğumuz hataları düzelttik.

**▶ Sonraki slayta geç**

---

## Slayt 14 — Bölüm 3: Optimizasyon ve sonuçlar (Burak, ~3 sn)

Teşekkürler Ada.

**▶ Sonraki slayta geç**

## Slayt 15 — Tarife optimizasyonu (Burak, ~20 sn)

Araç şarjı, termosifon ve bulaşık makinesi bekleyebilen cihazlar. Her akşam saat beşte bir optimizasyon modeli bu cihazları, sabaha yetişecek ve binanın güç sınırını aşmayacak şekilde en ucuz gece saatlerine yerleştiriyor.

**▶ Sonraki slayta geç**

## Slayt 16 — Ana sonuç (Burak, ~20 sn)

Sistemi on farklı sanal binada test ettik. Haftalık elektrik faturası bin beş yüz on iki liradan dokuz yüz yetmiş dokuz liraya, yani yüzde otuz beş düştü. En yüksek güç ihtiyacı da yüzde otuz altı azaldı.

**▶ Sonraki slayta geç**

## Slayt 17 — Enerji ve konfor, bütün yıl (Burak, ~15 sn)

Sadece kurallar insanları üşütüyordu ama yapay zekâ ile konfor da iyileşti. Bütün yıl boyunca çalıştırdığımızda yılda yaklaşık yirmi yedi bin lira tasarruf çıkıyor.

**▶ Sonraki slayta geç**

## Slayt 18 — Sağlamlık ve sınırlar (Burak, ~10 sn)

Ayarları değiştirince de sonuç hep yüzde otuz beş civarında kaldı. Sınırımız ise sistemin henüz gerçek bir binada denenmemiş olması.

**▶ Sonraki slayta geç**

## Slayt 19 — Süreç, sonuç, gelecek (Burak, ~10 sn)

Sonuç olarak altı hedefin hepsini karşıladık. Bundan sonra kartı gerçek bir odaya kurmak istiyoruz.

**▶ Sonraki slayta geç**

## Slayt 20 — Teşekkürler (Burak, ~5 sn)

Dinlediğiniz için teşekkür ederiz hocam. Sorularınız varsa alabiliriz.

---

## Süre aşılırsa ne kısaltılır?

- **Hüseyin:** Demoda pencere kısmını atla. Saat beşi henüz geçmediyse gece planı kısmını da atla, Burak slayt 15'te anlatıyor.
- **Ada:** Slayt 12 ve 13'ü tek cümleyle geç.
- **Burak:** Slayt 18 ve 19'u tek cümleyle geç.
