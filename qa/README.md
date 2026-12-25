# ResearchOS doğrulama çalışması

Son tamamlanan çalışma: [QA_REPORT.md](QA_REPORT.md). Sayısal özet: [results-summary.json](results-summary.json).

Güncel ASGI/WebSocket performans ölçümü: [CURRENT_PERFORMANCE_REPORT.md](CURRENT_PERFORMANCE_REPORT.md). 25 Aralık koşusunda HTTP 84/0 hata; WebSocket 2/5/10/20 bağlantıda 111/111 frame, 0 çift teslim/0 kaydedilen hata. Bu kısa kontrollü testtir; azami kapasite veya uzun süreli dayanıklılık garantisi değildir. `websocket_load.py` en çok 20 bağlantı ve 12 kalıcı mesajla sınırlıdır; yalnız eski kontrollü demo hesapları kullanır, sunum hesaplarını değiştirmez.

Canlı hedef: `https://www.reserchos.com.tr` (UI), `https://real-assistans-for-academy.onrender.com` (API).

- `live_functional_audit.py`: dört mevcut demo hesapla proje oluşturma, gerçek AI işi, aday önerileri, davet/katılım mesajı, kabul/ret/idempotence, üyelik, bildirim okuma/silme ve erişim kontrolleri. Yalnız kendi QA proje/bildirimlerini temizler; parola/token rapora yazılmaz. Canlı yazma için açık `--allow-live-writes` bayrağı gerekir.
- Backend: `python server/manage.py test core --settings=research_backend.settings_test --noinput`. PostgreSQL kapsamı için yalnız özel yerel Unix soketini kabul eden `settings_pg_rehearsal` kullanılır.
- Frontend: `npm --prefix client test`, `npm --prefix client run lint`, `npm --prefix client run build`.

Tarayıcı koşucusu `browser_workflows.cjs`, Node Playwright modülü ve `/usr/bin/chromium` bulunan Linux Cloud ortamını kullanır. İstek koşucuları için Python `requests` gerekir. Hesap dosyası Git dışında saklanan `accounts` listesinden dört mevcut demo hesabın e-posta/parolasını içerir; test çıktıları bunları kaydetmez.

Canlı kabul ve yük komutları (örnek özel dosya yollarını kendi güvenli yollarınızla değiştirin):

```sh
python qa/live_functional_audit.py --accounts /private/live-accounts.json --report /private/live-acceptance.json --allow-live-writes
node qa/browser_workflows.cjs https://www.reserchos.com.tr https://real-assistans-for-academy.onrender.com/api /private/live-accounts.json /private/browser-report --allow-live-writes
python qa/load_audit.py --base https://real-assistans-for-academy.onrender.com/api --accounts /private/live-accounts.json --report /private/live-load.json --live
```

Önce kabul koşucularının bitmesini ve temizliğinin başarılı olmasını bekleyin; karşılaştırılabilir yük ölçümü için yük koşucusunu bunlarla aynı anda çalıştırmayın. Yük koşucusu sürümü sağlık yanıtından rapora ekler. Canlı tarayıcı ve yük hedefleri doğrulanan alan adlarıyla sınırlıdır.

Canlı yük testi yalnız okuma uçlarında 1→2→4→8 istemci sınırı ve en çok 4 yeni istek/sn ile sınırlıdır. Her aşama sonunda hata oranı %5'e ulaştığında, en az iki timeout oluştuğunda veya p95 15 saniyeyi aştığında sonraki aşama durdurulur. İzole ortam stres testi ayrı değerlendirilir; ücretsiz Render için kapasite garantisi değildir.

Önceki kapsamlı QA raporundaki mesajlaşma, işbirliği isteği mesajı ve karar cevabını kapsar. Sonradan eklenen bağımsız özel sohbet ve otomatik bildirim kontrolleri [MESSAGING_REPORT.md](MESSAGING_REPORT.md) içinde ayrı izlenir. Eski public Supabase verisinin temizliği bu test çalışmasının parçası değildir.

## Özel sohbet ve arka plan bildirimleri

WebSocket geçişinin güncel kanıtı [WEBSOCKET_REPORT.md](WEBSOCKET_REPORT.md) dosyasındadır. `messaging_browser.cjs` koşucusuna `--require-websocket` eklemek iki gerçek bağlantıyı ve message.created frame'lerini zorunlu kılar; HTTP geçmiş okumaları engelliyken iletimi doğrular. Yerelde ek olarak bağlantı kopması/yeniden kimlik doğrulama ve WebSocket kesintisinde HTTP fallback test edilir. Üretim yalnız ortak Redis katmanıyla kullanılır; InMemory katmanı sadece izole birim testlerindedir.

`messaging_browser.cjs`, iki eski kontrollü demo hesapla görünür sayfada davet/kabul bildirimlerinin otomatik gelişini, özel mesajlaşmayı, okunma bilgisini, taslağın korunmasını, HTML'in metin olarak gösterilmesini, mobil görünümü ve kalıcı geçmişi doğrular. Yerelde sunucu mesajı kaydettikten sonra yanıtın kaybolması da enjekte edilir; tekrar gönderim aynı UUID ile tek mesaj oluşturmalıdır. Canlıya hata enjekte edilmez. Bu koşucu chat prova mesajlarını iki kontrollü hesabın geçmişinde bilerek bırakır; kendi oluşturduğu proje ve bildirimleri temizler. Sunum hesapları 6/7 kullanılmaz.

```sh
node qa/messaging_browser.cjs http://127.0.0.1:5173 http://127.0.0.1:9000/api /private/local-accounts.json /private/local-chat
node qa/messaging_browser.cjs https://www.reserchos.com.tr https://real-assistans-for-academy.onrender.com/api /private/live-accounts.json /private/live-chat --allow-live-writes
```

Canlı dağıtımdan önce `0028_direct_messages` uygulanmış olmalıdır. Supabase SQL Editor için yalnız yeni tabloyu ekleyen `server/scripts/supabase_messaging_upgrade.sql` paketi Django migration DDL'siyle hazırlanmıştır. Paket mevcut özel şemayı ve 0027 geçmişini doğrular; takip edilmeyen mevcut tabloyu değiştirmez. Tekrar uygulanabilir. Mevcut public şemaya, hesaplara, projelere veya bildirimlere müdahale etmez. Standart Django ortamında aynı migration `manage.py migrate` ile operatör tarafından uygulanabilir; build/start scriptleri otomatik migration çalıştırmaz.

## İki hesapla sunum provası

Kullanıcı rehberi: [SUNUM_SENARYOSU.md](../demo/SUNUM_SENARYOSU.md). Kopyalanabilir proje/profil metinleri [sunum-senaryosu.json](../demo/sunum-senaryosu.json) içindedir; parola içermez.

`presentation_workflow.cjs` gerçek domain üzerinde sırasıyla giriş, araştırmacı arama, proje oluşturma, gerçek AI işinin kalıcı sonucunu bekleme, **beklenen ikinci hesabın gerçekten AI aday listesinde görünmesini**, aday satırından profil açma, mesajlı davet, mesajlı kabul, üyelik/erişim, aşama değiştirme, üyeyi çıkarma ve bildirim temizliğini doğrular. Hesap dosyasındaki ilk kişi yürütücü, ikinci kişi adaydır. Kendi oluşturduğu tek projeyi ve o projeye bağlı iki hesabın bildirimlerini temizler; hesapları silmez. Rapor proje ID'sini oluşturulur oluşturulmaz kaydeder; yarım kalan koşuda bu ID üzerinden yalnız o projenin temizliğini tamamlayın.

`prepare_presentation.cjs` önce başarılı ve temizlenmiş bir prova raporu ister. İki yeni hesabı gerçek Register ekranından açar; biyografileri Profile ekranından kaydeder ve gerçek AI analizini doğrular. Parolaları **ilk canlı işlemden önce Git dışındaki özel dosyaya** yazar. Kesintide aynı özel dosyayla devam edin; tekrar hesap veya parola üretmeyin. Bu hesaplar sunum için bilerek korunur.

```sh
node qa/presentation_workflow.cjs /private/ordered-two-accounts.json /private/first-scenario.json /private/rehearsal --allow-live-writes
node qa/prepare_presentation.cjs /private/rehearsal/report.json demo/sunum-senaryosu.json /private/presentation-accounts.json /private/setup/report.json --allow-live-writes
node qa/presentation_workflow.cjs /private/presentation-accounts.json demo/sunum-senaryosu.json /private/presentation-verification --allow-live-writes
```

Aynı Linux/Playwright/Chromium ve güvenilir HTTPS CA ön koşulları geçerlidir; sertifika doğrulamasını kapatmayın. İlk prova ve yeni hesap doğrulaması sırayla çalıştırılır. Sonrasında iki hesabın proje/bildirim sayısının sıfır olduğunu salt okunur kontrol edin. Sunum parolalarını Git'e, test raporuna veya konsola yazmayın.

## Sunumda görünen gerçek bekleme süreleri

[DEMO_LATENCY_REPORT.md](DEMO_LATENCY_REPORT.md), arayüzün ilk açılışını, bölümleri, giriş sonrası dashboard verisini, dizin/proje listesini ve oluştur düğmesinden gerçek AI önerisinin ekranda görünmesine kadar geçen süreyi ayrı gösterir. Eski 1.9 sn AI durum gözlemi toplam oluşturma süresi değildir. Son gözlemlerde gerçek yeni öneri 8–13 sn, zaten analiz edilmiş proje önerisini açmak yaklaşık 2.5 sn sürdü; sabit üst süre garantisi değildir.

`demo_latency.cjs` yalnız mevcut kontrollü legacy lead hesabında tek geçici proje oluşturur; profilleri/davetleri/mesajları değiştirmez. Gerçek AI embedding sonucunu doğrular ve yalnız kendi projesini temizler. İki koşuyu aynı anda başlatmayın.

```sh
node qa/demo_latency.cjs /private/legacy-accounts.json /private/demo-timing --allow-live-writes
```

Yerel production preview `127.0.0.1:4173` üzerinde `node qa/demo_feedback.cjs` tüm API'leri fixture ile karşılar. Yavaş liste yanıtında kaydedilmiş kartın görünmesini, kontrol isteklerinin üst üste binmemesini, açık panelin pending→completed güncellenmesini, AI hata mesajını, kimlik fallback'ini ve read-only kontrollerini doğrular. Bu fixture sonucu canlı AI gecikme ölçümü olarak sunulmaz.
