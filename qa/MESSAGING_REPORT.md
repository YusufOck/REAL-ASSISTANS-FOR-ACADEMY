# Özel sohbet ve otomatik bildirim — 24 Aralık 2026

Profildeki **Message** düğmesi ve yan menüdeki **Messages**, projeden bağımsız iki kişilik özel sohbeti açar. Yeni mesajlar görünür sohbette 5 saniyede, bildirimler/okunmamış sayaçlar 8 saniyede bir kontrol edilir. Sekmeye geri dönmek de kontrolü tetikler; sayfayı yenilemek gerekmez. Gizli veya offline sekmede ağ kontrolü durur, hatalarda aralık 60 saniyeye kadar artar. Bu sürüm WebSocket veya tarayıcı kapalıyken push bildirimi kullanmaz.

Mesajı yalnız gönderen ve alıcı kendi konuşmalarında okuyabilir; staff olmak başka kişilerin sohbetini açmaz. Gönderen kimliği sunucudan atanır, mesajlar düz metin olarak gösterilir, 4000 karakter ve kullanıcı başına 30 gönderim/dakika sınırı vardır. Aynı UUID ile aynı gönderimin tekrarı tek mesaj döndürür; farklı içerikle aynı UUID 409 verir. Okundu işareti yalnız alıcının kendi çiftinde gördüğü son gelen kimliğe kadar ilerler. Yeni mesajlar kimliğe göre artımlı alınır; eski mesajlar ayrı geçmiş sorgusuyla yüklenir. Okunma bilgisi, yeni mesaj gelmese de güncellenir.

## Doğrulama

- PostgreSQL **104/104** test geçti.
- SQLite **97 geçti + 7 PostgreSQL testi atlandı**.
- Frontend **22/22**, ESLint, TypeScript/Vite ve migration drift kontrolü geçti.
- Sabit son sürümle yerel Chromium **11/11** geçti: iki bağımsız oturum, otomatik davet/kabul bildirimi, sohbet/okundu/cevap, taslak koruma, HTML metin gösterimi, sunucu kaydından sonra kayıp yanıtın tekrarında tek mesaj, mobil taşma olmaması ve sayfa yenileme sonrası kalıcılık.
- Eklemeli SQL paketi izole PostgreSQL'de tekrar çalıştırıldı; önceden var olan kontrol verisi korundu, RLS etkin, 5 constraint ve Django migration/başlangıç şema kapısı doğrulandı.
- Kullanıcı canlı Supabase SQL Editor çıktısıyla `0028_direct_messages` kurulumunu doğruladı: **7 araştırmacı, 2 proje**, `public_data_changed=false`.
- Canlı uygulama dağıtımı ve domain üzerinde kabul testi: **bekleniyor**. Bu satır gerçek deployment/kabul kanıtı geldikten sonra güncellenecek.

## Kurulum ve veri koruma

Yeni tablo `researchos_recovery_v1.direct_message` içindedir. Yalnız bu tabloya eklenen satır güvenliği ve anon/authenticated/PUBLIC tablo izinlerinin kaldırılması, Django backend dışında doğrudan erişimi kapatır. Uygulama kendi yetkili veritabanı bağlantısını kullanır. Eski hesaplar/projeler/public veriler silinmedi. Build/start scriptlerine otomatik migration eklenmedi.

Sunum hesapları Deniz/Ece (6/7) bu özelliğin canlı kabulünde kullanılmayacak; temiz sunum başlangıcı korunacak. Canlı kabul koşucusu iki eski kontrollü demo hesapta prova sohbet mesajlarını tutacak; yalnız kendi proje ve bildirimlerini temizleyecek.

Kanıt dosyaları Git dışında `/workspace/.academy/` altında: `messaging-full-postgres-release.log`, `messaging-full-sqlite.log`, `messaging-frontend-tests.log`, `messaging-local-browser-stable/report.json`, `messaging-sql-proof.json`, `messaging-live-install-result.json`. Bu raporlarda parola veya token tutulmaz.

Güncel kullanıcı akışı [sunum rehberine](../demo/SUNUM_SENARYOSU.md) eklendi.
