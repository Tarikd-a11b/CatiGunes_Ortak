# API ve web harita sözleşmesi

Dorukhan ve Yavuz'un aynı alan adlarıyla çalışması içindir. Veri alanları mevcut dosyalardan alınmıştır. Uç noktalar **öneridir**, ikisi anlaşınca kesinleşir. Değişiklik olursa bu dosya aynı commit'te güncellenir.

## Veri kaynakları
Veri klasörü: bu repoda `model_verisi/`.

| Dosya | Satır | İçerik |
|---|---|---|
| `catilar.gpkg`, katman `cati_son` | 1.085 | Son çatı geometrisi, EPSG:4326 |
| `catilar.gpkg`, katman `uygun_alan` | 1.021 | Panel konabilecek alan, EPSG:4326 |
| `ekonomi/cati_npv.csv` | 1.085 | Çatı başına ekonomi sonuçları ve sıralar |
| `ekonomi/mc_cati.csv` | 848 | Çatı başına belirsizlik sonuçları (yalnız `uygun_et` = 1 çatılar, 2026-11-30) |
| `uygunluk/cati_uygunluk.csv` | 1.085 | Çatı başına uygunluk sonucu ("panel kurulabilir mi?") |
| `uygunluk/uygunluk_nedenleri.csv` | 171 | Extra Trees'in uygun bulmadığı çatılarda kararı en çok etkileyen en fazla 2 neden (SHAP) |
| `uretim/cati_uretim.csv` | 1.085 | Alan ve üretim |
| `firmalar/firma_cati_eslesme.csv` | | Firma–çatı eşleşmesi |

Tüm dosyalar `cati_id` (tam sayı) ile birleşir.

## Değerler
| Alan | Değerler |
|---|---|
| `bolge` | `ataturk_osb` (1.005), `cigli_kamu` (80) |
| `tur` | `sanayi` (997), `okul` (48), `universite` (29), `sanayi_disi` (8), `hastane` (3) |
| `panel_durumu` | `panel_yok` (996), `tam_dolu` (64), `kismi_panel_dusuldu` (25) |
| `geometri_kaynagi` | `sam` (828), `insan` (160), `ayak_izi` (97) |
| `supheli` | `true` (128), `false` (957) |

## Arayüzde gösterilecek ana alanlar
| Alan | Birim | Anlamı |
|---|---|---|
| `cati_alan_m2`, `uygun_alan_m2`, `net_alan_m2` | m² | Çatı alanı; mevcut GES düşülmüş alan; kenar boşluğu da düşülmüş kullanılabilir alan (kamu 1,2 m, sanayi 2 m; kWp bundan, sitede "Kullanılabilir alan"). Veritabanında 2026-12-01'den beri (`uygulama/veritabani/guncelleme_net_alan.py`). |
| `kwp_merkez` | kWp | Kurulu güç (temel senaryo) |
| `kwh_merkez` | kWh/yıl | Yıllık üretim |
| `yatirim_TL` | TL | Kurulum maliyeti |
| `npv_TL` | TL | Net bugünkü değer |
| `geri_odeme_yil` | yıl | Geri ödeme süresi |
| `sira_npv`, `sira_npv_kWp`, `sira_uretim` | sıra | Çatının sıralamadaki yeri |
| `npv_p10`, `npv_p50`, `npv_p90` | TL | Belirsizlik aralığı (`mc_cati.csv`) |
| `p_npv_poz` | oran | Senaryolarda NPV'nin pozitif çıkma payı |
| `ilk50_hepsi` | oran | Senaryolarda ilk 50'de kalma payı |

## Boş değerler
- `tam_dolu` olan 64 çatıda `kwp_merkez` 0'dır; ekonomi alanları ve sıralar boştur (NaN). API bunları `null` döndürmeli.
- Harita bu çatıları "mevcut GES, potansiyel yok" olarak göstermeli. Sıfır NPV gibi göstermemeli.
- Bu 64 çatı `uygun_alan` katmanında ve `mc_cati.csv`'de yoktur.

## Uygunluk alanları (`uygunluk/cati_uygunluk.csv`)
Betikle üretilir: `proje/uygunluk_modeli/predict_all_roofs.py`. Elle değiştirilmez.

| Alan | Değer | Anlamı |
|---|---|---|
| `p_uygun_rf`, `p_uygun_xgb`, `p_uygun_et` | 0–1 | Random Forest / XGBoost / Extra Trees'e göre "uygun" olasılığı |
| `uygun_rf`, `uygun_xgb`, `uygun_et` | 1 / 0 | Karar (olasılık ≥ 0,5 ise 1) |
| `uygun_kural` | 1 / 0 | Kural sonucu (tam dolu GES veya net alan < 100 m²), yalnız karşılaştırma |
| `karar_kaynagi` | `model`, `kural_tam_dolu_GES` | Tam dolu GES'li 64 çatıda karar kuraldan gelir, olasılık boştur |
| `etiket_kumesi` | `egitim`, `test`, `yok`, `cati_degil` | Çatı elle etiketlendi mi |
| `el_etiketi` | 1 / 0 / boş | Elle verilen etiket |
| `cati_degil` | true / false | Etiketlemede çatı olmadığı görülen kayıtlar (1076, 1391) |

- Uygulamada ana model Extra Trees'tir: karar için `uygun_et`, olasılık için `p_uygun_et` kullanılır (KARARLAR.md, 27 Kasım 2026). RF ve XGBoost sütunları karşılaştırma içindir.
- `cati_degil` true olan kayıtlar haritada uygunluk rengiyle gösterilmemeli.
- Eğitim çatılarındaki model tahmini, modelin bu çatıları görmüş olması nedeniyle başarı göstergesi değildir.

### Uygun olmama nedenleri (`uygunluk/uygunluk_nedenleri.csv`, 2026-12-01)
Betikle üretilir: `proje/uygunluk_modeli/suitability_reasons.py`. Satırlar yalnız `uygun_et` = 0 olan 171 gerçek çatı (tam dolu GES ve çatı olmayan kayıtlar yok). LLM açıklaması uygun olmayan çatıda yalnız bu nedenleri kullanır.

| Alan | Anlamı |
|---|---|
| `neden_1`, `neden_2` | Neden anahtarı; ikinci neden yoksa boş |
| `deger_1`, `deger_2` | Metinde yazılabilecek değer; değeri olmayan nedende boş |

Anahtarlar ve değer birimi: `small_usable_area` (net alan, m²), `small_roof` (çatı alanı, m²), `narrow_roof` (genişlik, m), `setbacks_take_large_share` (net alanın çatı alanına oranı, %), `split_into_parts` (parça sayısı), `partly_covered_by_pv` (mevcut panel payı, %), `long_narrow_shape`, `irregular_shape`, `openings_in_roof` (değersiz).

## Uç noktalar (uygulandı, `uygulama/web/api/main.py`)
Kurulum ve çalıştırma `uygulama/README.md`'de. API veritabanındaki `v_cati` görünümünü okur; alan adları buradaki CSV adlarından biraz farklıdır (`kwp`, `kwh_yil`, `yatirim_tl`, `npv_tl`, `sira_grup` vb.).

| Uç nokta | Döndürdüğü |
|---|---|
| `GET /api/catilar?grup=sanayi\|kamu\|diger` | GeoJSON, harita için özet alanlar |
| `GET /api/catilar/{cati_id}` | Tek çatının tüm alanları; `aciklama` alanında yorum, dile göre: `{"en": {...}, "tr": {...}}` (yalnız olan diller; hiç yoksa `null`). Her dilde `ozet`, `sira_nedeni`, `belirsizlik`, `veri_guvenilirligi` ve `model` (LLM adı ya da LLM'siz şablon için `sablon`). İki dil birlikte döner, site seçili dili gösterir |
| `GET /api/siralama?olcut=npv\|npv_kwp\|uretim&grup=sanayi\|kamu&limit=` | Sıralı liste (grup verilirse grup içi sıra) |
| `GET /api/ozet` | Bölge ve tür toplamları |
| `GET /api/analiz` | Analiz panosu için sıralamaya giren (uygun) 848 çatının özet satırları |
| `GET /api/bolgeler` | Bölge sınırları (GeoJSON) |
| `POST /api/sohbet` | Asistan: soru Claude'a gider, Claude gerekirse salt okunur kullanıcıyla SQL çalıştırır. Gövde `{mesajlar, dil}`; `dil` `en` ya da `tr` (varsayılan `tr`), cevap ve hata metinleri bu dilde. Dönüş `{cevap, gorseller, gecmis, cati_idler, sorgu_sayisi, kullanim}`. `gorseller`: 0–2 görsel (`kartlar`, `cubuk_grafik`, `pasta`, `tablo`), değerleri sorgu satırlarından sunucu kurar (aşağıda). `gecmis`: takip soruları için metin + tablo özeti (site sohbet geçmişine bunu koyar). `kullanim` = `{giris, onbellek_yaz, onbellek_oku, cikis, duzeltme, usd}` |

LLM katmanı yeni hesap yapmaz. Yalnız bu alanları okuyup metne çevirir ve metindeki sayılar kayıtla eşleşmelidir (`uygulama/veritabani/aciklama_uret.py` bunu denetler; uyuşmayan yorum gösterilmez).

### Yorumlar iki dilde (`cati_aciklama.dil`, 2026-12-01)
- `cati_aciklama` anahtarı `(cati_id, tarama_id, dil)`; `dil` `en` ya da `tr`. Eski Türkçe yorumlar `tr` olarak kaldı. `v_cati.aciklama_var` yoruma `EXISTS` ile bakar, iki dil satırı çatıyı ikilemez.
- `aciklama_uret.py` (Haiku, EN + TR): uygun çatıya ekonomi ve sıra; uygun olmayana SHAP nedenleri (`uygunluk_nedenleri.csv`) ve model olasılığı; mevcut GES ve çatı olmayan kayda LLM'siz şablon. Sayı tutmazsa bir kez daha sorar, yine tutmazsa ya da servis hata verirse şablon yazar (`model` = `sablon`). Kullanılabilir alan olarak `net_alan_m2` kullanılır.
- Uygun olmayan çatının olasılığı yuvarlanınca %50 çıkıyorsa (397, 648, 879, 1356, 1469; gerçek değer 0,5'in hemen altında) metin ve kart "%50'nin hemen altında / below 50%" yazar.
- Eski kurulum: `uygulama/veritabani/guncelleme_aciklama_dil.sql` (net alan güncellemesinden sonra). Yeni kurulumda gerekmez.

### LLM katmanı ayarları ve maliyet (2026-12-02, 10 çatılık deneme sonrası)
- Model `claude-haiku-5-5` (asistan ve yorumlar). `temperature` gönderilmez (Haiku 5.5 varsayılan dışı değeri reddeder); Haiku'da sunucu tarafı yedek model (`fallbacks`) yok, güvenlik reddi ayrıca yakalanır.
- Yorumlar kısa ve karar odaklı: uygun çatıda `ozet` = değerlendirme ve sıra, `sira_nedeni` = ekonomik potansiyel (yatırım, 25 yıllık NPV, geri ödeme, güç, üretim), `belirsizlik` = risk (%80 aralığı, kârlı senaryo, üst grupta kalma). Uygun olmayanda `ozet` = karar, `sira_nedeni` = SHAP nedenleri, `belirsizlik` = model olasılığı. `veri_guvenilirligi` boş yazılır (çatı sınırının nasıl çizildiği kartta gösterilmez; bilgi `v_cati.geometri_kaynagi`'nda, asistan sorulursa getirir).
- LLM'e teknik alan gönderilmez (çatı sınırı kaynağı, tarife). Metin kodla denetlenir: kayıtta olmayan ya da yanlış yuvarlanmış sayı, "açıkça/clearly" gibi nitelemeler, alt uç pozitifken "zarar", kayıtta olmayan ek yorum ("öne çıkan", "eşiğe yakın", "m2"). Takılan metin bir kez yeniden istenir, yine olmazsa şablon yazılır. İfade denetimi (2026-12-10, Yiğit'in kontrolünden sonra): yanlış kapsam ("İzmir genelinde 848 çatı"), yarım ya da ters okunabilen "kalma oranı neredeyse hiç (değil)", yüzdesiz "oranı yüksek/düşük", aynı bilginin tekrarı, "grubunun ilk 50'ye" gibi bozuk ek, talimattaki %5 eşiğinin metne girmesi, "kârlı senaryoların %X'i", veritabanı alan adı, binlik ayraçsız ("-4638 TL") ya da yuvarlanmamış ("2.465.752 TL") sayı; EN'de "in 23%." gibi neyin yüzdesi olduğu belirsiz ifade.
- `--effort medium` varsayılan (denemede 20/20 ilk seferde geçti; `low` 19/20 ve 7 tekrar).
- Tüm çatıların yorumları üretildi (2026-12-07): 1.085 çatı × 2 dil; 1.019 uygun / uygun olmayan çatıda Haiku, 64 mevcut GES ve 2 "çatı değil" kaydında şablon. Denetimden geçemeyip şablona düşen 1 yorum yeniden üretildi; sonuçta tümü Haiku ya da durum gereği şablon. Toplam ~$1,65 (TR ~$0,85, EN ~$0,79). Kurulum dökümünde hepsi var; yeniden üretmek yalnız yeni analizde ya da kural değişince gerekir (`aciklama_uret.py --hepsi`, `--eksikler` yalnız eksikleri yazar).
- Ölçülen maliyet (Claude Console ile tutarlı): yorum ~$0,0007–0,0009 / çatı × dil; 1.019 çatı × 2 dil ~$1,4–1,7. Asistan ortalama ~$0,0015 / soru (21 soru; en düşük $0,0008, en yüksek $0,0023). Asistan her sorunun kullanımını `uygulama/web/kullanim_sohbet.jsonl`'a yazar (repoya girmez).
- Asistan bütçe sorularında sitenin bütçe senaryosuyla aynı kuralı kullanır (sırayla gez, sığanı al, sığmayanı atla); talimattaki hazır SQL ile 50 milyon, 500 milyon ve 2 milyar TL'de sitenin seçtiği çatıların aynısı çıktı.

### Asistan görselleri: değerler veritabanından, kodla (2026-12-06)
Önceki sürümde LLM tabloları markdown olarak kendisi yazıyordu; 16 cevaplık denemede 4 yanlış ifade çıktı (geniş satırdan yanlış hücre: "1493 genel sıra 4"; ters karşılaştırma: "47 daha kısa geri ödemeli"; "kalan 1 milyondan az"). Yeni düzen:
- Claude `sql_calistir` ile sorgular, `cevap_ver` aracıyla biter: kısa `metin` + en fazla iki görsel seçimi (hangi `sorgu_no`, hangi kolonlar, başlık, biçim). Görselin değerlerini LLM yazmaz; sunucu sorgu satırlarından kurar, site biçimlendirir (TR/EN, milyon TL, MW, %, yıl).
- Görsel türleri: `kartlar` (tek satırlık özet, 1–6 gösterge), `cubuk_grafik` (etiket + değer, en fazla 10), `pasta` (2–6 dilim; yüzdeleri sunucu hesaplar), `tablo` (`satir` en fazla 5 sütun ya da `karsilastirma` 2–4 kayıt yan yana; isteğe bağlı satır içi çubuk ve toplam satırı; toplam yalnız `toplanir` işaretli sütunlarda ve kodla).
- Metin denetimi (tutmazsa bir kez düzelttirilir, yine tutmazsa nötr cümle; görsel tutarsızsa gösterilmez): sorgu sonuçlarında olmayan ya da yanlış yuvarlanmış sayı; görsel varken karşılaştırma/sıralama yorumu ("daha", "en yüksek", "-den yüksektir", "öndedir", "more", "exceeds" …; soruda geçen ifade serbest); veritabanı adı (`sira_npv` gibi); kendi süreci hakkında yorum ("önceki cevabım doğrulanmadı", "sorgu"); başlık/metin ile çizilen kolonun ölçü uyumsuzluğu (metin "NPV" derken grafikte çatı sayısı gibi).
- Sabit görseller: sunum soruları ve sitedeki hazır sorular (`api/main.py` `GORSEL_TERCIHI`, TR + EN; yazılsa da tıklansa da) her zaman belirlenen görseli döndürür; model başka görsel seçerse sunucu geri çevirir. Denemede 24/24 tuttu.
  | Soru | Görsel |
  |---|---|
  | Sistemin genel durumu nedir? / Atatürk OSB'nin toplam potansiyeli ne kadar? / Çatı 1415'in özetini ver. | kartlar |
  | Çatıların durumlara göre dağılımı nedir? / Çatı türlerine göre toplam NPV nasıl dağılıyor? | pasta |
  | NPV'si en yüksek 8 sanayi çatısını grafikle göster. / Sanayide (kamuda) en öncelikli 10 çatı / kWp başına en çok getiri | cubuk_grafik |
  | Her koşulda öncelikli sanayi çatıları hangileri? | cubuk_grafik: grubun ilk 50'sinde kalma payı (Monte Carlo) |
  | Çatı 47 ile çatı 1493'ü karşılaştır. / Sanayi ve kamu binalarını karşılaştırır mısın? | tablo, karşılaştırma düzeni |
  | 100 (500) milyon TL bütçe / mevcut GES'li en büyük çatılar / yorumu olan çatılar | tablo (bütçede toplam satırı) |
- Talimat ve araç tanımları önbelleğe alınır (Haiku 5.5: önbellekten okuma $0,01, yazma $0,125, giriş $0,10, çıkış $0,50 / 1M token).
- Ölçüm (aynı 8 soru): önceki sistem $0,00181 / soru, önbellekli $0,00140, yeni sistem $0,00103 (−%43). 24 soruluk son turda ortalama $0,00086. 1.000 soru ~$0,9–1,0; canlı sitede günde 100 soru sınırıyla en fazla ~$2,6–3 / ay.
- Sitede sohbetin başındaki 8 kart bu tablodaki sunum sorularıdır (genel durum, dağılım, türlere göre NPV, en iyi 8, çatı 1415 özeti, 47–1493 karşılaştırması, 100 milyon TL bütçe, her koşulda öncelikli); alt şeritte önce bunlar, sonra diğer hazır sorular.
- Bilinen sınır: denetim sayıyı ve bilinen kalıpları yakalar; listede olmayan bir sözcükle kurulmuş yanlış yorumu yakalayamaz. Bu yüzden görsel varken metin tek, tanımlayıcı cümledir; bilgiyi görsel taşır.
- Canlı yayın: cevap biçimi değişti (`gorseller`). Render (sunucu) ve Pages (site) birlikte güncellenmeli; yalnız biri güncellenirse eski site görselleri göstermez.

### `v_cati` hazır kopya (2026-12-02)
`v_cati` artık hazır tutulan bir kopya (materialized view, `cati_id` indeksli); hesap `v_cati_hesap` görünümünde. Kolonlar ve satırlar aynı, API değişmedi. Haritada bir çatıya basınca (`GET /api/catilar/{id}`) veritabanı yalnız o çatının satırını okur; önceden sıraları her istekte 1.085 çatının hepsi için yeniden hesaplıyordu (yerel ölçüm, aynı sorgu: önce 43–174 ms, sonra 2,5–13 ms). Veri ya da yorum değişince `REFRESH MATERIALIZED VIEW v_cati;` gerekir; `yukle.py` ve `aciklama_uret.py` bunu yapar. Eski kurulum: `uygulama/veritabani/guncelleme_v_cati_hazir.sql`.

### Uygunluk alanları veritabanında (29 Kasım 2026)
`v_cati` ve API'de `uygun_et` → `uygun`, `p_uygun_et` → `p_uygun`, `karar_kaynagi` → `uygunluk_kaynagi`, `cati_degil` → `cati_degil` olarak durur. Bunlardan türetilen `durum` alanı:

| `durum` | Sayı | Anlamı |
|---|---|---|
| `uygun` | 848 | Extra Trees uygun buldu, çatı gerçek. Ekonomi, Monte Carlo ve sıralar yalnız bunlarda dolu |
| `uygun_degil` | 171 | Extra Trees uygun bulmadı. NPV, yatırım, geri ödeme ve Monte Carlo alanları `null`, sırası yok |
| `mevcut_ges` | 64 | Tam dolu GES (kural). Önceki gibi |
| `cati_degil` | 2 | 1076 ve 1391. Model kararı ne olursa olsun ekonomisi yok |

- `kwp` ve `kwh_yil` uygun olmayan çatılarda fiziksel potansiyel olarak durur ama toplamlara (`/api/ozet`, `v_ozet`) girmez.
- `GET /api/catilar` özelliklerine `durum` ve `p_uygun` eklendi. `GET /api/ozet` toplamına `uygun_cati` ve `uygun_degil_cati` eklendi; `mwp` ve `gwh_yil` yalnız uygun çatılardan.
- Toplamlar (uygun 848 çatı): 174,5 MWp, 258,3 GWh/yıl, yatırım 4.315 milyon TL, NPV 4.097 milyon TL.
- Monte Carlo 30 Kasım'da yalnız 848 uygun çatıyla yeniden koşuldu ve `2026-11-30_mc848` taraması olarak yüklendi: `ilk100_orani` ve `grup_ilk_orani` artık uygun çatılar arasındaki sıralamadan. Çatı başına p10/p50/p90 ve `p_npv_poz` rastgele çekim sırası değiştiği için küçük oynadı (en büyük fark 0,99 milyon TL, çatı 1493 p10; ortanca ~0,01 milyon TL; `p_npv_poz` en çok 0,013).
- `ekonomi/cati_npv.csv` içindeki `sira_npv`, `sira_npv_kWp`, `sira_uretim` 1 Aralık'tan beri yalnız 848 uygun çatı arasında (diğerlerinde boş). `sira_npv` ve `sira_uretim` `v_cati` ile birebir aynı; `sira_npv_kWp` birkaç basamak farklı olabilir (veritabanı kWp'yi 0,1'e yuvarlıyor, yakın değerlerde sıra değişiyor).
