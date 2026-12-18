# Mevcut Render servisini yeni veriye bağlama

Kullanıcı yeni şemanın Supabase SQL Editor kurulum sonucunu getirdi: users=4, staff=1, researchers=4, projects=1, completed_ai_jobs=5, recovery_installed=true. Ardından Render panelinde servisin göründüğünü doğruladı. Kod kurtarma dalında; main ve çalışan Render sürümü henüz değiştirilmedi.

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

**Eski dummy temizliği tamamlanmadı.** Yeni sürüm ve hesaplar canlıda doğrulanıp tam public/DB yedeği güvenceye alındıktan sonra ayrı temizlik planı uygulanır. Yeni backend dağıtılırken eski public tabloları silinmez.
