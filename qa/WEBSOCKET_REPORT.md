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

**Canlı WebSocket kabulü tamamlandı: 13/13 başarılı.** Render sürümü **`b9ae49581f0f3e6968eac265bf08f049fd8541a3`**, `/health/` HTTP 200 ve `X-ResearchOS-Revision` ile doğrulandı. Vercel yeni arayüzü yayımladı; kimlik doğrulamalı `/api/realtime/` yanıtı `enabled=true`.

İki bağımsız oturum gerçek WebSocket `ready` frame'i aldı. Kaydedilen mesaj alıcıya **message.created** frame'iyle ulaştı; HTTP geçmiş okumaları engellenirken cevap ekranda göründü. Davet/kabul bildirimi, okunmamış sayacı, kesin yeni mesaj satırında Read, taslak koruma, düz metin güvenliği, mobil görünüm ve kalıcı geçmiş geçti. Kopma/fallback hata enjeksiyonları yalnız yerelde yapıldı; canlı kabulde sadece test tarayıcısının HTTP geçmiş okumaları geçici engellendi.

Bu canlı koşuda gönder düğmesinden alıcı frame'ine **2309 ms (~2.3 sn)** gözlendi. Ölçüm HTTP kayıt isteğini, veritabanı ve ağ süresini de içerir. WebSocket sabit 5 saniyelik yoklama beklemesini kaldırır; sıfır gecikme veya internet üzerinde milisaniye garantisi verilmez.

Önceki Render arızasının nedeni Supabase parola doğrulamasıydı. Kullanıcı doğru Database password ile DATABASE_URL'yi güncelledi; önce eski sürümde, sonra yeni ASGI sürümünde sağlık kontrolü başarılı oldu. Bağlantı şifrelemesi gevşetilmedi, veri veya migration geçmişi sıfırlanmadı. Kullanıcının Render Redis ayarı da canlıda doğrulandı.

Son kontrolde **7 araştırmacı/2 mevcut proje**, projeler **1/2 korunmuş**; QA projesi **14** ve iki bildirimi HTTP 204 ile temizlenmiş. Sunum hesapları **6/7**, completed analizleriyle **0 proje, 0 bildirim, 0 sohbet ve 0 okunmamış** durumda. Eski iki kontrollü demo hesapta bu koşunun üç sohbet mesajı bilerek bırakıldı.

## Ayarlar ve maliyet

Kullanıcının Render ekranında **$0/month Free, 25 MB, 50 bağlantı** Key Value seçeneği doğrulandı. Frankfurt ve `noeviction` seçildi. Bu kotalar sınırsız üretim kapasitesi veya ücretsiz web servisinin kesintisiz çalışma garantisi değildir. Ücretli kaynak oluşturulmadı.

**Render backend → Environment** içinde `DATABASE_URL` ve `REDIS_URL` ayrı satırlarda olmalıdır. Codex'e eklenen Render iç ağ Redis adresi canlı backend'i kendiliğinden yapılandırmaz. `REDIS_URL` yoksa uygulama HTTP güncellemelerini korur. Sorun halinde `REALTIME_ENABLED=false` ile taşıma kapatılabilir; tabloları veya mesajları silmek gerekmez.

Parola hatası için `recovery/database-url-builder.html` ağ isteği yapmayan, özel karakterleri kodlayan bir yardımcıdır. Parola/log/bağlantı değerleri raporlara veya Git'e yazılmaz. Supabase şifre değişiminde Render ve gerekiyorsa Codex DATABASE_URL değerleri güncellenir; JWT kullanıcı giriş parolaları bununla değişmez.

Kanıtlar Git dışında `/workspace/.academy/` altında: `websocket-full-postgres.log`, `websocket-full-sqlite-resume.log`, `websocket-frontend-tests-final.log`, `websocket-local-browser-verified/report.json`, `websocket-production-blocker.json`, `websocket-release-readiness.json`, `websocket-live-capability.json`, `websocket-live-browser/report.json`, `websocket-postflight.json`.
