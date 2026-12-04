# Ara rapor → final rapor rakam tablosu

Final raporda (yalnız İngilizce) değişmesi gereken sonuç rakamları. Fark tek bir karardan geliyor: ekonomi ve sıralama artık yalnız Extra Trees'in uygun bulduğu 848 çatıda (`uygun_et` = 1, çatı olmayan 2 kayıt hariç). Ara rapor 64 tam dolu çatı dışındaki 1.021 çatının hepsini kullanıyordu.

Kaynak (2026-12-04'te yeniden hesaplandı): `model_verisi/ekonomi/cati_npv.csv` + `model_verisi/uygunluk/cati_uygunluk.csv`, `model_verisi/ekonomi/mc_ozet.csv` (TAM kurgu). Veritabanı özeti (`/api/ozet`) aynı toplamları veriyor.

## Ana rakamlar

| Metric | Interim report (1,021 roofs) | Final (848 suitable roofs) | Where in the interim report |
|---|---|---|---|
| Roofs in the economic analysis | 1,021 | 848 | §4 opening paragraph, §4.4, Table 14 |
| Installed capacity | 177.7 MWp | 174.5 MWp | §4 opening paragraph, §4.4 (Table 13, Table 14) |
| Annual yield | 263 GWh | 258.3 GWh | §4 opening paragraph, §4.4, Table 14 |
| Investment | TRY 4.40 billion | TRY 4.31 billion | §4.4, Table 14 |
| NPV (base scenario) | TRY 4.17 billion | TRY 4.10 billion | §4.4, Table 14 |
| Payback, median across roofs | 7 years | 6 years | Table 14 (Total row) |
| Monte Carlo median NPV | ~TRY 2.5 billion (2.47) | TRY 2.42 billion | §4.4, "Uncertainty" paragraph |
| Monte Carlo P10–P90 | TRY 0.7–4.5 billion (0.71–4.47) | TRY 0.69–4.41 billion | §4.4, "Uncertainty" paragraph |
| Share of scenarios with NPV > 0 | ~97% | 96.6% | §4.4, "Uncertainty" paragraph |

Değişmeyenler: 1.085 çatı, toplam çatı alanı 2.244.145 m², SAM medyan IoU 0,878 / insan–insan 0,935 / %88 eşik üstü, ilk 50 kararlılığı %82 (YONTEM.md).

## Table 14, final version (base scenario; payback undiscounted, median across roofs)

| Group | Roofs | MWp | GWh/year | Investment (TRY million) | NPV (TRY million) | Payback (years) |
|---|---|---|---|---|---|---|
| Industrial | 775 | 158.8 | 234.5 | 3,926 | 3,373 | 7 |
| Non-industrial (OIZ) | 7 | 1.0 | 1.5 | 25 | 25 | 6 |
| University | 25 | 9.6 | 14.5 | 233 | 456 | 4 |
| School | 38 | 2.8 | 4.3 | 75 | 127 | 4 |
| Hospital | 3 | 2.4 | 3.6 | 55 | 115 | 4 |
| **Total** | **848** | **174.5** | **258.3** | **4,315** | **4,097** | **6** |

Ara rapordaki hali (karşılaştırma için): Industrial 933 / 161.5 / 238.6 / 4,003 / 3,424 / 7; Non-industrial 8 / 1.0 / 1.5 / 26 / 25 / 6; University 29 / 9.7 / 14.6 / 235 / 459 / 4; School 48 / 3.2 / 4.8 / 85 / 143 / 4; Hospital 3 / 2.4 / 3.6 / 55 / 115 / 4; Total 1,021 / 177.7 / 263.1 / 4,403 / 4,167 / 7.

## Metinde dikkat
- Toplam geri ödeme medyanı 7 → 6 yıl: elenen 173 çatı çoğunlukla zayıf sanayi çatıları; grup medyanları değişmedi.
- "Uygun olmayan" sayısı: 171 çatı (ET) + 2 çatı olmayan kayıt = 173; 89 çatıda mevcut GES var, 64'ü tam dolu.
- Kamu çatıları "uzun vade" diye yazılmamalı: pilotun içinde ve kWp başına en kârlı grup (geri ödeme 4 yıl, sanayi 7).
- Sınırlılık cümlesi (uygunluk modelinin hatası ekonomiye taşınır): `YONTEM.md`, "Monte Carlo, final hali".
