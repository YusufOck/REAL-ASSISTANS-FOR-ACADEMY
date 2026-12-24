# Sunum demosu test sonucu — 24 Aralık 2026

Gerçek site **https://www.reserchos.com.tr** üzerinde iki bağımsız Chromium oturumuyla test edildi. Backend sağlık kontrolü HTTP 200; test edilen çalışma sürümü `09500cdcc9fcc22b4051f8283a4733446abb39f5`.

| Aşama | Sonuç | Kanıt |
| --- | --- | --- |
| Mevcut kontrollü hesaplarla ilk uçtan uca prova | **12/12 geçti** | Demo Researcher gerçek proje önerisinde 1. sıra, %69.4 |
| Başarılı ilk provadan sonra iki yeni hesabın kurulumu | **4/4 geçti** | Her iki hesap gerçek Register ekranından açıldı; Profile ekranından kaydedilen biyografilerin gerçek AI analizleri tamamlandı |
| Yeni Deniz/Ece hesaplarıyla Akıllı Sera senaryosu | **12/12 geçti** | Ece gerçek proje önerisinde **1. sıra, %77.2** |
| Son salt okunur kontrol | **Başarılı** | Her iki hesapta 0 proje, 0 bildirim, 0 okunmamış; analizler completed, embedding 768 boyutlu |

Her iki uçtan uca provada aşağıdaki akış doğrulandı:

1. Gerçek domain üzerinde iki hesabın ayrı oturumlarda giriş yapması.
2. Araştırmacı listesinde ikinci hesabın adla bulunması.
3. Formdan proje oluşturma.
4. Gerçek AI işinin tamamlanması ve kaydedilmiş 768 boyutlu `gemini-embedding-001` sonucunun doğrulanması.
5. Beklenen kişinin gerçek AI aday panelinde görünmesi ve o satırdan profilinin açılması.
6. Yazılan davet mesajının ikinci hesaba aynen ulaşması.
7. İkinci hesabın daveti görüp kendi mesajıyla kabul etmesi.
8. Yürütücünün doğru kişinin kabul cevabını görmesi.
9. Kabul sonrasında tek üyelik oluşması ve üyenin özel projeye erişmesi.
10. Projeyi UI üzerinden ACTIVE yapma ve AI çıktısının korunması.
11. Üyeyi UI üzerinden çıkarma, proje erişiminin kapanması ve araştırmacı hesabının korunması.
12. İki hesabın da kendi prova bildirimlerini silmesi.

Akıllı Sera projesinde hazır AI sonucunun gözlenmesi yaklaşık **7.6 saniye** sürdü; bu, birkaç saniyelik kontrol aralıkları dahil tek bir sıcak koşunun ölçümüdür. Gelecek çağrılar veya uyuyan Render için süre garantisi değildir. Puanlar elle atanmadı, AI yanıtları veya öneri listesi taklit edilmedi.

İlk kontrol denemesinde yalnız `analysis_status=completed` alanına dayanmak yeterli olmadı; aynı yanıtta embedding henüz görünmüyordu. Koşucu, taze okumada hem tamamlanmış durumu hem kaydedilmiş vektör/modeli görmeden devam etmeyecek şekilde düzeltildi. Sonraki iki tam provada kalıcı çıktı, aday önerisi ve proje aşaması güncellemesi sonrası çıktının korunması doğrulandı. Bu turda uygulama çalışma kodu değiştirilmedi.

## Sunuma bırakılan durum

- **Sunum Deniz Yılmaz** — araştırmacı ID 6; proje yürütücüsü olacak normal kullanıcı.
- **Sunum Ece Kaya** — araştırmacı ID 7; davet edilecek normal kullanıcı.
- İkisinin de biyografisi, AI yetenekleri ve 768 boyutlu embedding'i hazır. Proje/davet/üyelik başlangıcı temiz.
- Prova projeleri 10, 11 ve 12 temizlendi. Mevcut projeler **1 ve 2 korundu**. Son kontrolde toplam 7 araştırmacı, mevcut 2 proje var.
- Eski hesaplar, kullanıcının kendi hesabı/projesi ve eski public Supabase şeması bu işlemde değiştirilmedi.
- Parolalar Git dışında, yalnız çalışma sahibine yönelik `/workspace/.academy/SUNUM_HESAPLARI.md` ve `presentation-demo-accounts.json` dosyalarında saklanıyor.

## Eksik ürün özellikleri ve kapsam

Bu ilk sunum provasında akışı engelleyen bir işlev hatası bulunmadı. İlk prova anında bağımsız chat ve arka plan bildirim güncellemesi yoktu. Kullanıcının sonraki isteğiyle bu özellikler eklendi; güncel doğrulama [MESSAGING_REPORT.md](../qa/MESSAGING_REPORT.md) içinde ayrı kayıtlıdır. Bölümler iki demo bölümüdür. AI servisinin gelecekteki erişilebilirliği ve ücretsiz Render'ın uyku davranışı bu testle garanti edilemez.

Bu çalışma sunum senaryosunun gerçek sitedeki kabul testidir; önceki tüm birim/stres testlerinin tekrar çalıştırıldığı anlamına gelmez. Önceki kapsamlı sonuçlar [QA_REPORT.md](../qa/QA_REPORT.md) içinde ayrı tarihle kayıtlıdır.

## Devam kanıtları

Özel ham raporlar `/workspace/.academy/` altında: `presentation-rehearsal-verified/report.json`, `presentation-setup/report.json`, `presentation-final-verification/report.json`, `presentation-postflight.json`. Son provanın AI önerisi, kabul mesajı ve ekip üyeliği ekran görüntüleri `presentation-final-verification/` klasöründedir. Parola veya token bu raporlara yazılmaz.

Kullanıcı için adım adım rehber: [SUNUM_SENARYOSU.md](SUNUM_SENARYOSU.md).
