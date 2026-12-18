# ResearchOS kurtarma kontrol noktası

## Kullanıcının hedefi
İncelemedeki sorunları düzelt, eski dummy verileri güvenli temizle ve giriş yapılabilen yeni demo veriler ekle. Kullanıcı kesintiden sonra bu dosyadan devam edilmesini istedi. Önce bu dosyayı ve RECOVERY_RUNBOOK.md'yi oku; çalışmayı sıfırdan başlatma.

## Son doğrulanmış sonuç
- 58 backend testi geçti; gerçek migration zinciri ve eski şemadan yükseltme testi dahil.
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
- [ ] Supabase bağlantı/parola doğrulaması ve salt okunur gerçek envanter.
- [x] Kullanıcı mevcut araştırmacı hesaplarının tamamının kendisinin oluşturduğu dummy hesaplar olduğunu doğruladı.
- [ ] Envanterden mevcut tam hedef ID kümesini alma (ağ erişimi bekliyor).
- [ ] Üretim yedeği ve staging şema/migration yükseltme doğrulaması.
- [ ] Canlı dummy temizliği/yeni hesap oluşturma ve canlı deployment.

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
2. Yeni kullanıcı cevabını uygula; DATABASE_URL presence/status ve salt okunur bağlantıyı tekrar kontrol et. Secret değerlerini hiçbir çıktıya yazma.
3. Ağ erişimi sağlanınca `database_inventory` ile özel envanter al; gerçek şema ve migration geçmişini karşılaştır. Üretim migration'larını staging kopyasında ve yedekle doğrula.
4. Kullanıcının tüm hesapların dummy olduğu onayına dayanarak `register_legacy_demo --all-accounts-confirmed` dry run ile tam hedef kümesini incele. Dar ID modunun korumalarını kaldırma; tam kapsamda yönetici erişiminin yenilenmesi ve dış referans denetimleri korunur.
5. Kayıt listesi/yedekler doğrulanınca `demo_data --reset` çalıştır; yeni hesapların giriş ve uçtan uca ekip akışını doğrula. Canlıya deployment ancak veri/şema hazırlığı tamamlandıktan sonra yapılmalı.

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
- Son kullanıcı yalnızca “devam et” dedi; canlı JSON sonucu veya alternatif erişim sağlamadı. Kullanıcıdan SQL Editor'de salt okunur sorguyu çalıştırıp JSON'u paylaşması istendi; sonuç bekleniyor. Canlıya yazma/silme/deployment yapılmadı.
