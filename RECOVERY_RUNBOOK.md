# ResearchOS kurtarma ve devam rehberi

## Durum ve güvenli sınırlar

Kod ve testler bu checkout'ta hazırlanıyor. Canlıya deployment veya Supabase üzerinde migration/silme yapılmadı. Canlı bağlantı ayarı mevcut, fakat bu ortamda doğrudan PostgreSQL DNS çözümlemesi başarısız; parola henüz doğrulanmış değil. Doğrudan TCP erişimi olan bir bağlantı yolu sağlanmadan veritabanı işlemleri ilerletilmemeli. HTTPS üzerinden çalışan Gemini anahtarı bu sorundan bağımsızdır.

`RECOVERY_CHECKPOINT.md` kesintiden sonra devam noktasıdır. `/workspace/RESEARCHOS-INCELEME.md` eski bulguları içerir; güncel düzeltme durumu checkpoint ve test sonuçlarıdır.

## Yerel geliştirme

Node 24 ve Python 3.12 kullanıldı. Depo kökünden:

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

İlk komut yalnızca envanter gösterir. İkinci komut 3 hesap ve 1 proje oluşturur; parolalar rastgele üretilir ve 600 izinli dosyada tutulur. Dosyayı Git'e eklemeyin. Kullanıcı adı e-posta adresidir. Demo kullanıcıları yetkili Django yöneticisi değildir.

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
2. Supabase'in yedekleme/PITR durumunu doğrulayın ve tam veritabanı yedeği alın. Canlı migration öncesi `django_migrations` ile gerçek kolonları karşılaştırın; doğrulanmamış `--fake`, reset veya migration silme yok. 0001'deki yinelenmiş tanımlar temiz kurulum için düzeltildi; uygulanmış migration'lar tekrar çalışmaz. 0014 artık harici AI çağırmaz. 0022–0026 yeni iş kuyruğu/model bilgisi/bildirim bütünlüğünü getirir; staging kopyasında önce deneyin.
3. Tam ID listesi onaylandıktan ve şema güncellendikten sonra `register_legacy_demo --researcher-ids 10,11` önce dry run, ardından aynı komut `--apply` ile yalnızca bu kökleri kaydeder. Bu adım veri silmez. `10,11` örnektir; gerçek hedef değildir. Staff/superuser ve demo dışı kayıt bağlantıları engellenir.
4. Sonra `demo_data --reset --apply --backup-dir /workspace/.academy/backups --credentials-file /workspace/.academy/replacement-accounts.json` yalnızca kayıtlı demo verisini temizleyip yeni hesapları oluşturur. **Üretim için bu komutlarda `settings_local` kullanılmaz; doğru bağlantı ve yedekler ön koşuldur.** Komut işlem öncesi geri yüklenebilir JSON fixture'ını okuyarak ve checksum ile doğrular. Dosyalar 600 izinlidir; parola hash'leri içerebilir. Bağımlılık veya kimlik çakışmasında işlem geri alınır. Ortak bölüm/yetenek gibi referanslar eski kayıtlar benimsenirken otomatik silinmez.
5. Yeni hesaplarla giriş, radar, öneri, davet → alıcı onayı → üyelik ve proje görünürlüğünü kontrol edin. Erişim bilgilerini yalnızca sahibine özel dosyadan verin. Üretimde işçi sürecini de çalıştırın.

Dış referans bulunduğunda komut güvenli biçimde durur; kontrolü kaldırarak zorlamayın. Bu kayıtların sınıflandırılması ayrı inceleme gerektirir. `flush` kullanılmaz. Yeniden çalıştırmadan önce korunmuş checkpoint ve yedekleri kontrol edin.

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
