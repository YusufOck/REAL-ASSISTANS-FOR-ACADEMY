# ResearchOS kurtarma kontrol noktası

## Kullanıcının hedefi
İncelemedeki sorunları düzelt, eski dummy verileri güvenli temizle ve giriş yapılabilen yeni demo veriler ekle. Kullanıcı kesintiden sonra bu dosyadan devam edilmesini istedi. Önce bu dosyayı ve RECOVERY_RUNBOOK.md'yi oku; çalışmayı sıfırdan başlatma.

## Son doğrulanmış sonuç
- PostgreSQL 16.2 üzerinde 81 backend testi geçti; temiz özel şema kurulumu, yeni yönetici login, eski veriyi koruma, native vector/RLS koruması, eski JWT reddi, SQL üretici ve CA sertifika korumaları dahil. SQLite'ta 74 test geçti, PostgreSQL'e özel 7 test atlandı.
- 5 frontend testi geçti; eşzamanlı token yenileme, başarısız login, sayfalama ve radar normalizasyonu dahil.
- `npm run lint`, `npm run build`, migration drift kontrolü ve `git diff --check` geçti.
- Headless Chromium: masaüstü login/radar/öneri, yerel API'ye yetenek kaydı, süresi dolan JWT'nin yenilenmesi, rol kontrolü, dizin/proje detayları ve mobil kayıt geçti. Testler ayrı `/workspace/.academy/e2e-latest.sqlite3` kopyasını kullandı.
- Gerçek Gemini: `gemini-3.1-flash-lite` ve 768 boyutlu `gemini-embedding-001` doğrulandı. Yerel 3 demo profilinin son analiz işleri tamamlandı; demo projesi için gerçek aday önerisi üretildi.
- Kurulum scripti yeniden çalıştırıldı; mevcut demo hesap/parolaları korunarak migration/build/statik dosya kontrolleri geçti. Bulut ortamı install_script/start_skill taslağı güncellendi; taslak kaydı yayın veya canlı deployment değildir.

## Tamamlanan kod çalışması
- [x] Profil sahipliği, proje yürütücü yetkisi, özel bildirim ve kaynak veri izinleri.
- [x] Davet alıcısı ve katılım isteğinde yürütücü doğrulaması; tekrar onay güvenliği.
- [x] Yetenek JSON/ilişkisel kayıtlarının aynı transaction içinde güncellenmesi; hata halinde eski geçerli verinin korunması.
- [x] Harici AI çağrılarını signal/API save yolundan çıkaran kalıcı AnalysisJob kuyruğu + worker; eski biyografi sonucunun yeniyi ezmesini engelleyen fingerprint.
- [x] Gerçek model/REST entegrasyonu, vektör doğrulaması ve farklı embedding modellerini karıştırmayan metadata.
- [x] Migration temiz kurulumunun onarılması; tarihi migration'dan canlı AI çağrısının kaldırılması.
- [x] 0022–0027: kuyruk, demo provenance, bildirim geçmişini silmeden benzersizlik, phase normalizasyonu ve embedding model bilgisi.
- [x] Öneri/polling/hata durumlarının arayüze bağlanması; canlıya sabitlenmiş skill API adresinin kaldırılması.
- [x] Tipler, lint hataları, token refresh, sayfalama, rol kontrolü, eksik grid görseli ve rota bazlı lazy loading.
- [x] Envanter, onaylı legacy ID kaydı, yedekli demo sıfırlama ve reindex yönetim komutları.

## Kesinlikle tamamlanmayan canlı işler
- [x] Kullanıcı Supabase SQL Editor'den salt okunur gerçek sayım/kolon/migration envanterini getirdi; özel dosyaya kaydedildi.
- [ ] Doğrudan Supabase bağlantı/parola doğrulaması. Ortamın PostgreSQL TCP engeli devam ediyor.
- [ ] Canlı geçmişteki iki ek migration kaydını ve üç ek kolonu uzlaştırma; ikinci salt okunur sorgunun çıktısı gerekiyor.
- [x] Kullanıcı mevcut araştırmacı hesaplarının tamamının kendisinin oluşturduğu dummy hesaplar olduğunu doğruladı.
- [ ] Envanterden mevcut tam hedef ID kümesini alma (ağ erişimi bekliyor).
- [ ] Üretim yedeği ve staging şema/migration yükseltme doğrulaması.
- [x] Yeni özel şemada canlı 4 demo hesap/1 proje/5 AI işi kuruldu; kullanıcı SQL Editor sonucuyla doğruladı.
- [x] Canlı Render backend dağıtımı; kullanıcı logunda gerçek CA indirme, schema gate, system check ve Live doğrulandı.
- [ ] Vercel/custom-domain frontend deployment, yeni hesaplarla canlı giriş ve eski dummy temizliği.

DATABASE_URL artık ortamda mevcut ve runtime binding ready. Host, kullanıcının verdiği `aws-1-ap-south-1.pooler.supabase.com:5432` ile eşleşti. Normal ve dış sandbox denemeleri DNS çözümlemesinde başarısız oldu. Doğrudan Google host DNS'i de çözümlenemiyor; HTTPS proxy üzerinden Gemini çalışıyor. VPN yok. Parolanın yanlış olduğunu varsayma ve yeni parola isteme; önce desteklenen PostgreSQL TCP/DNS yolunu sağla. **Canlı Supabase'e hiçbir yazma, migration veya silme yapılmadı.**

Kullanıcının son cevabı: “gerçek hesap yok, hepsi dummy, ben oluşturdum.” Mevcut Supabase araştırmacı hesaplarının tümü için temizlik yetkisi verilmiştir; yeniden tek tek hesap teyidi isteme. Bağlantı açılınca salt okunur envanterdeki tüm mevcut araştırmacı ID’lerini hedef planına al. Staff/superuser veya domain dışı bağımlılık görülürse erişim sürekliliğini ve yedekleri ayrıca koru. Auth tablosunda araştırmacı profiline bağlanmamış eski hesapları da envanterde ayrıca değerlendir; Dar `--researcher-ids` modu yalnızca verilen araştırmacı köklerini kapsar; kullanıcının tüm hesapların dummy olduğu onayı için `--all-accounts-confirmed` modu bağlanmamış hesapları ve eski yöneticileri de kapsar. Tüm eski hesapları temizleme tamamlandı diye raporlama. Ad/e-posta deseninden tahmin yürütmeye gerek yok. Gerekirse `server/scripts/supabase_inventory.sql` sahibinin Supabase SQL Editor'ünde salt okunur çalıştırılabilir. Çıktı kişisel veri içerir; özel tutulmalı.

## Dosyalar ve çalışan yerel ortam
- Repo: `/workspace/REAL-ASSISTANS-FOR-ACADEMY`. Yerel kurtarma dalı: `recovery/secure-academic-workflows` (son commit için `git log -1`). Kurtarma dalı GitHub'a push edildi; main ve canlı deployment değiştirilmedi.
- Python: `/workspace/.academy/venv/bin/python`; Node 24.
- Gerçek yerel DB: `/workspace/.academy/recovery.sqlite3`; `research_backend.settings_local` kullan. Ortamdaki canlı DATABASE_URL bu ayarda kullanılmaz.
- 3 demo hesap + 1 proje; rastgele parolalar `/workspace/.academy/demo-accounts.json`, izin 600, Git dışında. `demo.lead@researchos.example`, `demo.researcher@researchos.example`, `demo.partner@researchos.example`.
- Başlatma: ayrı kalıcı oturumlarda `bash /workspace/.academy/start-backend.sh`, `bash /workspace/.academy/start-worker.sh`, `bash /workspace/.academy/start-client.sh`.
- Yerel API 9000, Vite 5173; user-facing localhost linki oluşturma. Önizlemeyi yalnızca kullanıcı isterse Cloud runtime yönergeleriyle aç.
- Yeniden kurulum: `/workspace/.academy/install-recovery.sh`. Eski `academy_settings.py` migration bypass ayarı ve eski installer artık kullanılmamalı.
- Salt okunur readiness: `/workspace/.academy/venv/bin/python /workspace/.academy/smoke.py`. Mevcut demo hesaplarıyla giriş/okuma/refresh yapar, kayıt oluşturmaz/silmez.
- Gerçek testler ve üretim adımları: RECOVERY_RUNBOOK.md. Test/settings_local komutları canlı ayarlarla değiştirilerek körlemesine çalıştırılmaz.

## Sonraki devam adımları
1. `git status` ve son commit'i kontrol et; mevcut kullanıcı değişikliklerini koru.
2. Kullanıcının SQL Editor envanteri geldi; aynı ilk sorguyu veya parola teyidini yeniden isteme. `/workspace/.academy/live-inventory.json` ve `live-review-detailed.json` dosyalarını oku. Henüz doğrudan DB bağlantısı yok; aynı ağ koşullarında DNS denemelerini yineleme.
3. Güncel strateji **adım 6**: Yeni uygulamayı `researchos_recovery_v1` adlı temiz özel şemada kur. Public şemadaki vector/composite PK/missing ID/zaman dilimi farkları nedeniyle eski tabloları mevcut ORM ile temizlemeye çalışma. Eski kayıtları fake etmeye veya değiştirmeye gerek yok.
4. Kullanıcının tüm eski hesapların dummy olduğu onayı geçerli. Eski public verilerin temizliği, tam veritabanı yedeği ve yeni hesap/deployment doğrulamasından SONRA ayrıca planlanacak. `register_legacy_demo` eski uyumsuz public şema için kullanılmaz.
5. SQL kurulumu canlıda kullanıcı tarafından tamamlandı ve beklenen JSON geldi; installer'ı tekrar çalıştırma. **Adım 8'i ve recovery/RENDER_CUTOVER.md'yi oku.** Kullanıcı Render panelinde servisin göründüğünü doğruladı. Sonraki işlem mevcut backend'i kurtarma dalı + DATABASE_SCHEMA ile dağıtmaktır.

## Kurtarma adımı 2 — son ekler
- Canlı proxy durumundan kök neden doğrulandı: PostgreSQL TCP kapalı (`enabled=false`), provider ve domain grant yok. DNS denemelerini aynı şartlarla tekrarlamak çözüm değil.
- Kullanıcıya Render Shell / Supabase SQL Editor / TCP-VPN erişim yolları soruldu; henüz cevap yok. Bu kullanıcıdan yeni bir hesap-silme teyidi istemek değildir. Tüm hesapların dummy olduğu önceki onay geçerlidir.
- `register_legacy_demo --all-accounts-confirmed` eklendi: profili olmayan auth hesapları, eski staff/superuser ve bağlı admin günlüklerini de dondurur. Dar ID kapsamı hâlâ staff kayıtlarını reddeder.
- Eski kümede staff varsa `demo_data --reset` yeni erişilebilir yönetici oluşturur. Parola dosyası özeldir. Yedek artık ilk oluşturulduğu anda 600 izinlidir.
- Yedekten gerçek rollback testi geçti: orijinal kullanıcı parolası/grup/proje/fon/admin günlüğü geri yüklendi. Bunlar izole test DB'sindeydi; canlıya dokunulmadı.
- Django 4.2.16 -> 5.2.20 LTS. Yeni dependency seti temiz venv'de 33 paket; kullanılmayan Google SDK deklarasyonları kaldırıldı. STORAGES ayarı güncellendi; admin erişimi testi geçti.
- `server/start.sh`: web+worker supervisor, migration read-only gate ve sağlık kontrolü. Yerel süreçte gerçek Gemini işi tamamlandı; eksik migration bulunan DB kopyasında başlangıç güvenli biçimde reddedildi.
- `server/scripts/supabase_inventory.sql` artık kullanıcı için tek JSON çıktı veren salt okunur envanter. Doğrudan panelde çalıştırılırsa canlı şema hazırlığı ilerleyebilir.
- Bir sonraki operasyon, erişim yoluna göre bu envanteri almak ve canlı tam yedeği doğrulamaktır. GitHub kurtarma dalı yayımlanacaksa main'e geçme; mevcut kurtarma dalını push et. Main/live deployment yedek ve şema provası tamamlanmadan yapılmadı.

## Kurtarma adımı 3 — yönetici ve eşleştirme tutarlılığı
- Admin panelinde yetenek ekleme/düzenleme/silme/yeniden adlandırma ve inline kayıtlar da canonical JSON + ilişkisel veriyi birlikte güncelliyor; ağ çağrısı yapmadan embedding işi kuyruğa ekleniyor.
- Ham AI metadata admin formunda salt okunur; iş birliği onayı admin formundan bağımsız, eksik üyelik oluşturacak şekilde değiştirilemiyor. Proje metni admin'den değişince yeniden analiz kuyruğa alınıyor.
- 0–100 puan doğrulayıcıları ve açıklaması `0027_alter_researcherskill_level` ile tutarlı; eski değerler körlemesine ölçeklenmedi/silinmedi.
- Yalnızca farklı bölüm bilgisi, uzmanlık eşleşmesi olmadan aday önerisi üretmiyor; yönetici/boş uzmanlık profilleri önerilmiyor.
- Temiz Python 3.12 / Django 5.2.20 LTS ortamında 58 backend testi geçti. 0021'den en son migration'a veri koruyan yükseltme testi dinamik son migration'ı kullanıyor.
- GitHub kurtarma dalı mevcut; main/live değiştirilmedi. İlk canlı adım kullanıcıdan gelecek salt okunur Supabase envanteri veya Render Shell erişimidir.
- Agent browser üzerinden Supabase sayfası açılmadı ve hesap oturumu yoklanmadı; yalnızca tarayıcı kullanım koşulları okundu. Panelde işlem yapılmış gibi raporlama.

## Kurtarma adımı 4 — envanter inceleme kapısı
- Yeni `review_recovery_inventory --input ... --output ...` komutu SQL Editor JSON'unu gerçek migration durumuyla **veritabanına bağlanmadan** karşılaştırır.
- Eksik/önden eklenmiş kolon, migration geçmişinde boşluk, kaynakta olmayan migration ve geçmişi olmayan mevcut veriler yükseltme öncesi engel olarak raporlanır. Kör `--fake` yapılmaz.
- Kolon incelemesi yalnızca kolon adlarını ve migration geçmişini kapsar; kolon tipleri/constraint'ler, tam yedek ve PostgreSQL staging provası hâlâ ayrıca gereklidir.
- Yerel salt okunur envanterde CLI gerçek dosyayla çalıştırıldı: inceleme geçti, fark yok, bekleyen migration yok. Bu canlı Supabase sonucu değildir.
- Temiz Django 5.2 ortamında toplam 58 backend testi geçti.
- Bu aşamada ilk SQL Editor sonucu bekleniyordu; sonuç sonraki adımda geldi. Güncel engel ve beklenen ikinci sorgu aşağıdaki adım 5'tedir. Canlıya yazma/silme/deployment yapılmadı.

## Kurtarma adımı 5 — gerçek canlı envanter ve PostgreSQL doğrulaması
- Kullanıcı ilk sorgunun sonucunu getirdi: **28 auth kullanıcısı, 1 staff/superuser, 105 araştırmacı, 57 proje, profili olmayan 1 auth hesabı**. Tümü dummy olduğu önceki onay geçerlidir; tekrar sorma.
- Orijinal JSON `/workspace/.academy/live-inventory.json` (600), çevrimdışı rapor `live-review-detailed.json`. Rapor başarısızdır; yükseltme engelleri gerçektir. Kaynakta olmayan `0005_projectresearcher_contribution_pct_and_more` ve `0011_project_budget_researcher_idx_researcher_name_and_more` kayıtları var. Bilinen 0021 durumuna göre ek kolonlar: `project.budget`, `project.updated_at`, `researcher.updated_at`.
- Tüm uzak dallar fetch edilip geçmiş arandı. 0005'in asıl dosyası `origin/backendpartYusuf` / `062e1c97c49afe5e7a2e48a5fd25dfaa73080026` içinde bulundu ve `.py.txt` olarak arşivlendi. Django graph'ına eklenmedi; mevcut 0005 ile işlemleri örtüşüyor. 0011'in asıl dosyası bulunamadı. Detay: `recovery/legacy_migrations/README.md`.
- Offline reviewer artık bilinmeyen migration engelini koruyarak bilinen prefix ile **yalnızca tanısal** kolon farklarını da gösterir. Filtrelenmiş geçmişi gerçek envanter diye kullanmaz.
- `assert_cleanup_schema`, kayıt/seed/reset öncesinde bilinmeyen veya bekleyen core migration, ORM dışında kalan kolon ve PostgreSQL'de yedek planı dışındaki tabloların FK bağlantılarını engeller. Böylece Django fixture'ına girmeyen veriler sessizce silinmez. M2M through kolonları da kontrol edilir. Bu kapı tam yedeğin veya tip/constraint doğrulamasının yerine geçmez.
- Yeni `check_recovery_schema` salt okunur komutu üretim başlangıcına da eklendi. Migration kontrolünden sonra şema farkı varsa web/worker başlamaz. Yerel asıl SQLite DB üzerinde geçti.
- `pgserver==0.1.4` araç amaçlı `/workspace/.academy/pg-tools` içine kullanıcı düzeyinde kuruldu; uygulama bağımlılığı değildir. PostgreSQL **16.2**, yalnızca `/workspace/.academy/pg-rehearsal` Unix soketini dinliyor; TCP veya canlı bağlantı kullanmıyor. Araç runtime klasörü `.academy/pg-runtime`.
- Test ayarı `/workspace/.academy/settings_pg_rehearsal.py` yalnızca bu soketi kabul eder, canlı DATABASE_URL okumaz. Test komutu: `PYTHONPATH=/workspace/.academy /workspace/.academy/clean-python52/bin/python server/manage.py test core --settings=settings_pg_rehearsal --noinput`. 66/66 geçti. SQLite 63 geçti + 3 PG testi atlandı. Model drift/shell syntax/diff kontrolleri geçti. Frontend değişmedi.
- Ortam uyanınca yerel PG durmuşsa `/workspace/.academy/pg-tools/bin/python /workspace/.academy/start-pg-rehearsal.py` ile yalnızca bu özel test sunucusunu yeniden başlat. Asıl uygulama SQLite kullanmayı sürdürür; PG kurulumu canlı Supabase erişimi açmaz.
- SQL dosyası `server/scripts/supabase_schema_details.sql`: yalnızca üç ek kolonun kesin tip/default/null bilgisi, etkilenen üç tablonun indeks/constraint bilgisi, trigger adları ve ilgili migration zamanları. PG testinde sentetik kolonlarla doğru metadata ürettiği ve `transaction_read_only=on` olduğu doğrulandı. Bu testteki kolon tipleri canlı tipler değildir.
- Bu aşamada ikinci sorgu bekleniyordu; adım 6'da ikinci ve toplu sorgunun tamamı geldi. Artık metadata sorgusu isteme. **Canlı migration/silme/deployment yok; main değişmedi.**

## Kurtarma adımı 6 — tüm canlı farklar ve temiz özel şema
- İkinci çıktı dosyası `/workspace/.academy/live-schema-details.json` (600). Sonra `supabase_recovery_diagnostics.sql` toplu sorgusu hazırlandı; kullanıcı bunun TAM sonucunu async cevabıyla getirdi. Yeniden sorgu isteme. Onaylı bulgular `/workspace/.academy/live-diagnostics-findings.json` (600); bu normalize edilmiş nottur, ham export değildir.
- Canlı PG17.6 / vector0.8.0. `researcher.embedding` kesin **vector(768)**; proje embedding JSONB. Üç eski `created_at` (project/researcher/publication) timestamp WITHOUT timezone ve nullable. `author_publication.id` yok; PK `(publication_id,researcher_id)`; author_order integer (model smallint). `publication.publication_type` yok. `researcher_skill` id bigint olsa da PK `(researcher_id,skill_id)`, model PK id. Üyelik role varchar50/model100, request_type varchar50/model20. Birçok nullable/unique farkı da var.
- SQL Editor rolü postgres, superuser=false, bypass_rls=true. RLS project/researcher/collaboration_request/notification tablolarında açık; bu rolde etkin filtre yok. Project/researcher public SELECT true politikaları var. Üç trigger: public.project_search_trigger(), public.update_updated_at_column(). Gövdeler paylaşılmadı; isim/definition/md5 var. Public veriler yeni özel şemaya otomatik taşınmayacak.
- Yeni kod: `DATABASE_SCHEMA=researchos_recovery_v1`, tek namespace search_path; **public fallback yok**. Sadece researchos_recovery_ prefix ve güvenli küçük harf/rakam/_ kabul ediliyor. Seçili schema/startup eşleşmesi kontrol ediliyor. Boş namespace oluşturma SQL'i `server/scripts/supabase_prepare_recovery_schema.sql`; mevcut namespace'i overwrite etmez ve public veriyi değiştirmez. Henüz canlıda çalıştırılmadı.
- Yeni özel şema JWT issuer ile bağlanıyor; eski public token'larının aynı signing key ve çakışan kullanıcı ID'leriyle yeni hesaplara erişmesi engelleniyor. Access ve refresh token'larının reddi test edildi.
- `demo_data --apply --with-admin` yeni temiz şemada 3 demo + rastgele parolalı demo.owner yöneticisi oluşturur. Dosyalar 600/Git dışında; mevcut dataset/credential dosyası ezilmez. 0025 data migration alias kullanır.
- Tip kontrolü artık native vector/JSON uyuşmazlığında silmeyi durduruyor. Gerçek efektif RLS varsa eksik envanterle cleanup yapmıyor; RLS kapatılmıyor. Auth auto-created M2M surrogate ID integer/bigint farkı anlamlı veri kaybı olmadığı için destekleniyor; gerçek hedef FK ve domain PK tipleri gevşetilmedi.
- API ters tarih aralığı ve negatif estimated_budget için 400 verir; kısmi güncellemede mevcut karşı tarih dikkate alınır. Henüz ilave schema migration oluşturulmadı.
- İzole PG testi: public içinde sentetik vector(768), HNSW, büyük bütçe, RLS policy, trigger ve iki eski migration kaydıyla özel şema kuruldu. Tüm migration'lar, 4 yeni hesap, yönetici/API login, eski token reddi geçti; eski public değerler/trigger/geçmiş değişmedi. Bu gerçek public kopyası değildir. Suite PG73/73; SQLite66+7skip; model drift yok. Frontend değişmedi.
- Bu aşamada başlatılan SQL Editor kurulum işi **adım 7'de tamamlandı**. Kaynak/restore ayarları ve özel dosyalar aşağıdadır. Kullanıcıdan terminal erişimini veya aynı metadata sorgularını yeniden isteme.
- `pg_dump` mevcut: `/workspace/.academy/pg-tools/lib/python3.12/site-packages/pgserver/pginstall/bin/pg_dump` (PG16.2). Araç modülünü import etmek gerekirse XDG_RUNTIME_DIR=/workspace/.academy/pg-runtime. Normal `rg --files` bin dosyalarını ignore nedeniyle göstermeyebilir; bilinen dizinde `ls` doğrulandı.
- Bu aşamanın başlangıcında kaynak/restore DB ve SQL dosyaları yoktu; adım 7'de oluşturuldu. Son commit için `git log -1` oku. **Canlı yazma/silme/deployment yok.**

## Kurtarma adımı 7 — SQL Editor kurulumu hazır
- **Kullanıcıya verilecek tek dosya:** `/workspace/.academy/recovery-install-final.sql`, 131121 byte, mode600, SHA256 `0f1b0179d7fbb7941222b1912ed15b2fcb9c06612d83d7d3ef30ba391e96428c`. Dosyanın tamamı Supabase SQL Editor'de yeni sorguda çalıştırılmalı. Henüz canlıda çalıştırılmadı. Ayrı `supabase_prepare_recovery_schema.sql` önce uygulanmamalı; installer zaten şemayı CREATE eder. Aynı şema mevcutsa hata verir, overwrite etmez.
- **Giriş bilgileri:** `/workspace/.academy/live-recovery-accounts.json`, 4 hesap (lead/researcher/partner/owner), rastgele parolalar, mode600. SQL yalnızca production PBKDF2 hash'leri içerir. Ham parolayı veya hash'leri sohbete/commit'e basma. Yeni hesaplar eski canlı frontend/backend'e henüz bağlı değildir; o bağlantı deployment sonrası kurulacak.
- Kaynak DB `academy_sql_export`, hedef namespace researchos_recovery_v1; yerel soket. Ayar `/workspace/.academy/settings_sql_export.py` production parola hasher'larını kullanır, canlı DATABASE_URL okumaz. Migration'lar gerçekten çalıştı. Gerçek Gemini ile 5 iş tamamlandı; 768 boyutlu yeni model vektörleri ve model metadata üretildi. Anahtar veya session dump'a alınmadı.
- Üretici Git kaynağı `server/scripts/export_recovery_sql.py`: sadece yerel soket/sabit kaynak DB, tamamlanmış iş/hesap/hash/session kontrolü, private dosya, COPY/psql/public/destructive DDL reddi. SQL ayarları transaction-local; multiline INSERT verileri değiştirilmez. Generated SQL/credentials Git DIŞINDA kalır.
- Son SQL dosyası gerçek simple SQL protokolüyle `academy_sql_restore_final` DB'sine restore edildi. Public'te sentetik vector/HNSW, 16 haneli bütçe, composite PK, eski auth/ledger, RLS policy/trigger vardı. Public dump SHA256 önce/sonra aynı. Aynı SQL ikinci defa DuplicateSchema ile reddedildi, iki şema da değişmedi. Rapor `/workspace/.academy/sql-install-final-verification.json` (600). Bu canlı yedeği değildir.
- Restore edilmiş 4 hesapla gerçek API login (production hasher), admin login, yeni issuer, proje önerisi ve aynı-key/aynı-owner-ID eski token reddi geçti. Ayar `/workspace/.academy/settings_sql_restore_final.py`; script `verify-sql-login-final.py`; rapor `sql-login-final-verification.json` (600). İlk taslaklara ait `recovery-install.sql`, `recovery-install-v2.sql`, `academy_sql_restore` de vardır; **kullanıcıya yalnızca FINAL dosyayı ver**.
- Son kontrol: PG77/77, SQLite70+7skip, migration drift yok, build/start shell syntax ve diff check geçti. Frontend değişmedi. Kod/plan kurtarma dalına kaydedilecek; main/live değiştirilmedi.
- Detaylı plan `recovery/PRIVATE_SCHEMA_RECOVERY.md`. Kullanıcı Render'ı bilmiyor; kodun backend adresi Render'a ait, Vercel UI ve Supabase veri katmanı. SQL kurulumu Render erişimi gerektirmiyor. Canlı backend dağıtım erişimi henüz bulunmadı; kullanıcıyı çoklu panel işiyle bölmeden önce SQL sonucunu al.
- Beklenen postflight: recovery_installed=true, schema=researchos_recovery_v1, users=4, staff=1, researchers=4, projects=1, completed_ai_jobs=5. Kullanıcı bunu getirince yeni DB kurulumu doğrulanır; sonra backend deployment ve **tam yedekten sonra** eski public dummy temizliği sürer. Eski dummy veriler silindi diye raporlama.

## Kurtarma adımı 8 — canlı veri kuruldu, Render erişimi bulundu
- Kullanıcı tam beklenen `recovery_install_result` JSON'unu getirdi: researchos_recovery_v1, 4 user/4 researcher/1 staff/1 project/5 completed AI job, installed=true, public_data_changed=false. Makbuz `.academy/live-install-receipt.json` (600). Bu kullanıcı SQL Editor doğrulamasıdır; agent TCP bağlantısı hâlâ yok. **Canlıda yeni şema/veri artık mevcut; önceki “canlı yazma yok” notları tarihidir. Eski public veriler silinmedi.**
- Kullanıcı https://dashboard.render.com panelinde ilgili servisin göründüğünü doğruladı. Artık “Render erişimin var mı?” diye yeniden sorma. Agent browser oturumu yoklanmadı; kullanıcı kendi panelini kullanıyor.
- `server/render.yaml` DATABASE_SCHEMA=researchos_recovery_v1 içeriyor. Mevcut Git servisinde bunu Environment'a ayrıca eklemek gerekir. Somut ayar listesi `recovery/RENDER_CUTOVER.md`.
- Backend branch recovery/secure-academic-workflows; Root Directory server; build bash build.sh; start bash start.sh; health /health/; PYTHON_VERSION 3.12.14. Mevcut DATABASE_URL/SECRET_KEY korunur; GEMINI_API_KEY Render'da da olmalı. Anahtar/parolayı sohbete isteme. Build/start'a migration/reset eklenmez.
- Sıradaki kullanıcı adımı bu ayarları mevcut servise kaydedip Manual Deploy > Deploy latest commit yapmak ve Live/failed sonucunu getirmek. Hatalarda hassas değerler dışındaki ilk traceback gerekir. Sonra backend sağlık/login ve Vercel istemci dağıtımı; eski veriler ancak tam yedek ve yeni sürüm kontrolü sonrası temizlenir. Main değiştirilmedi.

## Render ekran görüntüsünden güncelleme
- Kullanıcı Settings ekranını paylaştı ve ayarların nereden yapılacağını sordu. Gerçek servis adı REAL-ASSISTANS-FOR-ACADEMY, URL **https://real-assistans-for-academy.onrender.com**; önceki -cbun adresinden farklı. GitHub repository doğru, branch main, görünen commit d06a125. Servis Free, **Suspended by you**; üst mor bantta Resume service var.
- Sağ Settings iç navigasyonunda Build/Deploy/Health Checks bağlantıları görünüyor. Kullanıcıyı önce sağdaki Build'e ve alanların Edit düğmelerine yönlendir; görünmeyen Environment Variables menüsü için kesin yer tahmin etme. İlk yapılandırma tamamlandıktan sonra Resume service gerekir.
- Gerçek host backend ALLOWED_HOSTS'a eklendi, client/.env.production varsayılan API adresi bu servise düzeltildi. Vercel Environment'ta VITE_API_URL override varsa deployment sırasında ayrıca gerçek URL ile güncellenecek. Yeni özel veri zaten canlıda kurulu; backend/frontend dağıtımı hâlâ bekliyor. Eski dummy temizlik aşamasına geçilmedi.

## Render Environment düzenleme ekranı
- Kullanıcı environment değerlerinin nereden alınacağını karıştırdı; bir sonraki adımı kısa ve somut ver. Hiçbir parola/key'i sohbete isteme. Ekran görüntüsünde yalnızca PYTHON_VERSION=3.8.10 var; DATABASE_URL/SECRET_KEY mevcut diye varsayma. Son ekran Edit açık: sol altta Add variable ve yanında aşağı ok, sağda Save/Cancel.
- Kullanıcı için `/workspace/.academy/render-settings.env` (600, Git DIŞINDA) hazırlandı. **Üç yeni satır**: mevcut güvenli ortamdan DATABASE_URL (beklenen host/user doğrulandı), DATABASE_SCHEMA=researchos_recovery_v1 ve yeni güçlü rastgele SECRET_KEY. dotenv ile round-trip doğrulandı; gerçek değerler log/chat'e basılmadı. **Dosyayı overwrite/regenerate etme**, yeni key'le ilerle. İlk dört satırlı taslaktaki PYTHON_VERSION kaldırılırken SECRET_KEY korundu.
- Mevcut PYTHON_VERSION satırı kullanıcı tarafından 3.8.10'dan **3.12.14**'e değiştirilecek. Sonra bu özel dosya Add variable yanındaki ok > Add from .env içe aktarımına yapıştırılacak; bu şekilde Python satırı yinelenmez. Import menüsü görünmezse kullanıcıya menüyü gösterip kesin label'ı oku.
- GEMINI_API_KEY bu dosyada YOK. Cloud'daki domain-scoped proxy secret Render'a taşınabilir ham anahtar sayılmaz. Kullanıcı kendi gerçek anahtarını Google AI Studio'dan Render'a ayrıca yapıştıracak; sohbete isteme. Başlatmadan önce bu satır da tamamlanmalı.
- Branch recovery/secure-academic-workflows, root server/, build bash build.sh, start bash start.sh, environment ve askıdan çıkarma adımları hâlâ kullanıcı tarafında tamamlanıyor. Henüz Live/health/login doğrulaması gelmedi. Yeni DB kurulumu tamam; eski public data korunuyor.

## İlk gerçek Render dağıtımı — CA doğrulama hatası
- Kullanıcı gerçek deploy log'unu verdi: attachment `/workspace/attachments/b7bc7a97-fc4b-4845-9bed-a43d1629ddbd/Yapıştırılan metin.txt`. Render e91ab1f kodunu doğru recovery branch'inden aldı, **Python3.12.14 kurdu**, pip/collectstatic/build başarılı. bash start.sh başladı; migrate --check'in bağlantı açma aşamasında Supabase pooler `SSL error: certificate verify failed` ile durdu. DNS/5432 erişimi Render'da var; şifre doğrulaması veya schema check aşamasına henüz ulaşılmadı. Public veriye yazılmadı.
- Resmi Supabase SSL rehberi verify-full için Supabase CA'sının güven deposuna eklenmesini istiyor. Kaynak incelendi: https://supabase.com/docs/guides/platform/ssl-enforcement ve Supabase GitHub apps/studio/hooks/custom-content/custom-content.json. Dashboard'un prod sertifika adresi **https://supabase-downloads.s3-ap-southeast-1.amazonaws.com/prod/ssl/prod-ca-2021.crt** olarak doğrulandı. CA rastgele mirror'dan alınmadı.
- Cloud'da bu S3 hostuna CONNECT 403 politika engeli var; tekrar deneme/verify kapatma yapılmadı. Render build adımı, resmi HTTPS adresinden public CA'yı kendi ortamında indirecek. Bu normal uygulama build bağımlılığıdır; Cloud'a engelli veri geri taşıyan servis kurulmadı.
- Yeni `server/scripts/prepare_database_ca.py`: HTTPS doğrulaması açık, redirect kabul etmiyor, HTTP200/single public PEM doğrulaması, ssl ile parse, certifi Mozilla köklerine Supabase CA ekleme, atomik `.certs/database-ca.pem` yazımı. Download/PEM/redirect hatasında build durur ve eski dosya korunur. Private key içerik reddedilir. `.certs` Git dışında.
- `server/build.sh` pip sonrası CA hazırlığını çalıştırır. Üretim sslrootcert bu bundle'ı varsayar; **sslmode=verify-full** korunur. PGSSLROOTCERT manuel override mevcutsa otomatik indirme atlanır ve override korunur. Kullanıcının Render environment'ına yeni değer eklemesi gerekmiyor.
- 4 yeni CA testi: HTTPS çağrı biçimi, gerçek test-CA/server sertifikasıyla OpenSSL chain/hostname başarılı, yanlış hostname reddi, HTTP/bozuk PEM/private key/redirect reddi ve eski trust dosyasının korunması. Canlı CA dosyası Cloud'a indirilemedi; gerçek Render el sıkışması yeni deploy ile doğrulanacak. Bu sınırı gizleme.
- Güncel suite **PG81/81 geçti**, SQLite74+7skip; migration drift, shell syntax ve diff check geçti. Local PG restart ilk 10s recovery'de timeout verdi; sonra recovery tamamlandı, accepting connections. Kaynak/restore DB'lere reset yapılmadı. pgserver hata halinde tüm log'u döküyor; yeniden kör başlatma veya tüm log'u basma. pg_isready -U postgres -d postgres ile bak.
- Sonraki kullanıcı adımı **Manual Deploy > Deploy latest commit**; başka ayar veya yeni key/şifre isteme. Build log'da yeni CA hazırlama satırı ve sonra startup sonucu gerekir. Eski dummy temizliği hâlâ ertelenmiş; backend Live/giriş doğrulaması yok.

## Render canlı, özel alan adı testi ağ iznine takıldı
- Kullanıcı yeni log'u yükledi: `/workspace/attachments/06df4471-77f4-4b21-9a2d-ec4aed5cdcab/Yapıştırılan metin.txt`. Resmî CA bundle Render build'ında gerçekten hazırlandı. `migrate --check`, **Recovery schema gate passed**, system check geçti. Gunicorn 0.0.0.0:10000 açıldı; **16:26:12 UTC Your service is live**. URL https://real-assistans-for-academy.onrender.com. TLS ve Supavisor schema seçimi artık gerçek Render bağlantısında çalışıyor. Yeniden deploy veya parola/CA değişikliği isteme.
- Kullanıcı açıkça “gir test et ama Vercel üzerinden domain name ile” istedi. Projedeki custom domain **https://reserchos.com.tr** üzerinden UI testi başlatıldı; alternatif localhost/Render sayfasını custom-domain testi diye sayma.
- CUA Browser plugin `Browser Use could not read requirements` verdi. İzin verilmiş native Chrome fallback kullanıldı: önce cua.getState, Sky screenshot/list_windows, ardından `cua.getApp({windowId:27262979})`; AX sadece x11. Sky press_key ATSPI yok diye başarısız, documented native App click/pressKey/paste ile URL açıldı. Sayfada **ERR_TUNNEL_CONNECTION_FAILED** görüldü. Site UI/login yüklenmedi, hiçbir parola girilmedi. Native tarayıcı halen bu hata sayfasında; runtime yeniden bağlanırsa yeni window ID'yi envanterden al. Browser complete marker bir kere verildi.
- Cloud runtime gözlemi güncel/enforced: özel HTTP host izni yalnızca generativelanguage.googleapis.com; custom domain ve backend allowlist'te yok. Bu, sitenin kapalı olduğuna dair kanıt değil; Cloud ağ engelidir. IP/proxy/başka araçla bypass yok.
- Mevcut draft okundu; yalnızca network alanı güncellendi. Taslak kaydı **saved**, revision2, requires_publish=true. Custom hostlar: generativelanguage.googleapis.com (korundu), reserchos.com.tr, www.reserchos.com.tr, real-assistans-for-academy.onrender.com. Paket presetleri/secret/runtime binding korunuyor; GEMINI_API_KEY has_saved_binding=true, DATABASE_URL requirement hâlâ mevcut. Henüz runtime'a uygulanmadı. read draft tekrar edilerek persistence doğrulandı.
- Bu sohbette cloud_environment.request_changes aracı yok; yalnızca draft yazılabiliyor. Owner Codex bulut ortamı ayarlarında taslağı inceleyip kaydet/yayınla ve uygun **Apply to this chat / Bu sohbete uygula** akışıyla erişimi uygulamalı. Render Environment ekranından yapılacak değişiklik değildir. Config review için async input aracı kullanma; normal yönlendirme ver. Uygulama sonrası environment_status observations_current/network.state enforced ve gerçek host izinlerini tekrar kontrol et, ardından taze bağlantıyla yeniden dene. Taslak saved diye erişim çalışıyor sanma.
- Devam testi: önce domain HTML/asset'lerinde yeni API hostunun real-assistans-for-academy.onrender.com olduğunu ve gerçek uygulamanın yüklendiğini doğrula; eski -cbun API'ye yeni parolaları göndermeden Vercel'in kurtarma frontend'ini dağıttığını kontrol et. Sonra özel `.academy/live-recovery-accounts.json` ile custom-domain login/radar/proje/öneri akışını test et; credential/token loglama. Frontend dosyası varsayılan API hostu doğru, ancak canlı Vercel deployment/env override henüz gözlenmedi. Bu testler **henüz yapılmadı**. Backend Render Live doğrulaması bunların yerine geçmez.
- Eski public dummy veriler silinmedi; yeni şema ve hesaplar Supabase'de mevcut. Tam yedek ve yeni sürüm/giriş doğrulanmadan temizlik yok. Main değişmedi.
