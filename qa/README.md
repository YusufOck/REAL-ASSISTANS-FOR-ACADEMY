# ResearchOS doğrulama çalışması

Son tamamlanan çalışma: [QA_REPORT.md](QA_REPORT.md). Sayısal özet: [results-summary.json](results-summary.json).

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

Ayrı bir sohbet/DM modeli veya ekranı mevcut değildir. Mesajlaşma doğrulaması, mevcut işbirliği isteği mesajı ve karar cevabını kapsar. Eski public Supabase verisinin temizliği bu test çalışmasının parçası değildir.
