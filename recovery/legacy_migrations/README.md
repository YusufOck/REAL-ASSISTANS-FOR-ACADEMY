# Canlı geçmişte bulunan eski migration kaydı

Kullanıcının Supabase SQL Editor'den getirdiği envanterde, mevcut doğrusal zincirde olmayan iki kayıt var:

- `0005_projectresearcher_contribution_pct_and_more`
- `0011_project_budget_researcher_idx_researcher_name_and_more`

İlk dosyanın orijinali `origin/backendpartYusuf` dalının `062e1c97c49afe5e7a2e48a5fd25dfaa73080026` commit'inde, `core/migrations/0005_projectresearcher_contribution_pct_and_more.py` yolunda bulundu. Yanındaki `.py.txt` dosyası bu kaynağın değiştirilmemiş kopyasıdır. Dört işlemi mevcut `0005_remove_publication_main_author_and_more` içindeki işlemlerle örtüşür. İkisini sırayla yeniden çalıştırmak güvenli değildir; kayıtların ikisinin de bulunması geçmişte hangi SQL'in gerçekten çalıştığını kanıtlamaz.

İkinci dosya erişilen tüm uzak dallar ve bunların Git geçmişinde bulunamadı. Canlıda ayrıca `project.budget`, `project.updated_at` ve `researcher.updated_at` kolonları var; tipleri, null/default kuralları ve ilgili indeksler henüz bilinmiyor. Migration adı bu kuralları çıkarmaya yeterli değildir.

Arşiv Django migration klasöründe değildir ve otomatik uygulanmaz. Orijinal kaynak bulunması canlı geçmişi onarmaz veya yükseltme izni oluşturmaz. Geçmişten kayıt silmeyin, iki dosyayı körlemesine migration klasörüne eklemeyin ve `--fake` ile geçmeyin.

Sonraki kaynak `server/scripts/supabase_schema_details.sql` çıktısıdır. Bu sorgu yalnızca etkilenen kolonların tip/default/null bilgisini ve üç ilgili tablonun indeks/constraint metadatasını getirir. Ardından tam PostgreSQL yedeği ve gerçek şema kopyasında prova gerekir. Mevcut yerel PostgreSQL testleri canlı veritabanının kopyası değildir.
