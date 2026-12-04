# Betikler

Aşama numaraları kök `REPO_REHBERI.md`'deki aşama haritasıyla aynı. `kur.py` zinciri: `kamu_okul_hastane` → `cati_listesi` → `cati_kesit` → `model_verisi` → `cati_geometri` → `uretim_hesabi` → `npv_hesabi` → `monte_carlo` → `veri_dogrulama` → `kamu_klasoru`.

Betikler başlangıçta Bilal'in bilgisayarındaki yolları (`Desktop/Projeler/CatiGunes/...`) ve repoda olmayan `proje/cache/` klasörünü varsayabilir. Çalıştırmadan önce yolları kontrol edin. Colab tam akış defteri 7–10. aşamalar için `CATIGUNES_VERI` ortam değişkeniyle repodaki `model_verisi/`'ni kullanır.

## Kullanılan hesap zinciri

| Aşama | Betik | Ne yapar |
|---|---|---|
| 1 Ham veri | `uygulama_veri_indir.py` | Sınırlar, OSM ve Microsoft ayak izleri, Esri karoları, PVGIS, tarife (`proje/veri/ham/`) |
| 1 | `iaosb_firmalar.py` | OSB firma rehberi (ad, NACE, adres) |
| 1 | `kamu_binalari.py`, `kamu_okul_hastane.py` | Çiğli kamu binaları; kapsam yalnız devlet okulu, hastane, üniversite |
| 1 | `globfp_kirp.py` | 3D-GloBFP yükseklik karosu (gölge analizi kapsamdan çıktı, kullanılmıyor) |
| 2 Çatı listesi | `cati_listesi.py` | Analize girecek çatı listesi |
| 2 | `osm_capraz_kontrol.py`, `referans_kume.py` | OSM ↔ Microsoft ayak izi karşılaştırması |
| 2 | `ayak_izi_duzeltme.py` (+ `_sablon.html`) | Kaymış ayak izlerinin elle düzeltilmesi (yalnız bir kez çalıştırın, idempotent değil) |
| 2 | `gorsel_onay.py` (+ `_sablon.html`) | Görsel kontrol kararlarının insan onayı |
| 2 | `veri_dogrulama.py` | SAM girdilerinin kural tabanlı denetimi |
| 3 Uydu kesiti | `cati_kesit.py`, `goruntu_kalite.py` | Her çatı için konumlu görüntü kesiti, karo kalitesi |
| 4 SAM | `sam_birlesik_paketi.py` | Colab paketi ve `sam_birlesik_colab.ipynb` defteri |
| 4 | `sam_ayar.py` | SAM maske seçim kuralı (eğitim yok, istem + aday seçimi) |
| 4 | `sam_sonuc_birlestir.py` | Colab koşularını tek tabloda birleştirir |
| 5 Doğruluk | `test_referans_paketi.py`, `toplanti_cizim_paketi.py` | LabelMe çizim paketleri (`proje/cizim_paketi/`) |
| 5 | `cizim_iou.py`, `alan_guven_araligi.py` | İnsan çizimi ↔ SAM IoU, toplam alan güven aralığı |
| 6 Son geometri | `model_verisi.py`, `cati_geometri.py` | Ana veri seti; çatı sınırı önceliği insan çizimi > SAM > ayak izi |
| 6 | `kamu_klasoru.py` | Kamu binalarını `kamu_binalari/` klasörüne ayırır |
| 7 Üretim | `uretim_hesabi.py` | Net alan, kWp, yıllık üretim (PVGIS) |
| 7 | `dogrulama_ges.py` | PVGIS verimini İBB'nin 26 GES tesisiyle karşılaştırır |
| 9 Ekonomi | `npv_hesabi.py` | Çatı başına NPV, IRR, geri ödeme, LCOE |
| 10 Belirsizlik | `monte_carlo.py` | Monte Carlo, tornado, sıra kararlılığı (varsayılan 848 uygun çatı; `--hepsi` = 1.021) |
| 11 Firma | `firma_cati_eslesme.py`, `firma_cati_onay.py` (+ `_sablon.html`) | Firma ↔ çatı eşleştirmesi ve elle onay |
| Kurulum | `kur.py` | Yukarıdaki zinciri ham veriden tek komutla kurar |

Uygunluk modeli (aşama 8) `proje/uygunluk_modeli/`, veritabanı ve API (aşama 12) `uygulama/` altında.

## Yardımcılar

| Betik | Ne yapar |
|---|---|
| `site_gorselleri.py` | Tanıtım sayfasındaki yöntem figürleri (TR + EN) |
| `ara_rapor_pdf.py` | Ara rapor dönemindeki segmentasyon değerlendirme PDF'i |
| `excel_disa_aktar.py`, `ham_ozellik_excel.py`, `disa_aktar_csv.py`, `ekip_paketi.py` | İnceleme ve ekip için Excel/CSV dışa aktarımları |
| `mcp_cati_gunes.js` | Claude Desktop için salt okunur proje köprüsü (MCP) |

## Erken faz (bugünkü sonuçlarda kullanılmıyor)

Eylül 2026'daki pilot seçimi ve Çiğli geneli segmentasyon denemeleri. Defter ve çıktıları `arsiv/erken_faz/` altında.

`acikveri_indir.py`, `ayrim_gucu.py`, `ihtiyac_analizi.py`, `mahalle_sinirlari.py`, `tuik_ses.py`, `bolge_sinirlari.py` (pilot bölge seçimi) · `bolge_modelleri.py`, `faz2_uretim_oncelik.py`, `colab_girdi.py`, `defter_olustur.py`, `defter_segmentasyon.py`, `defter_cigli_segmentasyon.py`, `defter_kamu.py`, `harita_olustur.py`, `kamu_cati_eslestir.py`, `dogrulama_ornek.py`, `dogrulama_metrik.py` (Çiğli segmentasyonu) · `colab_*_hucresi.py`, `colab_sam_aday_tek_hucre.py`, `ayak_izi_tespit.py` (SAM ile eksik ayak izi denemesi, benimsenmedi) · `gsolar_kapsam.py` (Google Solar API denemesi) · `eski_sam/` (eski ayrı SAM paketleri, çalışmaz).
