# ÇatıGüneş: çatı GES uygunluk ve önceliklendirme karar destek sistemi

İzmir Atatürk OSB ve Çiğli'deki kamu binalarının (okul, hastane, üniversite) çatılarında güneş paneli potansiyelini bina bina hesaplayan ve yatırım önceliği sıralayan sistem. MIS412 bitirme projesi, İzmir Bakırçay Üniversitesi Yönetim Bilişim Sistemleri.

*Rooftop solar suitability and prioritisation decision support system for İzmir Atatürk OIZ and public buildings in Çiğli: open data and satellite imagery → roof extraction with SAM → PVGIS yield → suitability model → NPV and Monte Carlo → web map with an LLM assistant.*

<p align="center">
  <a href="https://tarikd-a11b.github.io/catigunes/"><b>🌐 Siteyi aç: tarikd-a11b.github.io/catigunes</b></a>
  &nbsp;·&nbsp;
  <a href="https://tarikd-a11b.github.io/catigunes/sistem/"><b>🗺️ Haritaya git</b></a>
</p>

<p align="center">
  <a href="https://tarikd-a11b.github.io/catigunes/sistem/"><img src="uygulama/web/static/gorseller/harita_genel.jpg" alt="Atatürk OSB ve Çiğli kamu binalarının çatıları, NPV'ye göre renklendirilmiş harita" width="860"></a>
</p>

| Uydu görüntüsünden çatı sınırı (SAM) | Sanayi–kamu karşılaştırması ve öncelikli çatılar |
|---|---|
| <img src="uygulama/web/static/gorseller/yontem_2_sam.jpg" alt="SAM ile çıkarılan çatı sınırı" height="300"> | <img src="uygulama/web/static/gorseller/analiz.jpg" alt="Analiz ekranı" height="300"> |

- **Canlı site:** https://tarikd-a11b.github.io/catigunes/ (tanıtım + `/sistem/` harita ve analiz, EN | TR, sitede soru sorulabilen asistan)
- **Asistan sunucusu:** Render (`catigunes-api`); bu repodan `uygulama/yayin/` ile üretilir
- **Ara rapor:** `raporlar/Bitirme_Interim_Report_EN.pdf`

## Sonuç (taban senaryo)

1.085 çatı çıkarıldı. Bunların 848'i uygunluk modeline göre panele uygun. Bu çatılarda 174,5 MWp kurulu güç ve yılda 258,3 GWh üretim mümkün; yatırım 4,31 milyar TL, NPV 4,10 milyar TL. Monte Carlo'da NPV medyanı 2,42 milyar TL (P10–P90: 0,69–4,41), senaryoların %96,6'sında yatırım kârlı.
Kaynak: `model_verisi/ekonomi/cati_npv.csv`, `model_verisi/ekonomi/mc_ozet.csv`; ara rapordan farklar `raporlar/final_rakam_tablosu.md`.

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

## Ekip

| Üye | Sorumluluk |
|---|---|
| Bilal Tarık Demir | Veri hattı, üretim ve NPV hesapları, yayın |
| Yiğit Eren Yıldırım | Uygunluk modeli, belirsizlik analizi, rapor koordinasyonu |
| Dorukhan Turhan | REST API, veritabanı, LLM açıklama katmanı |
| Yavuz Acer | Web harita arayüzü ve kullanıcı deneyimi |

### Ekip üyesi için kurulum
1. `git clone https://github.com/Tarikd-a11b/CatiGunes_Ortak.git` (repo yaklaşık 950 MB), sonra klasörde `claude`.
2. Claude `CLAUDE.md`'yi kendisi okur. Kod başka klasördeyse `claude --add-dir ../CatiGunes_Ortak` ile başlatıp `DURUM.md`'yi okumasını söyleyin.
3. İş bitince: "Yaptığımızı DURUM.md'ye yaz ve pushla."
4. Colab'da defter açmak: **Dosya > Not defteri aç > GitHub** → `Tarikd-a11b/CatiGunes_Ortak`. Yeniden koşmak için **Dosya > Drive'a kopya kaydet**.
