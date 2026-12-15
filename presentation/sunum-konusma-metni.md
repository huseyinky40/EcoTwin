# EcoTwin final sunumu: konuşma metni

Sunum en fazla 15 dakika. Sıra hiç değişmiyor. Önce Hüseyin, sonra Ada, en son Burak konuşuyor ve herkes kendi bölümünü ara vermeden bir kerede anlatıyor.

| Konuşmacı | Slaytlar | Süre |
|---|---|---|
| Hüseyin Kaya | 1–8 (giriş, sistem, IoT, sanal bina, canlı demo) | ~6 dk (2 dk'sı demo) |
| Ada Şevval Sari | 9–13 (kurallar, yapay zekâ, gerçek veri, öğrenilenler) | ~4,5 dk |
| Burak Değirmenci | 14–20 (tarife optimizasyonu, sonuçlar, sınırlar, sonuç) | ~4,5 dk |

**Sunumdan önce:**
- Sunumu **PowerPoint** ile aç. Keynote'ta grafikler görünmüyor.
- Wokwi projesini aç ve **▶** butonuna bas: https://wokwi.com/projects/483479621668857857
- Hüseyin konuşmaya başlarken demoyu **yavaş hızda** başlatın. Böylece demo slaytına gelindiğinde binada saat öğleden sonra olur ve demo sırasında saat 17:00'yi geçip akşam planı ekranda görünür.

```bash
./run_demo.sh 2
```

Metin konuşur gibi yazıldı. Virgülde kısa bir nefes alın, noktada durun. Her slaydın metni bitince **▶ Sonraki slayta geç** yazıyor, o anda slaytı ilerletin.

---

## Slayt 1 — Kapak (Hüseyin, ~15 sn)

Hocam merhaba. Biz Hüseyin, Ada ve Burak. Projemizin adı EcoTwin. Bu, IoT ve yapay zekâ tabanlı bir akıllı bina enerji yönetim sistemi. Projeyi üç farklı mühendislik bölümünden gelerek birlikte yaptık. Ben önce sistemin altyapısını anlatacağım, sonra da size canlı demoyu göstereceğim.

**▶ Sonraki slayta geç**

## Slayt 2 — Problem (Hüseyin, ~40 sn)

Binalar dünyadaki enerjinin yaklaşık yüzde otuzunu kullanıyor ve bu enerjinin bir kısmı boşa gidiyor. Mesela odada kimse yokken ışık ve klima açık kalıyor. Pencere açıkken klima çalışmaya devam ediyor. Araç şarjı ya da termosifon gibi cihazlar da genelde akşam, yani en pahalı saatte başlıyor.

Türkiye'deki üç zamanlı tarifeye bakarsak gece elektriğin kilovatsaati 2 lira 94 kuruş, gündüz 4 lira 38 kuruş, akşam puant saatinde ise 6 lira 17 kuruş. Yani akşam elektriği, gece elektriğinin iki katından daha pahalı. Bu yüzden bir bina sadece ne kadar enerji harcadığını değil, bu enerjiyi ne zaman harcadığını da yönetirse ciddi para kazanabilir.

**▶ Sonraki slayta geç**

## Slayt 3 — Soru ve hedefler (Hüseyin, ~35 sn)

Bizim araştırma sorumuz şuydu. Düşük maliyetli bir IoT ve yapay zekâ sistemi, insanların konforunu bozmadan bir ofisin enerji ve elektrik maliyetini düşürebilir mi, bunu yaparken de kararlarını açıklayabilir mi?

Ara raporda bunun için altı hedef koymuştuk. Sanal bir test ortamı kurmak, odada insan olup olmadığını anlamak, enerji tüketimini tahmin etmek, israfı durdurmak, bekleyebilen cihazları ucuz saatlere kaydırmak ve bütün kararları gösteren canlı bir panel yapmak. Bu altı hedefin hepsini karşıladık. Şimdi önce ben sistemi ve canlı demoyu anlatacağım, sonra Ada yapay zekâ kısmını, en son da Burak optimizasyonu ve sonuçları anlatacak.

**▶ Sonraki slayta geç**

## Slayt 4 — Bölüm 1: Sistem ve IoT altyapısı (Hüseyin, ~5 sn)

İlk bölümde sistemi nasıl kurduğumuzu anlatıyorum.

**▶ Sonraki slayta geç**

## Slayt 5 — Mimari (Hüseyin, ~45 sn)

Sistemimiz dört katmandan oluşuyor. En solda cihaz katmanı var. Burada Wokwi'de simüle ettiğimiz bir ESP32 kartı ve on odalı bir ofis katını dakika dakika simüle eden bir Python programı bulunuyor. Bu cihazlardan gelen veriler MQTT denen bir protokolle bir mesaj sunucusu üzerinden akıyor. Wokwi internetteki bir sunucuya bağlandığı için araya küçük bir köprü programı da yazdık.

Ortada sistemin beyni var. Beyin gelen verileri kaydediyor, kuralları ve yapay zekâ modellerini çalıştırıyor, gece için bir tarife planı yapıyor ve verdiği her kararı nedeniyle birlikte kaydediyor. En sağda da binayı canlı gösteren panelimiz var.

Burada önemli bir nokta var. Beyin sadece sensörlerin söylediğini görüyor ve odada gerçekte kaç kişi olduğunu asla bilmiyor, yani gerçek bir binadaki gibi çalışıyor. Ayrıca simülatörle beyin her dakika birbirini bekliyor. Böylece demo hızlı aksa bile komutlar gecikmiyor.

**▶ Sonraki slayta geç**

## Slayt 6 — Wokwi kartı (Hüseyin, ~40 sn)

Bu gördüğünüz Wokwi'deki devremiz. Soldaki sensörlü oda, sanal binamızdaki müdür odasına bağlı. Bu odada bir sıcaklık ve nem sensörü, bir hareket sensörü, bir ışık sensörü, bir pencere anahtarı ve ışıkla klimayı açıp kapatan iki röle var. Kartta hareket ya da pencere değişince binadaki o oda da değişiyor ve sistemin verdiği karar da geri gelip kartın rölelerini çalıştırıyor.

Sağdaki on sekiz LED ise binadaki diğer dokuz odanın ışığını ve klimasını canlı olarak gösteriyor. ESP32'de bu kadar LED için yeterli pin olmadığı için üç tane kaydırma yazmacı kullandık ve on sekiz LED'i sadece üç pinle sürdük. Kart iki saniyede bir veri gönderiyor ve hareket algılandıktan sonra bir saniye bile geçmeden röle tepki veriyor. Yazdığımız kod normal bir Arduino kodu, yani gerçek bir ESP32'ye de doğrudan yüklenebilir.

**▶ Sonraki slayta geç**

## Slayt 7 — Sanal bina (Hüseyin, ~55 sn)

Sanal binayı kurarken hiçbir sayıyı uydurmak istemedik. İnsanların sabah kaçta geldiğini, öğle arasına ne zaman çıktığını ve akşam kaçta gittiğini Danimarka'daki ofislerin beş yüz yirmi iki günlük gerçek verisinden aldık. Pencereyi açma ve ışığı açık bırakma davranışını da Viyana'daki ofislerin bir yıllık verisinden aldık. İstanbul'un iklimi Meteoroloji Genel Müdürlüğü'nden ve Avrupa Komisyonu'nun güneş veritabanından geliyor. Odanın nasıl ısınıp soğuduğu, hangi sıcaklıkta insanların rahat ettiği ve klimanın gücü ise uluslararası standartlara ve üretici verilerine dayanıyor. Kaynağını bulamadığımız birkaç değeri de varsayım olarak açıkça yazdık ve farklı değerlerle test ettik.

İlk sürümde bazı değerleri tahminle koymuştuk. Mesela ışığı açık bırakma oranını yüzde yirmi beş almıştık ama gerçek veride bu oran yüzde üç çıktı. Gerçek verilere geçince enerji tasarrufumuz yüzde on ikiden yüzde ikiye düştü. Bu daha küçük ama çok daha gerçekçi bir sonuç. Para tasarrufu ise yüksek kaldı, bunun nedenini de birazdan Burak anlatacak.

**▶ Sonraki slayta geç**

## Slayt 8 — Canlı demo (Hüseyin, ~2 dk)

Şimdi sistemi size canlı olarak gösteriyorum.

En üstteki şerit günün yirmi dört saatini gösteriyor. Renkler o saatteki elektrik fiyatını, siyah çizgi de şu anki saati gösteriyor. Şeritteki yeşil noktalar ise sistemin karar verdiği anlar.

Aşağıda binanın on odası var. Her odada kaç kişi olduğunu, sıcaklığı, ışığın, klimanın ve pencerenin durumunu görebiliyoruz. Her odanın altındaki çubuk da yapay zekânın bu odaya doksan dakika içinde birinin gelip gelmeyeceğine dair tahmini.

Sağ tarafta sistemin verdiği bütün kararlar listeleniyor ve her kararın yanında hangi kuralın bu kararı verdiği ve neden verdiği yazıyor. Mesela burada pencere açıldığı için ısıtma boşa gidecek diye klimanın kapatıldığını görüyoruz.

Şimdi Wokwi'deki odaya ben giriyormuşum gibi hareket sensörünü tetikliyorum. Bakın, panelde müdür odası doldu ve sistem oda karanlık olduğu için ışığı, soğuk olduğu için de klimayı açtı. Bu karar karta da geri geldi ve LED'ler yandı. Hareket bittikten sonra sistem önce ışığı, biraz sonra da klimayı kendisi kapatacak.

Saat beşi geçtiğinde de sistem gece için bir plan yapıyor ve araçların şarjını, termosifonu ve bulaşık makinesini ucuz gece saatlerine kaydırıyor.

Bu kararları veren beyni şimdi Ada anlatacak.

**▶ Sonraki slayta geç**

---

## Slayt 9 — Bölüm 2: Karar motoru ve yapay zekâ (Ada, ~10 sn)

Teşekkürler Hüseyin. Ben de sistemin beynini, yani kuralları ve yapay zekâ modellerini anlatacağım.

**▶ Sonraki slayta geç**

## Slayt 10 — Beş kural (Ada, ~45 sn)

Sistemimizin beyni beş kuralla çalışıyor. Birinci kural boş oda kuralı. Odada on beş dakika boyunca hareket olmazsa ışık, kırk dakika boyunca hareket olmazsa da klima kapanıyor. İkinci kural gün ışığı kuralı. Masaya yeterince gün ışığı geliyorsa ışığa gerek kalmıyor ve ışık kapanıyor. Üçüncü kural pencere kuralı. Klima çalışırken pencere açılırsa klima kapanıyor, pencere kapanınca da geri açılıyor. Dördüncü kural geliş kuralı. Wokwi'deki odaya biri girdiğinde ışık ve klima açılıyor. Beşinci kural ise yapay zekâ kuralı. Yapay zekâ bir odaya yakında birinin geleceğini tahmin ederse klimayı önceden açıp odayı ısıtıyor.

Sistemimiz bir kara kutu değil. Verdiği her karar nedeniyle ve tahmini kazancıyla birlikte kaydediliyor ve panelde görünüyor.

**▶ Sonraki slayta geç**

## Slayt 11 — Ön ısıtma modeli (Ada, ~60 sn)

Peki yapay zekâya neden ihtiyaç duyduk? Çünkü kurallar oda boşalınca klimayı hemen kapatıyor ve insan geri döndüğünde soğuk bir odaya giriyor. Bunu önlemek için birinin ne zaman geleceğini önceden tahmin etmemiz gerekiyordu.

Modelimiz tek bir soruya cevap veriyor. Bu oda önümüzdeki doksan dakika içinde kullanılacak mı? Bunun için LightGBM adında bir makine öğrenmesi modeli kullandık. Model saate, güne, odanın tipine, son hareketten bu yana ne kadar zaman geçtiğine ve odanın dün ve geçen hafta aynı saatte kullanılıp kullanılmadığına bakıyor. Modeli ilk iki haftanın verisiyle eğittik, üçüncü haftada en iyi karar eşiğini seçtik ve dördüncü haftada test ettik. Test ettiğimiz on binanın dokuzunu model daha önce hiç görmemişti.

Sonuçta modelin doğruluğu yüzde doksan iki virgül dört çıktı ve iki durumu birbirinden ayırma başarısını gösteren AUC değeri de sıfır virgül dokuz yüz yetmiş dokuz oldu. Model en çok son hareketten bu yana geçen süreye, saate ve güne bakıyor. Yani aslında bir insanın da tahmin yaparken bakacağı şeylere bakıyor.

**▶ Sonraki slayta geç**

## Slayt 12 — İkinci görüş, tahmin, gerçek veri (Ada, ~70 sn)

İkinci modelimize ikinci görüş adını verdik. Odada on beş dakika hareket olmadığında bu model ışığı kapatmadan önce şunu soruyor. Odada kıpırdamadan oturan biri olabilir mi? Bunun için de odadaki nem değişimine ve hareket geçmişine bakıyor. Gerçek ofislerde bu durum çok nadir görülüyor ama model bu durumların beşte birini yakaladı ve insanların karanlıkta kaldığı süreyi biraz azalttı.

Üçüncü modelimiz her gece yarısı ertesi günün yirmi dört saatlik enerji tüketimini tahmin ediyor. Bu modelin hatası basit bir tahmin yönteminin yaklaşık yarısı kadar ve ortalama sapması da uluslararası ASHRAE standardının sınırları içinde kalıyor. Gece planını yapan program bu tahmini, binanın güç sınırını aşmamak için kullanıyor.

Modellerimizi gerçek verilerle de kontrol ettik. Ara raporda gerçek bir ofisin verisinde, pahalı bir karbondioksit sensörü kullanmadan, odada insan olup olmadığını yüzde doksan sekiz ile doksan dokuz arasında bir doğrulukla bulmuştuk. Simülatörümüzün nem verisini gerçek ofisle karşılaştırdığımızda da nemi sekiz kat daha hızlı artırdığını fark ettik ve bunu gerçek veriye göre düzelttik. Ayrıca gerçek veri bize şunu da gösterdi. Odaya ucuz bir karbondioksit sensörü eklenirse insanları yakalama oranı yüzde altmış altıdan yüzde seksen sekize çıkıyor.

**▶ Sonraki slayta geç**

## Slayt 13 — Öğrendiklerimiz (Ada, ~50 sn)

Denediğimiz her şey işe yaramadı ve bunlardan da çok şey öğrendik. Mesela ön ısıtma ofislerde çok iyi çalıştı ama toplantı odalarında ısıtmanın yaklaşık yüzde kırkı boşa gitti, çünkü toplantılar rastgele saatlerde başlıyor. Toplantı odalarında ön ısıtmayı tamamen kapatmayı denedik ama bu sefer enerji kazanırken insanların konforu bozuldu, bu yüzden bu yöntemi kullanmadık. Bize göre doğru çözüm sistemi toplantı takvimine bağlamak.

Testler sırasında bazı hatalar da bulduk ve düzelttik. Mesela pencere kapandığında kıpırdamadan oturan biri soğukta kalabiliyordu, biz de kuralların sırasını değiştirerek bunu düzelttik. Cuma gecesi başlayan araç şarjları da haftalık hesaba girmiyordu. Bunu düzeltince haftalık sonuç dokuz yüz seksen iki değil dokuz yüz dokuz lira çıktı.

Peki bütün bunlar ne kadar para kazandırıyor? Bunu da Burak anlatacak.

**▶ Sonraki slayta geç**

---

## Slayt 14 — Bölüm 3: Optimizasyon ve sonuçlar (Burak, ~10 sn)

Teşekkürler Ada. Ben de optimizasyon modelimizi ve elde ettiğimiz sonuçları anlatacağım.

**▶ Sonraki slayta geç**

## Slayt 15 — Tarife optimizasyonu (Burak, ~50 sn)

Ofisimizde zamanı kaydırılabilen, yani bekleyebilen dört yük var. Bunlar iki şirket aracının şarjı, termosifon ve bulaşık makinesi. Bu cihazlar normalde mesai bitince, yani en pahalı saatte çalışmaya başlıyor.

Biz her iş günü saat beşte bir optimizasyon modeli kuruyoruz. Bu model karma tam sayılı doğrusal programlama denen bir yöntemle çalışıyor ve amacı toplam elektrik maliyetini en aza indirmek. Bunu yaparken de bazı kurallara uyuyor. Her cihaz sabah işe başlanana kadar işini bitirmiş olmalı, binanın toplam gücü yirmi kilovatı geçmemeli ve bulaşık makinesi yarıda kesilmeden çalışmalı. Model bu problemi bir saniyeden kısa sürede çözüyor.

Panelden bir gece örneği verirsek cihazlar hemen çalışmaya başlasaydı maliyet yüz doksan dokuz lira olacaktı. Planla birlikte bu maliyet doksan beş liraya düşüyor, çünkü bütün yükler ucuz gece saatlerine kaymış oluyor.

**▶ Sonraki slayta geç**

## Slayt 16 — Ana sonuç (Burak, ~55 sn)

Sistemi dört farklı durumda karşılaştırdık. Hiç sistem olmadığında, sadece kurallar olduğunda, kurallarla birlikte yapay zekâ olduğunda ve bunlara tarife planı da eklendiğinde, yani tam EcoTwin'de. Sonuç tek bir şanslı binaya bağlı olmasın diye de bu testi on farklı sanal binada tekrarladık.

Sonuçta haftalık elektrik faturası bin beş yüz on iki liradan dokuz yüz yetmiş dokuz liraya düştü. Bu yüzde otuz beş virgül üçlük bir tasarruf ve haftada beş yüz otuz üç lira demek. On binanın hepsinde de tasarruf sağlandı. Binanın en yüksek güç ihtiyacı on bir virgül altı kilovattan yedi virgül dört kilovata, yani yüzde otuz altı oranında düştü. Bunu yaparken de hiçbir aracın şarjı ya da hiçbir cihazın işi yetişmeden kalmadı. Paranın büyük kısmı tarife planından geliyor. Yani harcanan enerji neredeyse aynı kalıyor, sadece ucuz saatlere kayıyor.

**▶ Sonraki slayta geç**

## Slayt 17 — Enerji ve konfor, bütün yıl (Burak, ~55 sn)

Burada ilginç bir şey gördük. Sadece kuralları kullandığımızda en çok enerji tasarrufunu sağlıyoruz ama insanların soğukta ya da sıcakta oturduğu saatler yüzde altmış altı artıyor. Yapay zekâlı EcoTwin ise insanların konforunu hiç sistem olmayan binadan bile yüzde on beş daha iyi hâle getiriyor ve yine de enerji tasarrufu sağlıyor. Yani yapay zekâ, enerji kazandıran ama insanları üşüten bir sistemi, hem para kazandıran hem de konforu iyileştiren bir sisteme dönüştürüyor.

Sistemi bütün bir yıl boyunca da İstanbul'un her ayki iklimiyle çalıştırdık. Fatura tasarrufu her ay yüzde otuz iki ile yüzde kırk dört arasında kaldı. Bir yılda toplam yaklaşık yirmi yedi bin lira tasarruf ediliyor ve bu da yüzde otuz yedi virgül altı demek.

**▶ Sonraki slayta geç**

## Slayt 18 — Sağlamlık ve sınırlar (Burak, ~50 sn)

Sonuçlarımızın seçtiğimiz ayarlara bağlı olup olmadığını da test ettik. Kuralların ayarlarını değiştirdiğimizde tasarruf hep yüzde otuz beş ile otuz yedi arasında kaldı. Ayarlar daha çok insanların konforunu etkiliyor. Mesela ışığı beş dakikada kapatırsak insanlar haftada otuz dokuz dakika karanlıkta kalıyor, bu yüzden on beş dakikanın en iyi denge olduğunu gördük. Kaynağını bulamadığımız klimayı açık unutma oranını da yüzde beş, on ve on beş olarak denedik ve sonuç neredeyse hiç değişmedi. Sanal binamızı Enerji Bakanlığı'nın seksen gerçek ofis binasıyla da karşılaştırdık.

Sınırlarımızı da açıkça söylemek istiyoruz. Sistemimiz henüz gerçek bir binada denenmedi. Para tasarrufunun çoğu bekleyebilen cihazlardan geliyor. Gerçek bir binada sunucu ya da asansör gibi bizim modellemediğimiz yükler de olacağı için faturadaki tasarruf oranı daha küçük olacaktır.

**▶ Sonraki slayta geç**

## Slayt 19 — Süreç, sonuç, gelecek (Burak, ~50 sn)

Projemiz dört aşamada ilerledi. Ekim ve kasım aylarında literatürü taradık, gerçek verilerle ilk deneyleri yaptık ve ara raporu yazdık. Kasım sonunda simülatörü, kuralları, paneli ve Wokwi kartını kurduk. Aralık başında tarife planını, ikinci görüş modelini ve on binalık deneyleri ekledik. Aralık ortasında da sanal binayı gerçek kaynaklarla yeniden kurduk, Wokwi kartını binaya bağladık ve final raporunu yazdık.

Sonuç olarak koyduğumuz altı hedefin hepsini karşıladık. Elektrik faturası yüzde otuz beş düştü, en yüksek güç ihtiyacı yüzde otuz altı azaldı ve hiçbir cihazın işi yetişmeden kalmadı. Yapay zekâ da insanların konforunu iyileştirdi.

Bundan sonra kartı gerçek bir odaya kurmak, sistemi toplantı takvimine bağlamak, ucuz bir karbondioksit sensörü eklemek ve saatlik elektrik fiyatlarıyla güneş panellerini de planlamaya katmak istiyoruz.

**▶ Sonraki slayta geç**

## Slayt 20 — Teşekkürler (Burak, ~5 sn)

Dinlediğiniz için teşekkür ederiz hocam. Sorularınız varsa alabiliriz.

---

## Süre aşılırsa ne kısaltılır?

- **Hüseyin:** Slayt 7'de ikinci paragrafta sadece enerji tasarrufunun yüzde on ikiden yüzde ikiye düştüğünü söyle. Demoda saat beşteki gece planını atla, çünkü Burak bunu slayt 15'te zaten gösteriyor.
- **Ada:** Slayt 12'de enerji tahmini paragrafını tek cümleyle geç.
- **Burak:** Slayt 18'in ilk paragrafında sadece ilk ve son cümleyi söyle.
