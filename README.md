<p align="center"><img src="uygulama/web/static/gorseller/logo.svg" alt="SolarMap DSS logosu" width="88"></p>

<h1 align="center">SolarMap DSS</h1>

<p align="center"><b>Hangi çatıdan başlamalı?</b><br>
OSB ve kamu binalarında çatı GES uygunluk ve önceliklendirme karar destek sistemi</p>

<p align="center">
  <a href="https://tarikd-a11b.github.io/solarmap-dss/"><b>🌐 Siteyi aç</b></a>
  &nbsp;·&nbsp;
  <a href="https://tarikd-a11b.github.io/solarmap-dss/sistem/"><b>🗺️ Haritaya git</b></a>
</p>

<p align="center">
  <a href="https://tarikd-a11b.github.io/solarmap-dss/sistem/"><img src="uygulama/web/static/gorseller/harita_genel.jpg" alt="Atatürk OSB ve Çiğli kamu binalarının çatıları, NPV'ye göre renklendirilmiş harita" width="860"></a>
</p>

İzmir Atatürk OSB ve Çiğli'deki okul, hastane ve üniversite binalarının çatılarını tek tek ele alıp her biri için güneş paneli potansiyelini, yatırımın getirisini ve bu getirinin ne kadar güvenilir olduğunu hesaplayan; sonra yatırım önceliğini sıralayan bir sistem. Yalnız açık ve ücretsiz veriyle çalışır: LiDAR ya da ücretli yazılım gerekmez.

*Rooftop solar suitability and prioritisation decision support system for İzmir Atatürk OIZ and public buildings in Çiğli. Open data and satellite imagery, roof extraction with SAM, PVGIS yield, a suitability model, NPV with Monte Carlo, and a web map with an AI assistant (Sibly). The site is in English and Turkish.*

## Sonuçlar

| | |
|---|---|
| **1.085** çatı incelendi | **848**'i panele uygun |
| **174,5 MWp** kurulabilir güç | yılda **258,3 GWh** üretim |
| **4,31 milyar TL** yatırım | **4,10 milyar TL** net bugünkü değer |
| 10.000 senaryonun **%96,6**'sında kârlı | Monte Carlo medyanı **2,42 milyar TL** (P10–P90: 0,69–4,41) |
| Kamu binaları kWp başına **2,3 kat** getiri sağlıyor | **38 çatı** her koşulda ilk 100'de |

Taban senaryo, 848 uygun çatı. Kaynak: `model_verisi/ekonomi/`.

## Nasıl çalışıyor?

| 1 · Bina verisi | 2 · Yapay zekâ ile çatı | 3 · İnsan çizimiyle doğrulama | 4 · Mevcut paneller |
|---|---|---|---|
| <img src="uygulama/web/static/gorseller/yontem_1_ayak_izi.jpg" width="200"> | <img src="uygulama/web/static/gorseller/yontem_2_sam.jpg" width="200"> | <img src="uygulama/web/static/gorseller/yontem_3_dogrulama.jpg" width="200"> | <img src="uygulama/web/static/gorseller/yontem_4_ges.jpg" width="200"> |
| OpenStreetMap ve Microsoft bina ayak izleri, Esri uydu görüntüsü | Segment Anything (SAM) her çatının sınırını uydu görüntüsünden çizer | Ekip test çatılarını elle çizdi: medyan IoU **0,878** | Panelle dolu çatılar ayrılır, kısmen dolu olanlardan paneller düşülür |

Ardından her çatı için:

1. **Üretim:** PVGIS ile yıllık elektrik üretimi (kenar boşluğu ve engel payı düşülür).
2. **Uygunluk:** Extra Trees modeli çatının panele uygun olup olmadığına karar verir.
3. **Ekonomi:** 25 yıllık net bugünkü değer, iç verim oranı ve geri ödeme süresi.
4. **Belirsizlik:** 10.000 senaryoluk Monte Carlo ile her çatının olası NPV aralığı ve sıralamasının ne kadar sağlam olduğu.

## Sitede neler var?

| | |
|---|---|
| <img src="uygulama/web/static/gorseller/tam_ekran.jpg" alt="Çatıya tıklayınca açılan bilgi paneli" width="420"><br><br><img src="uygulama/web/static/gorseller/analiz.jpg" alt="Analiz ekranı: bütçe senaryosu ve NPV yoğunlaşması" width="420"> | **Harita:** her çatı NPV'ye göre renkli. Tıklayınca üretim, yatırım, geri ödeme, olası aralık ve çatıya özel yapay zekâ yorumu (Türkçe ve İngilizce, 1.085 çatının hepsi) açılır.<br><br>**Varsayımlar değişirse?** Yatırım maliyeti, döviz kuru, elektrik tarifesi ve iskontoyu kaydırarak çatının getirisini yeniden hesaplayın.<br><br>**Analiz:** bütçeye göre hangi çatıların seçileceği, NPV'nin kaç çatıda yoğunlaştığı, toplam NPV'nin en çok hangi varsayıma bağlı olduğu ve yatırımın kaç yılda geri döndüğü.<br><br>**Asistan Sibly:** "100 milyon TL bütçeyle hangi çatılara öncelik verilmeli?" gibi soruları veritabanından cevaplar; cevaptaki tablo ve grafikler sorgu sonuçlarından kodla çizilir, çatılar haritada gösterilir (Claude Haiku). |

**Altyapı:** Python · PostgreSQL + PostGIS · FastAPI · Leaflet · Claude API · GitHub Pages + Render

## Ekip

MIS411 Bitirme Projesi · İzmir Bakırçay Üniversitesi, Yönetim Bilişim Sistemleri · 2026

| Üye | Sorumluluk |
|---|---|
| [Bilal Tarık Demir](https://github.com/Tarikd-a11b) | Veri hattı, üretim ve NPV hesapları, yayın |
| [Yiğit Eren Yıldırım](https://github.com/YigitErenYil) | Uygunluk modeli, belirsizlik analizi, rapor koordinasyonu |
| [Dorukhan Turhan](https://github.com/dorukk999) | REST API, veritabanı, LLM açıklama katmanı |
| [Yavuz Acer](https://github.com/yvzacer) | Web harita arayüzü ve kullanıcı deneyimi |

Danışman: Doç. Dr. Emine Uçar

## Veri ve atıf

Bina verisi © OpenStreetMap katkıcıları (ODbL) ve Microsoft Building Footprints (ODbL) · Uydu görüntüsü © Esri, Maxar (ticari olmayan kullanım) · Güneş verisi PVGIS © Avrupa Birliği, JRC · Tarifeler EPDK, döviz kuru TCMB.

---

Kodun ve verinin yeri, sonuçları yeniden üretme (Colab dahil) ve ekip notları: **[REPO_REHBERI.md](REPO_REHBERI.md)** · Yöntemin ayrıntısı: [YONTEM.md](YONTEM.md) · Ara rapor: [raporlar/Bitirme_Interim_Report_EN.pdf](raporlar/Bitirme_Interim_Report_EN.pdf)
