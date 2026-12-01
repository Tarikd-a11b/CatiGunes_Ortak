# Proje durumu

Her üye kendi bölümünün en üstüne tarihli madde ekler. Başkasının bölümüne yazılmaz.

## Genel durum (8 Kasım 2026)
- **Veri aşaması bitti (30 Ekim):** 1.085 çatı, toplam çatı alanı 2.244.145 m², kullanılabilir alan 1.963.378 m².
- **Üretim ve ekonomi bitti (8 Kasım):** 1.021 çatıda 177,7 MWp, 263 GWh/yıl, yatırım 4,40 milyar TL, NPV 4,17 milyar TL.
- **Belirsizlik:** 10.000 senaryoda NPV ortanca değeri 2,47 milyar TL, senaryoların %80'i 0,71–4,47 milyar TL arasında.
- **Ara rapor:** Teslim edildi, hoca onayladı (14 Kasım). İngilizcesi `raporlar/Bitirme_Interim_Report_EN.docx/.pdf`, ödev sistemine bir kişinin yüklemesi yeterli.

## Takvim
| Tarih | İş |
|---|---|
| 11 Kasım 17:30 | TÜBİTAK 2209-A son başvuru ve danışman onayı |
| 13 Kasım | Ara rapor teslimi |
| 16–23 Kasım | TÜBİTAK 2209-A kuruluş e-imzası |
| 11 Aralık | REST API, web harita, LLM açıklama katmanı |
| 21 Aralık | Proje raporu ve final teslimi |

## Açık işler
- [x] REST API (Dorukhan, `uygulama/`)
- [ ] Web harita (Yavuz)
- [ ] LLM açıklama katmanı (Yiğit, Dorukhan ile): Dorukhan'ın yorum altyapısı hazır (10 deneme çatısı). Kalan: uygunluk (ET) ve SHAP nedenleri, iki dil (EN varsayılan), sayı kontrolü ve şablon yedeği eklenip tüm çatılar için üretilecek. LLM servisi henüz seçilmedi.
- [ ] Kurulum maliyeti için gerçek firma teklifleri; bakım gideri ve iskonto oranı için kaynak (Bilal)
- [ ] Proje raporu metni (Yiğit koordinasyonunda, herkes). 4.5 firma eşleştirmesi KARARLAR.md'deki 10 Kasım maddesine göre yazılacak
  - Sınırlılıklara eklenecek: ekonomi ve sıralama Extra Trees uygunluk kararına bağlı, modelin hatası sonuca taşınır (önerilen cümle ve sayılar `YONTEM.md`, "Monte Carlo, final hali").
- [ ] Colab defterlerini tek akışta birleştirmek (final için)

## Bilal
- 2026-12-01: Yayın kaynağı bu repoya toplandı: `uygulama/yayin/` (nasıl güncellenir `uygulama/yayin/README.md`'de). Canlı site (https://tarikd-a11b.github.io/catigunes/, repo `catigunes`) ve asistan sunucusu (Render, repo `catigunes-api`) artık yalnız yayın kopyası; oralarda elle değişiklik yapılmaz, değişiklik burada yapılıp `pages_uret.py` / `render_esitle.py` ile aktarılır (iki yayın reposuna şimdilik yalnız Bilal push edebiliyor). Sitede "05 · NPV" ayrıntı bölümü ve `npv.js` kaldırıldı (kullanıcıya fazla ayrıntı); veri kaynakları, ekip ve "sonuçlar gösterge niteliğindedir" notu Yöntem bölümüne taşındı. Mobil düzeltmeler eklendi (telefonda bölüm menüsü, haritada dokunma koruması, tek tonlu NPV renk skalası). Asistan modeli `claude-haiku-5-5` (Render'da da). Yerel asistan "password authentication failed for user sorgu_okur" verirse: `uygulama/veritabani/sorgu_sifre_esitle.py` (şifreleri web ayar dosyasından kendisi okur, ekrana yazmaz). Not: repo şu an herkese açık.
- 2026-11-30: Site yenilendi (`uygulama/web/static/`). `/` artık proje tanıtım sayfası, harita ve analiz `/sistem/` altında; yeni "05 · NPV" bölümü hesabı tek çatı üzerinden gösteriyor (kaydırıcılar, tornado, varsayım tablosu). Dorukhan'ın uygunluk gösterimi (ca81568) ve iki dil düzeni (c24b108) birleştirildi: EN varsayılan + TR, `i18n.js` ortak; data-i18n işareti olmayan sabit metinler her sayfanın `ceviri.js` dosyasında (Türkçe metin → İngilizce). Tanıtımdaki sistem ekran görüntüleri 848 çatıyla yeniden alındı, `_en` sürümleri İngilizce sayfada. API değişmedi. Bilinen: LLM çatı yorumları yalnız Türkçe; yeni tarama (`2026-11-30_mc848`) için 848 yorum henüz üretilmedi (Dorukhan).
- 2026-11-30: Monte Carlo yalnız uygun 848 çatıyla yeniden koşuldu (`uygun_et` = 1; `monte_carlo.py --hepsi` eski 1.021 çatılık hali). `model_verisi/ekonomi/mc_*.csv` güncel: taban NPV 4,10, medyan 2,42, P10–P90 0,69–4,41 milyar TL, P(NPV>0) %96,6. Ayrıntı ve raporda yazılacak sınırlılık `YONTEM.md`'de. Dorukhan: `mc_cati.csv` hazır, yeni tarama olarak yüklenebilir. `yukle.py`'deki Monte Carlo kontrolü uygun çatıları arayacak şekilde düzeltildi (yoksa 848 satırlık dosyada duruyordu); yerelde `2026-11-30_mc848` taramasıyla denendi: 848 uygun, NPV 4.097 milyon TL, `ilk100_orani` toplamı 100.
- 2026-11-14: Hoca ara raporu onayladı; "tez yazımı" geçen yerlerin "proje raporu yazımı" olmasını ve İngilizcesinin ödeve yüklenmesini istedi. `raporlar/Bitirme_Ara_Rapor_Teslim.docx` düzeltildi (§6, §7, Şekil 3 Gantt), İngilizcesi `raporlar/Bitirme_Interim_Report_EN.docx` ve `.pdf` eklendi (28 sf, şekiller İngilizce). Repodaki kopyalarda öğrenci numarası yok; ödeve yüklenecek numaralı hali Bilal'de. Finalde "tez" değil "proje raporu" dili kullanılacak.
- 2026-11-10: Repo herkese açık çıktı, özele çevrildi. Dört üyenin erişimi değişmedi.
- 2026-11-10: Ara rapor kaynakçası denetlendi: 36 kaynağın linki ve DOI'si çalışıyor, DOI başlıkları Crossref ile eşleşiyor. Rapor teslime hazır, yalnız kapaktaki öğrenci numaraları kaldı.
- 2026-11-10: Sonuç defteri denetlendi, hata yok. Defter hesap yapmaz, `cati_npv.csv` dosyasını gösterir; hesap `proje/scripts/uretim_hesabi.py` ve `npv_hesabi.py` dosyalarındadır. Finale not: 1.021 çatının hepsinde NPV pozitif (%100 öz tüketim varsayımı), 16 çatı 5 kWp'nin altında (uygunluk analizinde alt eşik düşünülebilir), harita rengi NPV/kWp büyük ölçüde tarife grubunu gösterir.
- 2026-11-08: Eksikler yüklendi: güncel TÜBİTAK önerisi (`raporlar/`), `CALISMA_NOTLARI.md`, `kamu_binalari/`, `proje/cizim_paketi/`, çalışma rehberi ve 2209-A belgeleri.
- 2026-11-08: Colab defterleri çıktılarıyla `proje/notebooks/colab/` altına eklendi. Dünkü sonuç defteri `sonuc_uretim_npv_harita_2026-11-07.ipynb`; açma adımları `README.md`'de.
- 2026-11-08: Üretim, NPV ve Monte Carlo tamamlandı, ara rapor teslime hazırlandı. Çıktılar `ekonomi/` ve `uretim/` klasörlerinde.

## Yiğit
- 2026-12-01: Uygun olmayan 171 çatı için SHAP nedenleri üretildi: `model_verisi/uygunluk/uygunluk_nedenleri.csv` (betik `proje/uygunluk_modeli/suitability_reasons.py`, alanlar `API.md`'de); LLM açıklaması uygun olmayan çatıda yalnız bunları kullanacak. LLM katmanının yeni `aciklama_uret.py` sürümü (Haiku, EN + TR, duruma göre metin, sayı tutmazsa şablon, her çatıyı hemen kaydetme) Dorukhan'ın onayını bekliyor; veritabanına `cati_aciklama.dil` sütunu ve API/sitede dile göre gösterim gerekiyor. Yorumlar henüz üretilmedi.
- 2026-11-27: Uygunluk modelinde Extra Trees ana model oldu (hoca kararı, KARARLAR.md). `proje/uygunluk_modeli/` güncellendi: SHAP ve permütasyon önemi artık Extra Trees'i de kapsıyor, README ve kod etiketleri buna göre düzeltildi; skorlar ve `cati_uygunluk.csv` değişmedi. Tarık: NPV sıralaması yalnız `uygun_et` = 1 olan 848 çatıda yapılmalı.
- 2026-11-24: Uygunluk sonucu 1.085 çatının tamamı için üretildi: `model_verisi/uygunluk/cati_uygunluk.csv` (betik `proje/uygunluk_modeli/predict_all_roofs.py`), alanlar `API.md`'de. RF, XGBoost ve Extra Trees üçü birden yazıldı, ana model kararı hocada. Uygun değil sayısı: RF 152, XGBoost 224, Extra Trees 235, kural 147 (çatı olmayan 2 kayıt hariç). Test skorları değişmedi.
- 2026-11-24: Uygunluk modeli (aşama 1, "panel kurulabilir mi?") `proje/uygunluk_modeli/` altına eklendi: kod, girdi verisi, 200 elle etiketli eğitim çatısı, 111 test etiketi ve sonuçlar. Ana sonuç (110 test çatısı, 15 tohum ortalaması): RF macro F1 0.854, "uygun değil" F1 0.756; kural (tam dolu GES veya net alan < 100 m²) 0.867 / 0.778; fark anlamlı değil. 100 m² eşiği ekip kararı değil, yalnız karşılaştırma için. Kurulum `requirements.txt` ile (scikit-learn sürümü RF sonucunu değiştiriyor). Bilal'e veri notu: çatı olmayan kayıtlar 1076 ve 1391. ExtraTrees (öneride yok, ek karşılaştırma) macro F1 0.895, "uygun değil" F1 0.829 ile kuralın üstünde ve sonucu tohumdan bağımsız; ana model olarak kullanılması hocanın incelemesine bağlı.

## Dorukhan
- 2026-11-30: Site iki dilli oldu (KARARLAR: EN varsayılan, EN + TR). Menüde EN | TR düğmesi; seçim hatırlanıyor, `?lang=tr` ile doğrudan açılabiliyor. Arayüz metinleri `uygulama/web/static/i18n.js`'te. Asistan seçili dilde cevap veriyor. LLM çatı yorumları şimdilik yalnız Türkçe; İngilizce sayfada "Turkish only for now" notuyla gösteriliyor, İngilizce üretimi LLM katmanının işi (Yiğit ile). Haritada mevcut GES rengi mor yapıldı (uygun olmayanların grisiyle karışıyordu).
- 2026-11-29: Uygunluk modeli (Extra Trees, `uygun_et`) veritabanına ve siteye eklendi. Veritabanı: `cati_sonuc`'a `uygun`, `p_uygun`, `uygunluk_kaynagi`, `cati_degil`; `v_cati`'de `durum` (uygun / uygun_degil / mevcut_ges / cati_degil). Sıralama yalnız 848 uygun çatıda; uygun olmayan 171 çatı ve çatı olmayan 2 kayıtta (1076, 1391) NPV ve ekonomi hesaplanmıyor. Toplamlar: 848 çatı, 174,5 MWp, 258,3 GWh/yıl, NPV 4.097 milyon TL. Site: uygun olmayanlar haritada koyu gri ve gizlenebilir, kartında "uygun bulunmadı" ve model olasılığı; uygun çatı kartında uygunluk olasılığı; asistan yalnız uygun çatılarda sıralama yapıyor. 10 deneme yorumu yeni sıralarla yeniden üretildi (1334 uygun çıkmadığı için yerine 871). Tarık'a not: `ilk100_orani` / `grup_ilk_orani` şimdilik eski 1.021 çatılık Monte Carlo'dan; `mc_cati.csv` 848 çatıyla yenilenince bana haber verin, yeni tarama olarak yüklerim. Ayrıntı `API.md`'de. Önceki kurulumu olanlar `kur.bat`'ı yeniden çalıştırıp veritabanını yenilesin.
- 2026-11-25: Web uygulaması `uygulama/` altına eklendi: PostgreSQL + PostGIS veritabanı (5 tablo, `v_cati` görünümü), FastAPI REST API ve tek sayfalık site (harita + öncelik listesi, analiz panosu ve bütçe senaryosu, Gemini asistanı, yöntem). Kurulum `uygulama/kur.bat` (Docker Desktop + Python gerekir), çalıştırma `uygulama/web/baslat.bat`, adres http://localhost:8000. Veri ara rapor `model_verisi/`'nden; toplamlar raporla aynı (1.085 çatı, 177,7 MWp, NPV 4.167 milyon TL). LLM yorumu şimdilik 10 deneme çatısında (`aciklama_uret.py --hepsi` ile tamamı üretilecek). Asistan için Gemini anahtarı gerekir, repoda yok: kendi ücretsiz anahtarınızı alın ya da benden isteyin. Uç noktalar `API.md`'de. Yavuz'a not: harita arayüzü `uygulama/web/static/` altında, üzerinde birlikte çalışabiliriz. Yiğit'e not: uygunluk sonuçları (`cati_uygunluk.csv`) henüz veritabanına ve arayüze eklenmedi.

## Yavuz
