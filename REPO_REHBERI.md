# Repo rehberi: kod, veri ve yeniden üretme

Projenin tanıtımı ve canlı site bağlantısı [README](README.md)'de. Bu dosya kodun ve verinin nerede olduğunu, sonuçların nasıl yeniden üretileceğini anlatır.

## Aşama haritası

Her aşamanın kodu, çıktısı ve nerede çalıştırıldığı. Betikler `proje/scripts/` altında; ayrıntılı liste `proje/scripts/README.md`.

| # | Aşama | Kod | Çıktı |
|---|---|---|---|
| 1 | Ham veri: sınırlar, OSM ve Microsoft ayak izleri, Esri uydu karoları, PVGIS, EPDK tarifesi, OSB firma rehberi | `uygulama_veri_indir.py`, `iaosb_firmalar.py`, `kamu_okul_hastane.py` | `proje/veri/ham/` |
| 2 | Çatı listesi ve ayak izi denetimi (elle düzeltme, görsel onay) | `cati_listesi.py`, `osm_capraz_kontrol.py`, `ayak_izi_duzeltme.py`, `gorsel_onay.py`, `veri_dogrulama.py` | `proje/veri/elle/`, `model_verisi/catilar.gpkg` |
| 3 | Her çatı için konumlu uydu kesiti | `cati_kesit.py`, `goruntu_kalite.py` | `model_verisi/cati_kesitleri/` |
| 4 | SAM ile çatı sınırı (GPU, Colab) | `sam_birlesik_paketi.py` → Colab `proje/notebooks/colab/sam_birlesik_colab.ipynb` → `sam_sonuc_birlestir.py`, seçim kuralı `sam_ayar.py` | `proje/veri/ham/sam/` |
| 5 | İnsan çizimi ile doğruluk (LabelMe, IoU) | `proje/cizim_paketi/`, `cizim_iou.py`, `alan_guven_araligi.py` | `model_verisi/insan_referans/` (medyan IoU 0,878) |
| 6 | Son çatı geometrisi (insan çizimi > SAM > ayak izi) | `cati_geometri.py`, `model_verisi.py` | `model_verisi/master_veriseti.csv` |
| 7 | Net alan ve yıllık üretim (PVGIS) | `uretim_hesabi.py` | `model_verisi/uretim/` |
| 8 | Uygunluk modeli (Extra Trees, SHAP nedenleri) | `proje/uygunluk_modeli/` | `model_verisi/uygunluk/` |
| 9 | Ekonomi: NPV, IRR, geri ödeme | `npv_hesabi.py` | `model_verisi/ekonomi/cati_npv.csv` |
| 10 | Belirsizlik: Monte Carlo, tornado, sıra kararlılığı | `monte_carlo.py` | `model_verisi/ekonomi/mc_*` |
| 11 | Firma ↔ çatı eşleştirmesi | `firma_cati_eslesme.py`, `firma_cati_onay.py` | `model_verisi/firmalar/` |
| 12 | Veritabanı, REST API, LLM çatı yorumları, asistan | `uygulama/veritabani/`, `uygulama/web/api/main.py` | PostgreSQL + PostGIS |
| 13 | Web sitesi ve yayın | `uygulama/web/static/`, `uygulama/yayin/` | canlı site + Render |

Yöntemin ayrıntısı (üretim, NPV, Monte Carlo formülleri ve varsayımları): `YONTEM.md`.

## Yeniden üretme

- **Colab, tek defter:** `proje/notebooks/colab/CatiGunes_tam_akis.ipynb` repoyu çeker; 7–10. aşamaları 1.085 çatının tamamında baştan hesaplar ve her çıktıyı repodakiyle karşılaştırır. SAM aşaması GPU ve saatler gerektirdiği için yeniden koşulmaz: sonucu yüklenir, koşunun kendisi çıktılarıyla `sam_birlesik_colab.ipynb` içindedir.
- **Elle yapılan adımlar** (ayak izi düzeltmeleri, LabelMe çizimleri, uygunluk eğitim etiketleri) yeniden çalıştırılmaz; girdi olarak `proje/veri/elle/`, `proje/cizim_paketi/` ve `proje/uygunluk_modeli/` altındadır.
- **Yerel tam zincir:** `python proje/scripts/kur.py` 1 (kamu seçimi), 2, 3, 6, 7, 9 ve 10. aşamaları ham veriden kurar. Betiklerin bir kısmı Bilal'in bilgisayarındaki yolları varsayar; önce yolları düzeltin.
- **Web uygulaması:** `uygulama/README.md`.

## Klasörler

| Klasör | İçerik |
|---|---|
| `model_verisi/` | Son veri seti ve tüm çıktılar (geometri, üretim, uygunluk, NPV, Monte Carlo). Elle değiştirilmez, betiklerle üretilir |
| `kamu_binalari/` | Çiğli kamu binalarının ayrı paketi |
| `proje/scripts/` | Hesap zincirinin betikleri |
| `proje/uygunluk_modeli/` | Uygunluk modeli kodu, etiketler, sonuçlar |
| `proje/notebooks/colab/` | Colab defterleri (çıktılarıyla) |
| `proje/veri/` | Ham veri (`ham/`) ve insan kararları (`elle/`) |
| `proje/cizim_paketi/` | LabelMe çizim paketleri ve insan çizimleri |
| `proje/rapor/` | Ara rapor şekil ve PDF üreticileri |
| `uygulama/` | Veritabanı, API, site ve yayın betikleri |
| `raporlar/` | Ara rapor (TR, EN), TÜBİTAK 2209-A önerisi, final rakam tablosu |
| `kaynaklar/` | Literatür |
| `arsiv/` | Kullanılmayan eski işler: Eylül dönemi Çiğli segmentasyon denemeleri, ilk SAM deneyleri, eski planlama belgeleri, TÜBİTAK belgeleri. Bugünkü sonuçların hiçbiri buradan okunmaz |

Ekip notları: `DURUM.md` (kim ne yaptı, sırada ne var), `KARARLAR.md` (kapanmış kararlar), `CALISMA_NOTLARI.md` (denenip bırakılanlar, tuzaklar), `API.md` (veri sözleşmesi), `CLAUDE.md` (Claude çalışma kuralları).

## Repoda olmayanlar

- **SAM ağırlığı** (`sam_vit_b_01ec64.pth`, 358 MB, GitHub sınırını aşıyor): [resmî adres](https://dl.fbaipublicfiles.com/segment_anything/sam_vit_b_01ec64.pth).
- **`proje/cache/`** ve **`proje/veri/arsiv_kapsam_disi/`**: yeniden indirilebilen ara dosyalar ve kapsam dışı arşiv.
- API anahtarları ve şifreler.

## Ekip üyesi için kurulum
1. `git clone https://github.com/Tarikd-a11b/CatiGunes_Ortak.git` (repo yaklaşık 950 MB), sonra klasörde `claude`.
2. Claude `CLAUDE.md`'yi kendisi okur. Kod başka klasördeyse `claude --add-dir ../CatiGunes_Ortak` ile başlatıp `DURUM.md`'yi okumasını söyleyin.
3. İş bitince: "Yaptığımızı DURUM.md'ye yaz ve pushla."
4. Colab'da defter açmak: **Dosya > Not defteri aç > GitHub** → `Tarikd-a11b/CatiGunes_Ortak`. Yeniden koşmak için **Dosya > Drive'a kopya kaydet**.
