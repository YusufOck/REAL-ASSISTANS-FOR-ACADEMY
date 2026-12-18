# Yeni özel şemada kurtarma

Canlı `public` şema kayıtlı Django geçmişinden farklıdır: native `vector(768)`, eksik author ID/publication_type, composite primary key'ler, timezone olmayan tarihler ve ek kolon/trigger/RLS kuralları vardır. Bu kayıtlar doğrudan mevcut Django ORM yedeği ve temizliği için uygun değildir. Kullanıcı tüm eski hesapların dummy olduğunu doğruladı; bu onay değişmedi.

Yeni uygulama `researchos_recovery_v1` adlı özel şemada kurulacak. Eski public tabloları/verileri bu kurulumda değiştirilmez. Yeni şemanın Supabase Data API exposed schemas listesine eklenmesi gerekmez; uygulama Django API üzerinden çalışır. `PUBLIC`, `anon`, `authenticated`, `service_role` şema erişimleri verilmez.

## SQL Editor ile hazır kurulum

Kullanıcı Vercel ve Supabase'e erişebiliyor, Render/Shell erişimini bilmiyor. Terminal gerektirmeyen tam SQL kurulum dosyası hazırlandı:

- **Uygulanacak dosya:** `/workspace/.academy/recovery-install-final.sql` (131121 byte, 600, Git dışında).
- **Yeni giriş bilgileri:** `/workspace/.academy/live-recovery-accounts.json` (600, Git dışında). SQL yalnızca production PBKDF2 hash'leri içerir; ham parolalar bu ayrı dosyadadır.
- Dosya, yalnızca yeni özel şemanın DDL/INSERT/migration kayıtlarını içerir. Migration'lar yerel üretim ayarı/parola hasher'larıyla gerçekten çalıştırıldı; eski public migration geçmişine dokunulmaz.
- 4 hesap: demo.lead, demo.researcher, demo.partner ve yönetici demo.owner (`@researchos.example`). Bir proje, 5 tamamlanmış gerçek Gemini işi ve geçerli model/vektör bilgileri vardır. Anahtar/token/session dosyaya alınmaz.
- Mevcut aynı adlı şema varsa işlem hata verir; üzerine yazmaz. Kurulum transaction içindedir. COPY/psql komutları yoktur; Supabase SQL Editor'de dosyanın **tamamı** tek seferde çalıştırılır.
- Beklenen son JSON: schema `researchos_recovery_v1`, users=4, staff=1, researchers=4, projects=1, completed_ai_jobs=5, recovery_installed=true. Kullanıcıdan bu sonucu alın. Bu dosya henüz canlıda çalıştırılmadı.

`supabase_prepare_recovery_schema.sql` yalnızca boş namespace oluşturur. **Tam installer kullanılacaksa önce bu ayrı boş-şema dosyasını çalıştırmayın**; tam installer zaten namespace'i oluşturur. Önceden oluşturulmuş/yarım kalmış namespace varsa incelemeden drop veya overwrite yapılmaz.

## Gerçek doğrulamalar

Üretici kaynak: `server/scripts/export_recovery_sql.py`. Yalnızca `/workspace/.academy/pg-rehearsal` yerel soketine ve sabit `academy_sql_export` DB'sine bağlanabilir; canlı DATABASE_URL kullanılmaz. Kaynakta yalnızca yeni dört demo hesabı, production parola hash'leri, beş tamamlanmış AI işi ve boş session tablosu olması kontrol edilir. pg_dump INSERT formatı private ACL ve transaction ile sarılır. Çıktı dosyası ilk oluşturulduğu anda 600'dür, overwrite edilmez ve Git içine yazılamaz.

Son installer SHA256: `0f1b0179d7fbb7941222b1912ed15b2fcb9c06612d83d7d3ef30ba391e96428c`.

PostgreSQL 16.2 üzerinde installer gerçek SQL protokolüyle `academy_sql_restore_final` DB'sine uygulandı. Public'te sentetik vector(768), HNSW, büyük bütçe, composite PK, eski migration kaydı, RLS policy ve trigger vardı. Public'in dump'ı kurulum öncesi/sonrası aynı kaldı. İkinci kurulum DuplicateSchema ile reddedildi; yeni ve eski veriler değişmedi. Bu gerçek canlı yedeği değildir; canlı PG17.6/vector0.8.0 henüz agent tarafından bağlanılarak doğrulanmadı.

Dört production hash'li hesapla gerçek API login, JWT issuer, admin login ve Gemini verilerinden proje önerisi doğrulandı. Aynı signing key ile imzalı eski public token'ı, yeni owner ID'sini taşısa bile reddedildi. Raporlar `.academy/sql-install-final-verification.json` ve `sql-login-final-verification.json`.

## Backend geçişi ve eski veri temizliği

SQL kurulumunun tamamlanması canlı sitenin backend sürümünü değiştirmez. Depodaki backend adresi Render'a aittir; Vercel arayüzü barındırır. Render deployment erişimi henüz bulunmadı.

Yeni backend kodu dağıtılırken `DATABASE_SCHEMA=researchos_recovery_v1` ayarlanır. Aynı DATABASE_URL kullanılabilir; sadece seçilen şema değişir. SSL verify-full korunur. İstemci bağlantısının `current_schema()` ve `current_schemas(false)` sonuçları bu tek şemayı göstermeli; public fallback eklenmez. Pooler'ın bağlantı seçeneğini desteklediği gerçek bağlantıda kontrol edilir; doğrulama başarısızsa migration/seed/deployment ilerletilmez. Startup eksik migration, kolon/tip, etkin RLS veya dış FK farkında durur.

JWT issuer şemaya bağlıdır; yeni ID'lere eski access/refresh token'larla erişilemez. Web ve kalıcı analiz işçisi aynı şemayı kullanmalıdır. Yeni hesaplarla canlı giriş ve ekip akışı doğrulanır.

**Eski public dummy veriler henüz silinmedi.** Önce tam DB yedeği/geri dönüş doğrulanır ve mevcut ID kümesi dondurulur. Eski tablolar uyumsuz olduğu için `register_legacy_demo`/`demo_data --reset` bu public şemaya yönlendirilmez. Bunların temizliği gerçek PK/FK/trigger yapısını koruyan ayrı bir planla yapılır. Paylaşılan bölüm/yetenek/kataloglar ve sağlayıcı auth/storage/vault şemaları otomatik silinmez. Yeni özel şema başarılı olmadan veya yedek alınmadan `flush`, `DROP public`, migration ledger silme/fake yapılmaz.
