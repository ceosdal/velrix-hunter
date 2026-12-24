# Velrix Product Brief

Generated at: `2026-12-24T18:19:40.201418+00:00`

## Core direction
Velrix should evolve into a self-improving manufacturing operating system that researches, matches, prioritizes, handles objections, and generates product changes from real signals.

## Top product bets
### Otonom Kaynak Keşfi
Problem: Statik kaynak listeleri çabuk eskir ve yeni fırsatlar kaçırılır.
Solution: Sistem yeni kaynakları kendi bulur, skorlar ve watchlist oluşturur.
Metric: Yeni kaynak/hafta
Acceptance criteria:
- Yeni kaynak en az iki farklı public feed veya yerel veri dosyasından önerilebilir.
- Her kaynak için güven skoru, konu etiketi ve son görülme zamanı vardır.
- Kullanıcı watchlist çıktısını tek dosyada görebilir.

### Üretici-Alıcı Eşleştirme
Problem: Alıcı ihtiyacı ile üretici kapasitesi elle eşleşir ve zaman kaybı oluşur.
Solution: İhtiyaç ve kapasite skoru ile eşleşme önerileri üretir.
Metric: Eşleşme başına yanıt oranı
Acceptance criteria:
- Eşleşme skoru 0-100 arası hesaplanır.
- En az üç neden açıklaması üretilir.
- Aynı hedef tekrar işlenmez.

### ROI Hikâyesi
Problem: Ürün değerini sayı ile anlatmayan ekipler yatırım ve satışta zorlanır.
Solution: Saat, hata, gecikme ve maliyet kazanımını tek çatı altında raporlar.
Metric: Tahmini net fayda
Acceptance criteria:
- Tahmini kazanç TL veya EUR bazında ifade edilir.
- Ürün briefinde önce/sonra etkisi bulunur.
- Süreçler için insan diliyle anlatım sağlanır.

### Pilot Önceliklendirme
Problem: Tüm adaylar aynı öncelikte değerlendirilirse satış ve pilot döngüsü yavaşlar.
Solution: Trust, urgency ve match skorunu birleştirerek ilk 10 hedefi seçer.
Metric: Pilot dönüşüm oranı
Acceptance criteria:
- Pilot puanı 0-100 aralığında hesaplanır.
- Hedefler recommended_action ile sınıflanır.
- Kuyruk CSV ve md brief üretilir.

### Ürün Geri Besleme Döngüsü
Problem: Sahadan gelen sinyaller ürüne otomatik geri yazılmazsa öğrenme yavaşlar.
Solution: Telemetry ve outcome sinyallerini backlog maddelerine dönüştürür.
Metric: Backlog-to-release cycle time
Acceptance criteria:
- Her backlog maddesi bir kaynak kanıtı ile ilişkilidir.
- Öncelik ve sahiplik alanları bulunur.
- PRD ve aksiyon listesi otomatik üretilir.

## Evidence used
- files read: 6
- csv rows read: 31
- json objects observed: 40

## Next release commitments
- Prioritize source trust + pilot queue before broad automation.
- Keep outreach trust-first and anchored to verified evidence.
- Convert telemetry and objection patterns into backlog items automatically.