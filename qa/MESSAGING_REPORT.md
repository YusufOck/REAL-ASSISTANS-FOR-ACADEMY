# Özel sohbet ve otomatik bildirim — 24 Aralık 2026

**25 Aralık güncellemesi:** Aşağıdaki ilk sürüm doğrulamasından sonra WebSocket eklendi ve canlıda doğrulandı. Güncel durum, gecikme ölçümü ve kapsam [WEBSOCKET_REPORT.md](WEBSOCKET_REPORT.md) içinde; aşağıdaki 5/8 saniyelik kontrol güncel sürümde yedek yöntemdir.

Profildeki **Message** düğmesi ve yan menüdeki **Messages**, projeden bağımsız iki kişilik özel sohbeti açar. Yeni mesajlar görünür sohbette 5 saniyede, bildirimler/okunmamış sayaçlar 8 saniyede bir kontrol edilir. Sekmeye geri dönmek de kontrolü tetikler; sayfayı yenilemek gerekmez. Gizli veya offline sekmede ağ kontrolü durur, hatalarda aralık 60 saniyeye kadar artar. Bu sürüm WebSocket veya tarayıcı kapalıyken push bildirimi kullanmaz.

Mesajı yalnız gönderen ve alıcı kendi konuşmalarında okuyabilir; staff olmak başka kişilerin sohbetini açmaz. Gönderen kimliği sunucudan atanır, mesajlar düz metin olarak gösterilir ve 4000 karakter sınırı vardır. Gönderimde kullanıcı başına 30/dakika DRF uygulama kısıtı kullanılır; mevcut yerel bellek cache'i nedeniyle bu çok süreçli dağıtımda katı bir global kota garantisi değildir. Aynı UUID ile aynı gönderimin tekrarı tek mesaj döndürür; farklı içerikle aynı UUID 409 verir. Okundu işareti yalnız alıcının kendi çiftinde gördüğü son gelen kimliğe kadar ilerler. Yeni mesajlar kimliğe göre artımlı alınır; eski mesajlar ayrı geçmiş sorgusuyla yüklenir. Okunma bilgisi, yeni mesaj gelmese de güncellenir.

## Doğrulama

- PostgreSQL **104/104** test geçti.
- SQLite **97 geçti + 7 PostgreSQL testi atlandı**.
- Frontend **22/22**, ESLint, TypeScript/Vite ve migration drift kontrolü geçti.
- Sabit son sürümle yerel Chromium **11/11** geçti: iki bağımsız oturum, otomatik davet/kabul bildirimi, sohbet/okundu/cevap, taslak koruma, HTML metin gösterimi, sunucu kaydından sonra kayıp yanıtın tekrarında tek mesaj, mobil taşma olmaması ve sayfa yenileme sonrası kalıcılık.
- Eklemeli SQL paketi izole PostgreSQL'de tekrar çalıştırıldı; önceden var olan kontrol verisi korundu, RLS etkin, 5 constraint ve Django migration/başlangıç şema kapısı doğrulandı.
- Kullanıcı canlı Supabase SQL Editor çıktısıyla `0028_direct_messages` kurulumunu doğruladı: **7 araştırmacı, 2 proje**, `public_data_changed=false`.
- Canlı uygulama sürümü **`8f2cb5892e3d876fd26a49fd9e9157ff967c13c0`**, `/health/` HTTP 200 ve `X-ResearchOS-Revision` ile doğrulandı. Vercel'de yeni Messages modülü yayımlandı.
- **Gerçek domain üzerinde Chromium 10/10 geçti**: açık dashboard'a davet ve kabul cevabı, profil üzerinden sohbet, okunmamış sayaç, kesin yeni mesaj satırında Read, açık sohbete cevap gelişi, taslak koruma, HTML'in metin olarak kalması, mobil görünüm ve kalıcı geçmiş. Canlıya kesinti enjekte edilmedi; kayıp yanıt/tekrar testi yalnız yerelde yapıldı.
- Bu canlı koşunun projesi **13**, iki bildirimle birlikte HTTP 204 ile temizlendi. İki eski kontrollü demo hesabındaki üç prova sohbet mesajı bilerek korundu; sunum hesaplarına mesaj gönderilmedi.

## Kurulum ve veri koruma

Yeni tablo `researchos_recovery_v1.direct_message` içindedir. Yalnız bu tabloya eklenen satır güvenliği ve anon/authenticated/PUBLIC tablo izinlerinin kaldırılması, Django backend dışında doğrudan erişimi kapatır. Uygulama kendi yetkili veritabanı bağlantısını kullanır. Eski hesaplar/projeler/public veriler silinmedi. Build/start scriptlerine otomatik migration eklenmedi.

Sunum hesapları Deniz/Ece (6/7) bu özelliğin canlı kabulünde kullanılmadı. Son salt okunur `messaging-postflight.json` kontrolünde ikisinde de **completed profil analizi, 0 proje, 0 bildirim, 0 sohbet ve 0 okunmamış mesaj** doğrulandı. Mevcut projeler **1/2** korundu, toplam **7 profil/2 proje**, QA projesi 13 yok. Hesap/parola sıfırlanmadı.

Kanıt dosyaları Git dışında `/workspace/.academy/` altında: `messaging-full-postgres-release.log`, `messaging-full-sqlite.log`, `messaging-frontend-tests.log`, `messaging-local-browser-stable/report.json`, `messaging-sql-proof.json`, `messaging-live-install-result.json`, `messaging-release-readiness.json`, `messaging-live-browser/report.json`, `messaging-postflight.json`. Bu raporlarda parola veya token tutulmaz.

Güncel kullanıcı akışı [sunum rehberine](../demo/SUNUM_SENARYOSU.md) eklendi.
