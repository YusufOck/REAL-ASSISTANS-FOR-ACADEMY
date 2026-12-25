# WebSocket geçişi — 25 Aralık 2026

HTTP mesaj API'si kalıcı kayıt, izin ve tekrar gönderim güvenliğini korur. Mesaj kaydı transaction tamamlandıktan sonra Django Channels/Redis üzerinden yalnız gönderen ve alıcının bağlantılarına iletilir. Bildirim değişiklikleri ilgili kişinin ekranını günceller. Kimlik doğrulama JWT'nin ilk şifreli WebSocket mesajıyla yapılır; token URL'ye konmaz. Origin kontrolü, 5 saniyelik kimlik doğrulama süresi ve en fazla 5 dakikalık bağlantı ömrü uygulanır. Sonrasında istemci güncel kimlikle yeniden bağlanır.

İki ASGI işçisi ortak Redis katmanını kullanır; sunucular arasında ayrı bellek katmanına güvenilmez. Bağlantı kesilirse mevcut HTTP kontrolü devralır; WebSocket sağlıklıyken de 60 saniyelik durum uzlaştırması korunur. Yeniden bağlantı ve sekmeye dönüşte durum yeniden alınır. Mesaj verisi Redis'te kalıcı tutulmaz; Supabase'de kalır. Yeni veritabanı migration'ı gerekmez.

## Tamamlanan yerel doğrulama

- PostgreSQL **114/114**; SQLite **107 geçti + 7 PostgreSQL testi atlandı**.
- Frontend **26/26**, ESLint, TypeScript/Vite, migration drift ve shell sözdizimi başarılı.
- Gerçek Redis 6.2.14 + iki Gunicorn ASGI işçisiyle Chromium **16/16** geçti. Redis binary yalnız yerel test bağımlılığıdır; üretimde Render'ın yönettiği Key Value servisi kullanılır.
- İki hesap gerçek WebSocket bağlantısı kurdu ve doğrulandı. Yeni mesaj, karşı tarafa **message.created** frame'i olarak ulaştı. İlk kaydedilmiş yerel koşuda gönder düğmesinden alıcı frame'ine **84 ms** gözlendi; bu tek bir yerel ölçümdür, internet gecikmesi veya kapasite garantisi değildir.
- HTTP mesaj geçmişi okumaları engellenirken cevap WebSocket üzerinden ekrana geldi. Bağlantı kopması/yeniden doğrulama ve kontrollü WebSocket kesintisinde HTTP fallback doğrulandı.
- Yetkisiz origin, bozuk/geçersiz/süresi geçmiş JWT, kapatılmış hesap, izinsiz socket yazımı, yalnız kendi kullanıcı grubunu okuma, rollback'te yayın yapılmaması, commit sonrası yayın ve Redis hatasında mesajın korunması test edildi.

## Canlı durum

**Henüz canlı WebSocket kabulü tamamlanmadı.** Mevcut Render deployment'ı, yeni WebSocket kodu yayımlanmadan önce Supabase `password authentication failed` hatasıyla durdu. Kullanıcı doğru bağlantıyı Render DATABASE_URL'ye kaydedip yeniden dağıtımı başlattığını bildirdi; HTTP sağlık kontrolü ve ardından WebSocket kabulü bekleniyor. Bu bölüm yalnız gerçek canlı kanıt geldikten sonra güncellenecek.

## Ayarlar ve maliyet

Kullanıcının Render ekranında **$0/month Free, 25 MB, 50 bağlantı** Key Value seçeneği doğrulandı. Frankfurt ve `noeviction` seçildi. Bu kotalar sınırsız üretim kapasitesi veya ücretsiz web servisinin kesintisiz çalışma garantisi değildir. Ücretli kaynak oluşturulmadı.

**Render backend → Environment** içinde `DATABASE_URL` ve `REDIS_URL` ayrı satırlarda olmalıdır. Codex'e eklenen Render iç ağ Redis adresi canlı backend'i kendiliğinden yapılandırmaz. `REDIS_URL` yoksa uygulama HTTP güncellemelerini korur. Sorun halinde `REALTIME_ENABLED=false` ile taşıma kapatılabilir; tabloları veya mesajları silmek gerekmez.

Parola hatası için `recovery/database-url-builder.html` ağ isteği yapmayan, özel karakterleri kodlayan bir yardımcıdır. Parola/log/bağlantı değerleri raporlara veya Git'e yazılmaz. Supabase şifre değişiminde Render ve gerekiyorsa Codex DATABASE_URL değerleri güncellenir; JWT kullanıcı giriş parolaları bununla değişmez.

Kanıtlar Git dışında `/workspace/.academy/` altında: `websocket-full-postgres.log`, `websocket-full-sqlite-resume.log`, `websocket-frontend-tests-final.log`, `websocket-local-browser-verified/report.json`, `websocket-production-blocker.json`. Sunum hesapları 6/7 ve mevcut projeler 1/2 canlı testlerde korunacaktır.
