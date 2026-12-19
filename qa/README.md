# ResearchOS doğrulama çalışması

Canlı hedef: `https://www.reserchos.com.tr` (UI), `https://real-assistans-for-academy.onrender.com` (API).

- `live_functional_audit.py`: dört mevcut demo hesapla proje oluşturma, gerçek AI işi, aday önerileri, davet/katılım mesajı, kabul/ret/idempotence, üyelik, bildirim okuma/silme ve erişim kontrolleri. Yalnız kendi QA proje/bildirimlerini temizler; parola/token rapora yazılmaz. Canlı yazma için açık `--allow-live-writes` bayrağı gerekir.
- Backend: `python server/manage.py test core --settings=research_backend.settings_test --noinput`. PostgreSQL kapsamı için yalnız özel yerel Unix soketini kabul eden `settings_pg_rehearsal` kullanılır.
- Frontend: `npm --prefix client test`, `npm --prefix client run lint`, `npm --prefix client run build`.

Canlı yük testi yalnız okuma uçlarında 1→2→4→8 eşzamanlılıkla sınırlıdır. Hata, timeout veya yüksek gecikme artışında sonraki aşama durdurulur. İzole ortam stres testi ayrı değerlendirilir; ücretsiz Render için kapasite garantisi değildir.

Ayrı bir sohbet/DM modeli veya ekranı mevcut değildir. Mesajlaşma doğrulaması, mevcut işbirliği isteği mesajı ve karar cevabını kapsar. Eski public Supabase verisinin temizliği bu test çalışmasının parçası değildir.
