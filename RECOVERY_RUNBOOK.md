# ResearchOS kurtarma ve devam rehberi

**Güncel canlı yol:** [Özel şema kurtarma planı](recovery/PRIVATE_SCHEMA_RECOVERY.md). Tüm canlı metadata geldi; uyumsuz eski public tablolarını mevcut ORM ile temizlemeyin. Yeni şema ve 4 erişilebilir hesabı SQL Editor'de kuran özel dosya hazır. Aşağıdaki eski public migration/legacy kayıt adımları yalnızca uyumlu şemalar için geçerlidir; gerçek public şemaya uygulanmaz. Backend deployment ve yedekli eski veri temizliği henüz yapılmadı.

## Durum ve güvenli sınırlar

Kod ve testler bu checkout'ta hazır. Canlıya deployment veya Supabase üzerinde migration/silme yapılmadı. Canlı bağlantı ayarı mevcut, fakat bu ortamda PostgreSQL TCP kapalı; parola henüz agent tarafından doğrulanmadı. Kullanıcı SQL Editor üzerinden metadata getirdi ve yeni özel şemayı bu yoldan kurabilecek. Tam SQL dosyası `.academy/recovery-install-final.sql`; uygulama ve doğrulama yolu yukarıdaki özel şema planındadır. HTTPS üzerinden çalışan Gemini anahtarı doğrulandı.

`RECOVERY_CHECKPOINT.md` kesintiden sonra devam noktasıdır. `/workspace/RESEARCHOS-INCELEME.md` eski bulguları içerir; güncel düzeltme durumu checkpoint ve test sonuçlarıdır.

## Canlı kurtarmanın sıradaki adımı

Bu ortamın canlı proxy durumunda `policy.tcp.enabled=false`; sorun yalnızca DNS değildir. TCP izni olmadan PostgreSQL'e erişim denenip başarısız parola sonucu çıkarılmamalı. Supabase panelinin SQL Editor bölümünde `server/scripts/supabase_inventory.sql` salt okunur çalıştırılabilir. Tek JSON sonucu şema/migration/sayım bilgisidir; parola veya API anahtarı seçmez. Render Shell varsa mevcut sunucunun PostgreSQL bağlantısı kullanılabilir; erişim yolu netleşmeden canlı işlem yapılmaz.

## Yerel geliştirme

Node 24, Python 3.12 ve Django 5.2.20 LTS kullanıldı. Yeni requirements temiz sanal ortamda 33 paketle doğrulandı; kullanılmayan eski Google SDK bağımlılıkları kaldırıldı. Depo kökünden:

```sh
export UV_CACHE_DIR=/workspace/.uv-cache
uv venv --allow-existing /workspace/.academy/venv --python 3.12
uv pip install --python /workspace/.academy/venv/bin/python -r server/requirements.txt
npm --prefix client ci --cache /workspace/.npm-cache
export LOCAL_DATABASE_PATH=/workspace/.academy/recovery.sqlite3
/workspace/.academy/venv/bin/python server/manage.py migrate --settings=research_backend.settings_local
/workspace/.academy/venv/bin/python server/manage.py collectstatic --settings=research_backend.settings_local --noinput
```

`settings_local` her zaman yerel SQLite kullanır; ortamdaki `DATABASE_URL` değerine bağlanmaz. Gerçek migration geçmişi çalıştırılır; eski `/workspace/.academy/academy_settings.py` bypass ayarı artık kullanılmamalı.

Ayrı kalıcı terminal oturumlarında, aynı `LOCAL_DATABASE_PATH` ile:

```sh
/workspace/.academy/venv/bin/python server/manage.py runserver 127.0.0.1:9000 --settings=research_backend.settings_local --noreload
/workspace/.academy/venv/bin/python server/manage.py process_analysis_jobs --settings=research_backend.settings_local
npm --prefix client run dev
```

Frontend API yolu `/backend/api`; Vite bunu 9000 portundaki Django'ya yönlendirir. Üretimde `VITE_API_URL` backend origin'i olmalı; sonuna `/api` eklemeyin. Bu origin derleme sırasında belirlenir. Geliştirme servisleri döngüsel adreslere bağlanır; kullanıcı önizlemesi için Cloud runtime yönergeleri ayrıca uygulanmalı.

## Yeni demo hesapları

```sh
/workspace/.academy/venv/bin/python server/manage.py demo_data --settings=research_backend.settings_local
/workspace/.academy/venv/bin/python server/manage.py demo_data --settings=research_backend.settings_local --apply --credentials-file /workspace/.academy/demo-accounts.json
```

İlk komut yalnızca envanter gösterir. İkinci komut 3 hesap ve 1 proje oluşturur; parolalar rastgele üretilir ve 600 izinli dosyada tutulur. Dosyayı Git'e eklemeyin. Kullanıcı adı e-posta adresidir. İlk kurulumdaki üç demo kullanıcı yetkili Django yöneticisi değildir. Eski kayıt kümesi yönetici hesabı içeriyorsa sıfırlama, erişimi korumak için ayrıca rastgele parolalı `demo.owner@researchos.example` yöneticisi oluşturur; onun bilgileri de aynı özel dosyada tutulur.

Hesaplar: `demo.lead@researchos.example`, `demo.researcher@researchos.example`, `demo.partner@researchos.example`. Bu adresler gerçek kişilere ait değildir. Aynı dataset tekrar oluşturulmaz, mevcut parola dosyası ezilmez.

Gerçek AI analizi için:

```sh
/workspace/.academy/venv/bin/python server/manage.py reindex_demo --settings=research_backend.settings_local --apply
/workspace/.academy/venv/bin/python server/manage.py process_analysis_jobs --settings=research_backend.settings_local --once
```

Gemini anahtarı yalnızca backend'de `GEMINI_API_KEY` üzerinden okunur. Model varsayılanları `gemini-3.1-flash-lite` ve 768 boyutlu `gemini-embedding-001`; `GEMINI_TEXT_MODEL` ve `GEMINI_EMBEDDING_MODEL` ile değiştirilebilir. Eski modelin vektörleri yeni modelinkilerle karıştırılmaz. Model değiştiğinde yeniden analiz gereklidir. Hatada önceki geçerli yetenek/embedding korunur; iş `failed` olarak görünür. İşçi süreci yeniden başlatılmalı; canlı proseslerin ortam snapshot'ında korunacağı varsayılmamalı.

## Eski dummy verilerin güvenli temizliği

**Ad/e-posta biçiminden dummy tahmini yaparak silmeyin.** Kullanıcı mevcut araştırmacı hesaplarının tamamını kendisinin oluşturduğu dummy hesaplar olarak doğruladı. Doğru Supabase projesinin salt okunur envanterinden tam mevcut ID kümesini çıkarın; aynı hesap teyidini tekrar istemeyin.

1. Bağlantı sağlanınca salt okunur envanter alın. `database_inventory --output /workspace/.academy/private-inventory.json` (üretim settings ile) yalnızca şema, sayım ve araştırmacı kimliklerini özel dosyaya yazar. Bağlantı yoksa `server/scripts/supabase_inventory.sql` Supabase SQL Editor'de salt okunur çalıştırılabilir. Çıktı kişisel veri içerebilir; herkese açık paylaşmayın.
2. JSON sonucu geldikten sonra `review_recovery_inventory --input /workspace/.academy/live-inventory.json --output /workspace/.academy/live-review.json` komutuyla çevrimdışı inceleyin. Komut canlı DB'ye bağlanmaz; eksik/fazla kolon veya tutarsız migration geçmişinde durur. Başarılı kolon incelemesi tip/constraint doğrulamasının yerine geçmez.
   Kullanıcının ilk canlı sonucu geldi: 28 kullanıcı, 105 araştırmacı, 57 proje. İki ek eski migration kaydı ve üç ek kolon nedeniyle inceleme engellendi. `server/scripts/supabase_schema_details.sql` ikinci salt okunur sorgudur; SQL Editor'de dosyanın tamamını çalıştırıp JSON sonucunu alın. `recovery/legacy_migrations/README.md` orijinal 0005 kaynağını ve geçmiş farkını açıklar. `column_comparison_diagnostic_only=true` raporu uygulanabilir migration planı değildir.
3. Supabase'in yedekleme/PITR durumunu doğrulayın ve tam veritabanı yedeği alın. Canlı migration öncesi `django_migrations` ile gerçek kolonları karşılaştırın; doğrulanmamış `--fake`, reset veya migration silme yok. 0001'deki yinelenmiş tanımlar temiz kurulum için düzeltildi; uygulanmış migration'lar tekrar çalışmaz. 0014 artık harici AI çağırmaz. 0022–0027 yeni iş kuyruğu/model bilgisi/bildirim bütünlüğünü getirir; staging kopyasında önce deneyin.
4. Kullanıcının tüm hesapların dummy olduğu onayı bu konuşmada mevcut. Bakım penceresinde önce `register_legacy_demo --all-accounts-confirmed` dry run, ardından `--apply` ile mevcut kayıt kümesini dondurun. Bu seçenek araştırmacıya bağlanmamış kullanıcıları, eski yönetici hesaplarını ve bunların admin günlüklerini de kapsar; veri silmez. Yalnızca seçili araştırmacılara işlem gerekiyorsa `--researcher-ids` yolu kullanılabilir; bu dar kapsamlı yol staff/superuser kayıtlarını korur. Kayıt planı oluşturulduktan sonra yeni açılan hesaplar otomatik olarak silme kapsamına girmez.
5. Sonra `demo_data --reset --apply --backup-dir /workspace/.academy/backups --credentials-file /workspace/.academy/replacement-accounts.json` yalnızca kayıtlı demo verisini temizleyip yeni hesapları oluşturur. **Üretim için bu komutlarda `settings_local` kullanılmaz; doğru bağlantı ve yedekler ön koşuldur.** Komut işlem öncesi JSON fixture'ını okuyarak ve checksum ile doğrular. Testte orijinal veriler yedekten gerçekten geri yüklendi; eski yönetici parolası, grup üyeliği, proje, fon bağlantısı ve admin günlüğü korundu. Dosyalar 600 izinlidir; parola hash'leri içerebilir. Bağımlılık veya kimlik çakışmasında işlem geri alınır. Ortak bölüm/yetenek gibi referanslar eski kayıtlar benimsenirken otomatik silinmez.
6. Yeni hesaplarla giriş, radar, öneri, davet → alıcı onayı → üyelik ve proje görünürlüğünü kontrol edin. Erişim bilgilerini yalnızca sahibine özel dosyadan verin. Üretimde işçi sürecini de çalıştırın.

Dış referans bulunduğunda komut güvenli biçimde durur; kontrolü kaldırarak zorlamayın. Bu kayıtların sınıflandırılması ayrı inceleme gerektirir. `flush` kullanılmaz. Yeniden çalıştırmadan önce korunmuş checkpoint ve yedekleri kontrol edin.

`check_recovery_schema` komutu DB'de salt okunur olarak ek bir kapı çalıştırır: core migration kayıtlarının bilinir ve tamamlanmış olması, yedeklenecek tabloların/M2M tablolarının kolonlarının ORM ile aynı olması ve PostgreSQL'de yedek dışında FK bulunmaması gerekir. Seed/reset ve legacy kayıt komutlarının `--apply` yolu da aynı kontrolü zorunlu çalıştırır. Şeması bilinmeyen kolonlar fixture yedeğine girmeyeceğinden bu durum düzeltmeden temizlik yapılamaz. Bu minimum kapı tip/default/constraint doğrulamasının, tam DB yedeğinin veya gerçek staging provası gereğinin yerine geçmez.

## Render başlangıcı ve dağıtım sırası

Blueprint `server/render.yaml` Python 3.12 ve `bash start.sh` kullanır. `start.sh` web sunucusu ile kalıcı analiz işçisini birlikte yönetir; süreçlerden biri durursa diğerini kapatır. `/health/` veritabanına salt okunur bağlantı kontrolü yapar. Eksik migration veya `check_recovery_schema` engeli varsa başlangıç durur; başlangıç veya build scripti kendiliğinden migration/silme çalıştırmaz. Önce yedek/staging kontrolü, sonra gözden geçirilmiş migration, ardından yeni sürüm deployment gerekir. Henüz canlıda bu adımlar uygulanmadı.

Üretim PostgreSQL bağlantısı `verify-full` ile sunucu kimliğini doğrular. Sağlayıcının özel CA dosyası gerekiyorsa güvenilir dosya yolunu `PGSSLROOTCERT` ile belirtin; sertifika doğrulamasını kapatmayın. Güvenli cookie ve HTTPS proxy ayarları üretimde etkin, yerel geliştirmede cookie güvenlik bayrakları açıkça yerel HTTP'ye uygundur.

## Yönetici paneli ve puan ölçeği

Yetenekler API ve admin panelinde 0–100 ölçeğini kullanır. Admin inline değişiklikleri, bağımsız yetenek satırı düzenlemeleri ve yetenek adını değiştirme/silme işlemleri radar JSON'unu da günceller. Eski vektörler gerektiğinde temizlenir veya kalıcı kuyrukta yenilenir; HTTP isteği içinde Gemini çağrılmaz. Ham embedding/analiz metadata alanları admin'de salt okunurdur. Farklı bölümde olmak tek başına öneri için yeterli değildir; gerçek yetenek veya semantik uyum sinyali aranır.

## Doğrulamalar

```sh
/workspace/.academy/venv/bin/python server/manage.py test core --settings=research_backend.settings_test --noinput
/workspace/.academy/venv/bin/python server/manage.py makemigrations --check --dry-run --settings=research_backend.settings_test
npm --prefix client test
npm --prefix client run lint
npm --prefix client run build
git diff --check
```

Backend testleri gerçek migration zincirini, eski veriden yükseltmeyi, yetki reddini, AI hatasında veri korumayı ve demo temizliğinin dış referansta durmasını kapsar. Frontend testleri token yenileme, sayfalama ve radar verisi doğrulamasını kapsar. Headless Chromium kontrolü `/workspace/.academy/e2e.cjs` ile ayrı e2e SQLite kopyasında yapıldı; gerçek veritabanına yönlendirmeyin. Bu yerel geçici script snapshot dışında yeniden oluşturulabilir; komut satırı testleri depoda kalıcıdır.

Bulut ortamındaki izole PostgreSQL 16.2 üzerinde aynı suite 66 testle geçti. `PYTHONPATH=/workspace/.academy /workspace/.academy/clean-python52/bin/python server/manage.py test core --settings=settings_pg_rehearsal --noinput` yalnızca yerel Unix soketini kabul eden özel ayarı kullanır. Testler yeni bir test DB'si oluşturur; canlı Supabase kopyası değildir. PostgreSQL'e özel kontroller: yedek planı dışındaki `ON DELETE CASCADE` FK'de temizliğin engellenmesi, şema kapısının salt okunur transaction kullanması ve ikinci SQL sorgusunun gerçek tip/default/null metadatasını salt okunur üretmesi. Varsayılan SQLite suite aynı 63 testi çalıştırır, bu 3 kontrolü atlar.
