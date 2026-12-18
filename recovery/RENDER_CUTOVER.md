# Mevcut Render servisini yeni veriye bağlama

Kullanıcı yeni şemanın Supabase SQL Editor kurulum sonucunu getirdi: users=4, staff=1, researchers=4, projects=1, completed_ai_jobs=5, recovery_installed=true. Ardından Render panelinde servisin göründüğünü doğruladı. Kod kurtarma dalında; main ve çalışan Render sürümü henüz değiştirilmedi.

Kullanıcının ekran görüntüsündeki gerçek servis `REAL-ASSISTANS-FOR-ACADEMY`, adresi `https://real-assistans-for-academy.onrender.com`. Servis **Suspended by you** durumunda, branch main ve görünen commit d06a125. Önceki kodda yer alan `-cbun` adresi bu servisin adresi değildir. Yeni host backend ALLOWED_HOSTS ve frontend production varsayılanına eklendi. Vercel Environment içinde ayrıca VITE_API_URL tanımlıysa bu gerçek adrese güncellenmelidir.

Ekrandaki Settings sayfasının sağındaki **Build** bağlantısı ilgili alanlara atlar. Alanların yanındaki Edit ile aşağıdaki değerler kaydedilir. Environment ve başlangıç ayarları tamamlandıktan sonra üst mor banttaki **Resume service** ile askı durumu kaldırılır; ardından dağıtım durumu incelenir. Sol üstteki geri oklu Environment bağlantısının servis environment variable düzenleyicisi olduğu varsayılmamalıdır.

GitHub repository'si `YusufOck/REAL-ASSISTANS-FOR-ACADEMY` olan mevcut backend servisinde ayarlar:

| Render alanı | Değer |
|---|---|
| Branch | `recovery/secure-academic-workflows` |
| Root Directory | `server` |
| Build Command | `bash build.sh` |
| Start Command | `bash start.sh` |
| Health Check Path | `/health/` |
| Environment: DATABASE_SCHEMA | `researchos_recovery_v1` |
| Environment: PYTHON_VERSION | `3.12.14` |

Mevcut DATABASE_URL ve SECRET_KEY korunur. Gerçek Gemini anahtarı Render Environment içinde GEMINI_API_KEY olarak bulunmalı; Cloud secret kaydı otomatik olarak Render'a aktarılmaz. Anahtar/parola sohbet veya build log'una yazılmaz.

Environment ayarları için panelde seçenek varsa **Save only** kullanın; tüm alanlar tamamlanınca **Manual Deploy → Deploy latest commit** başlatın. Servis Blueprint üzerinden yönetiliyorsa `server/render.yaml` aynı namespace'i içerir; dosya değişikliği normal Git servisine kendiliğinden environment eklemez.

Build yalnızca bağımlılık/statik dosya hazırlar. Start migration ve şema kontrollerini salt okunur çalıştırır, sonra web+worker açar. SQL kurulumu tamamlandığı için build/start'a `migrate`, `demo_data`, `flush` veya reset eklenmez. Public veriler değiştirilmez.

Dağıtım **Live** olduktan sonra `/health/` HTTP200 `{"status":"ok"}` olmalı. Yeni yönetici ve demo hesaplarıyla API/admin giriş ve proje görünürlüğü kontrol edilir. Hesap dosyası `/workspace/.academy/live-recovery-accounts.json`, 600 ve Git dışında. Vercel eski frontend kodundaysa istemci düzeltmeleri ayrıca kurtarma dalından dağıtılır; mevcut API hostu aynı kaldığında VITE_API_URL değişmez.

Deploy failed olursa ilk traceback/hata satırını alın; parolalı bağlantı veya key içeren satırları paylaşmayın. Özellikle pooler'ın search_path başlangıç seçeneği ve TLS doğrulaması gerçek bağlantıda burada sınanır. Şema hatasında public fallback/fake migration eklemeyin.

İlk gerçek deploy'da Python3.12.14 ve build başarılı; start sırasında Supabase SSL certificate verify hatası görüldü. Build artık `scripts/prepare_database_ca.py` ile Supabase panelinin resmî CA'sını HTTPS üzerinden indirip Mozilla trust bundle'ına ekler. `sslmode=verify-full` ve hostname doğrulaması açık kalır. Yeni environment değişkeni gerekmez; bu düzeltme için **Deploy latest commit** yeterlidir. PGSSLROOTCERT özel dosya override'ı varsa korunur. Resmî kaynak: [Supabase SSL enforcement](https://supabase.com/docs/guides/platform/ssl-enforcement), [dashboard sertifika URL yapılandırması](https://github.com/supabase/supabase/blob/master/apps/studio/hooks/custom-content/custom-content.json).

**Eski dummy temizliği tamamlanmadı.** Yeni sürüm ve hesaplar canlıda doğrulanıp tam public/DB yedeği güvenceye alındıktan sonra ayrı temizlik planı uygulanır. Yeni backend dağıtılırken eski public tabloları silinmez.
