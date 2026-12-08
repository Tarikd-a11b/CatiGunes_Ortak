# Yayın (canlı site + asistan sunucusu)

Bütün kaynak bu repoda. Canlı yayın iki ayrı GitHub reposundan yapılır; onlar yalnız **yayın kopyasıdır**, orada elle değişiklik yapılmaz.

| Canlı | Yayın reposu | Kaynak (burada) | Güncelleme |
|---|---|---|---|
| https://tarikd-a11b.github.io/solarmap-dss/ (GitHub Pages) | Tarikd-a11b/solarmap-dss | `uygulama/web/static/` + yerel veritabanı | Yerel API (8000) açıkken `python uygulama/yayin/pages_uret.py` → yayın klonunda commit + push |
| https://catigunes-api.onrender.com (Render, asistan) | Tarikd-a11b/catigunes-api | `uygulama/yayin/render/` + `uygulama/web/api/main.py` | `python uygulama/yayin/render_esitle.py --kuru` ile farka bak, sonra `--kuru`suz çalıştır → yayın klonunda commit + push |

Neden ayrı yayın repoları: Pages ve Render küçük, yalnız yayına gereken dosyaları içeren repoyla çalışıyor (bu repo ~730 MB). Render her push'ta repoyu baştan indirir.

- Yayın klonlarının varsayılan yeri bu reponun yanındaki `CatiGunes_pages` ve `CatiGunes_api` klasörleri; başka yerdeyse `--hedef` ver.
- `render/veri/catigunes.sql.gz`: Render veritabanına yüklenen döküm. Yenilemek: yerel veritabanından `pg_dump --no-owner --no-privileges --inserts`, `estrict` satırları ve `COMMENT ON EXTENSION` çıkarılıp gzip'lenir. `sunucu.py` açılışta dosya değiştiyse yeniden yükler.
- Render'da elle girilen tek değer `ANTHROPIC_API_KEY` (Blueprint: `render/render.yaml`). Anahtar hiçbir repoya girmez.
- Render'ın ücretsiz Postgres'i ~30 Aralık 2026'da sona erer.
