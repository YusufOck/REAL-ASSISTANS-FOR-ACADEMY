# ResearchOS işlev ve yük testi raporu

Test edilen uygulama sürümü: `09500cdcc9fcc22b4051f8283a4733446abb39f5`. Canlı sürüm `/health/` yanıtındaki `X-ResearchOS-Revision` ile doğrulandı. Rapor oluşturulma zamanı: 2026-12-24T18:05:32+00:00.

İşlev ve yük ölçümlerinin tarihi: **2026-12-19 (UTC)**. Kesinti sonrası rapor tamamlanırken canlı sağlık ve sürüm bilgisi yeniden doğrulandı; yük testleri tekrar edilmedi.

Canlı arayüz: https://www.reserchos.com.tr · API: https://real-assistans-for-academy.onrender.com

## Sonuçlar

| Kontrol | Sonuç | Ortam |
| --- | --- | --- |
| Backend birim ve entegrasyon testleri | 95 geçti, 0 hata | İzole PostgreSQL |
| SQLite uyumluluk turu | 88 geçti, PostgreSQL'e özel 7 test atlandı | İzole SQLite |
| Frontend birim testleri | 19 geçti, 0 hata | Node test runner |
| Frontend statik kontrol ve derleme | ESLint, TypeScript ve Vite başarılı | Kaynak çalışma alanı |
| İşlevsel API kabulü | 71 kontrol geçti | Canlı, dört mevcut demo hesap |
| Tarayıcı kabulü | 18 kontrol geçti, yakalanmamış JS hatası yok | Canlı alan adı, iki ayrı hesap oturumu |
| Yerel tarayıcı turu | 20 kontrol geçti | İzole DB; kayıt oluşturma ve kontrollü 503 denemesi dahil |
| Canlı okuma yükü | 84 istek, 0 hata | 1/2/4/8 istemci sınırı |
| İzole stres | 374 istek, 0 hata | 507 profil, 51 proje, en çok 40 eşzamanlı istemci |

## İşlev kapsamı

| Akış | Doğrulanan davranış |
| --- | --- |
| Giriş ve oturum | Dört demo hesabın girişi; geçersiz erişim token'ından gerçek yenileme; çıkışta token temizliği ve korumalı sayfaya dönüşün engellenmesi |
| Kullanıcı dizini ve profil | Arama, sayfalarda eksik/tekrar olmaması, başka profil görüntüleme, kendi profil bilgisini kaydetme ve geri alma, başkasının profilini değiştirememe |
| Proje | Oluşturma, isteğe bağlı boş bütçe, negatif bütçe/tarih doğrulaması, durum güncelleme ve özel projeye erişim sınırı |
| Gerçek AI analizi | Proje işinin tamamlanması, 768 boyutlu çıktının ve model bilgisinin saklanması, durum değişiminde sonucun korunması |
| Aday önerileri | Gerçek analizden aday dönmesi, skor aralığı ve yürütücünün adaylardan çıkarılması |
| Üyelik | Yürütücünün eklemesi/çıkarması, tekrarlı eklemede tek kayıt, yürütücünün çıkarılamaması ve çıkarılan kişinin özel proje erişiminin kapanması |
| Mesaj ve karar | Davet notu, kabul/ret cevabı, doğru cevaplayan kişinin gösterilmesi, tekrarlı kararın güvenli olması ve ret sonrası bekleme kuralı |
| Katılım isteği | Başvurunun yürütücüye gitmesi, yalnız doğru alıcının onaylaması ve başvuranın projeye eklenmesi |
| Bildirim | Listeleme, açıldığında okunmuş işaretleme, kabul/ret cevabı görüntüleme, kendi bildirimini silme ve başka hesabın bildirimini değiştirememe |
| Yönetici verileri | Bölüm/yetenek/etiket/fon kurumu/hibe/yayın yaşam döngüsü, yayın-yazar ilişkisi ve normal hesapların yazma izninin reddi; izole PostgreSQL'de test edildi |
| Mobil | 412×824 kayıt ekranı, bölüm seçimi, mesajlı daveti görüntüleme ve cevaplama; yatay taşma kontrolü |

Tarayıcı kontrolleri Chromium ile masaüstü 1366×900 ve mobil 412×824 görünümünde yapıldı. Yeni kullanıcı kayıt oluşturma testi izole DB'de tamamlandı; canlıda ek kalıcı hesap bırakılmadı.

## Düzeltilen sorunlar

- Eksik veya bilinmeyen katılımcı ID'sinin 500 üretmesi giderildi; doğrulama hatası dönüyor.
- Projeden üye çıkarma API'si ve arayüz düğmesi eklendi. İşlem hesabı silmez; yalnız proje üyeliğini kaldırır.
- Cevap bildiriminde yanlış kişinin gösterilmesi, kabul cevabının ret gerekçesi gibi etiketlenmesi ve okunmuş gösterimi düzeltildi.
- Karar isteği başarısız olduğunda modalın kapanıp yazılan cevabın kaybolması önlendi; kontrollü yerel 503 sonrası tekrar deneme test edildi.
- Boş isteğe bağlı bütçenin proje oluşturmayı engellemesi düzeltildi; form hataları görünür hale getirildi.
- Üst arama alanı araştırmacı dizinine bağlandı; gerçek arama ve çıkış akışı tarayıcıda doğrulandı.
- Bildirim ve proje listelerindeki tekrarlı sorgular toplu yüklemeye çevrildi. 12 bildirim için sorgu sayısı 2'de tutuldu; proje sayısıyla doğrusal sorgu artışını yakalayan regresyon testi eklendi.
- Kritik yarış durumu giderildi: AI işçisi sonucu kaydederken proje durumunu güncelleyen eski model örneği embedding'i tekrar boşaltabiliyordu. Güncelleme artık satır kilidi altında güncel kayıt üzerinden yapılıyor. Eski davranış regresyon testinde tekrar üretildi; düzeltmeden sonra gerçek canlı analiz de korundu.
- Web işçisi düzeni 2 senkron süreçten 2 süreç × 4 iş parçacığına geçirildi. İzole stres, bellek gözlemi, canlı işlev kabulü ve aşağıdaki yük karşılaştırmasıyla doğrulandı.

## Canlı performans

Aynı altı okuma ucu kullanıldı: profil, proje listesi, kullanıcı dizini, genel istatistikler, bölümler ve bildirimler. Her aşama sonunda hata/gecikme sınırı kontrol edildi; yeni istek hızı en çok 4/sn olarak sınırlandı. Ölçümler sıcak serviste, ağ gecikmesi dahil yapıldı. p95, örneklerin %95'inin altında kaldığı yanıt süresidir.

| İstemci sınırı | İstek | Önce: 2 senkron işçi p95 | Sonra: 2×4 iş parçacığı p95 | Son hata |
| --- | --- | --- | --- | --- |
| 1 | 12 | 2.959 sn | 2.729 sn | 0 |
| 2 | 16 | 2.888 sn | 3.064 sn | 0 |
| 4 | 24 | 4.036 sn | 2.722 sn | 0 |
| 8 | 32 | 7.459 sn | 2.942 sn | 0 |

8 istemci sınırında p95 bu turda yaklaşık **%60.6 azaldı**: 7.459 → 2.942 saniye. Ölçülen istek hızı 1.17 → 2.88/sn oldu. Bu değerler belirtilen hız sınırındaki kısa testin sonuçlarıdır; sunucunun azami kapasitesi değildir. Düşük eşzamanlılıkta her aşama daha hızlı olmadı; ağ ve çalışma anındaki değişkenlik tabloda korunmuştur.

## İzole stres ve bellek

500 sentetik yük profili ile yerel test/örnek hesaplarının toplamı 507 profil, 51 proje oldu. 1/5/10/20/40 istemci aşamalarında toplam 374 okuma isteği başarılıydı. Seçilen iş parçacıklı düzende 40 istemci aşamasının p95'i **1.843 saniye** idi.

Web süreçlerinin ayrı ayrı tepe RSS değerlerinin muhafazakâr toplamı **286.2 MiB** ölçüldü. AI işçisi ve platform süreçleri bu sayıya dahil değildir. Yerel CPU ağırlıklı veri setinde iş parçacığı seçimi her koşulda hız kazancı sağlamadı; canlıdaki veritabanı/ağ beklemeleri için yapılan karşılaştırma esas alındı. Bu yerel SQLite ölçümü Render veya Supabase kapasite garantisi değildir.

## Veri kontrolü ve sınırlar

Kesinti sonrası 2026-12-24T18:04:24.148876+00:00 tarihinde yapılan salt okunur kontrolde sağlık yine `ok`, sürüm yine `09500cd` idi. Mevcut 5 profil ve 2 proje görüldü; eski QA işaretleri taranan proje/kontrollü demo bildirimlerinde bulunmadı.

Son test sonrası kontrolde QA projesi, QA bildirimi veya geçici profil başlığı kalmadı. Mevcut beş profil ve iki proje korundu; iki mevcut projede de tamamlanmış analiz, 768 boyutlu embedding ve model bilgisi doğrulandı. Testler kendi proje/bildirimlerini temizledi; eski Supabase public verisini değiştirmedi.

Mesajlaşma mevcut işbirliği davetindeki not ve karar cevabını kapsar. **Bağımsız sohbet/DM modülü yoktur.** Bildirimler için genel push/WebSocket akışı bulunmuyor; mevcut ekran sayfa yükleme/Refresh ile güncellenir. Sıcak servis yük ölçümü, Render'ın uyku sonrası ilk açılış gecikmesini kaldırmaz. Bu çalışma, belirtilen kapsamda kısa süreli işlev/yük doğrulamasıdır; 24 saatlik dayanıklılık veya tüm tarayıcılar için garanti değildir.

## Tekrar çalıştırma ve kanıtlar

Komutlar ve önkoşullar [README.md](README.md) içinde; makine tarafından okunabilir özet [results-summary.json](results-summary.json) dosyasında.

Ham raporlar, ekran görüntüleri ve loglar bu Cloud çalışma alanındaki özel `/workspace/.academy` dizininde tutulur; kimlik bilgileri ve token'lar Git'e eklenmez:

| Kanıt | Dosya |
| --- | --- |
| PostgreSQL / SQLite | `full-audit-postgres-verified.log`, `full-audit-sqlite-verified.log` |
| Frontend | `full-audit-frontend-tests-final.log`, `full-audit-frontend-build-final.log` |
| Canlı API / tarayıcı | `full-live-threaded-acceptance.json`, `full-live-threaded-browser/browser-report.json` |
| Yerel tarayıcı | `full-local-browser-final-complete/browser-report.json` |
| Canlı yük karşılaştırması | `full-live-load-final.json`, `full-live-load-threaded.json` |
| İzole stres / bellek | `full-local-stress-threaded.json`, `full-threaded-memory.json` |
| Temizlik / sürüm | `full-audit-postflight.json`, `full-audit-release-threaded.json` |
