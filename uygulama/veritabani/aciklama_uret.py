"""Her catinin sonuclarini Claude ile sade bir aciklamaya cevirir (Ingilizce ve Turkce) ve cati_aciklama tablosuna yazar.

LLM yeni hesap yapmaz ve karar vermez; yalnizca v_cati'deki kaydi okunur metne cevirir.
- Uygun catilar (durum = uygun): ozet, sira, belirsizlik (Monte Carlo), veri guvenilirligi.
- Uygun olmayan catilar (durum = uygun_degil): ozet, neden uygun bulunmadigi (SHAP nedenleri,
  uygunluk_nedenleri.csv), modelin uygunluk olasiligi, veri guvenilirligi. Ekonomi ve sira yok.
- Tam dolu GES (mevcut_ges) ve cati olmayan kayitlar (cati_degil): LLM'e gitmez, sablon metin.

Her dil icin ayri istek gider. Metindeki her sayi kayittaki bir degerle karsilastirilir; tutmazsa
bir kez daha denenir, yine tutmazsa ya da servis hata verirse o cati icin sablon metin yazilir.
Boylece sitede yanlis sayili metin cikmaz ve hicbir cati yorumsuz kalmaz (model = "sablon").
Her cati uretilir uretilmez kaydedilir; yarida kesilirse --eksikler ile kalinan yerden devam edilir.

Kullanim (web klasorundeki sanal ortamla):
    ..\\web\\.venv\\Scripts\\python aciklama_uret.py --deneme             # 10 deneme catisi
    ..\\web\\.venv\\Scripts\\python aciklama_uret.py --cati 47 988         # belirli catilar
    ..\\web\\.venv\\Scripts\\python aciklama_uret.py --hepsi               # tum catilar (1.085)
    ..\\web\\.venv\\Scripts\\python aciklama_uret.py --hepsi --eksikler    # yalniz henuz yazilmamislar
    ..\\web\\.venv\\Scripts\\python aciklama_uret.py --deneme --kuru       # veritabanina yazmaz, dosyaya yazar
    ..\\web\\.venv\\Scripts\\python aciklama_uret.py --deneme --sablon     # LLM'siz, yalniz sablon (anahtar gerekmez)
    --dil en / --dil tr ile tek dil uretilebilir (varsayilan ikisi de).

Ayarlar ..\\web\\.env dosyasindan okunur: DATABASE_URL, ANTHROPIC_API_KEY.
Net alan (kenar boslugu dusulmus kullanilabilir alan) v_cati.net_alan_m2'den okunur; kayitta yoksa
model_verisi/uretim/cati_uretim.csv'ye bakilir. Veritabaninda olmayan tek ek veri:
model_verisi/uygunluk/uygunluk_nedenleri.csv (uygun olmayan catilarin SHAP nedenleri).
Veritabani: cati_aciklama tablosunda dil sutunu gerekir (sema.sql; eski kurulumda guncelleme_aciklama_dil.sql).
"""
import argparse
import csv
import json
import re
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent
REPO = KOK.parents[1]
VERI = REPO / "model_verisi"

MODEL = "claude-haiku-5-5"
DILLER = ("en", "tr")
DENEME_CATILARI = [47, 1493, 1415, 1432, 1230, 33, 816, 647, 988, 871]  # 871: uygun catilarda sondan siralarda
ALANLAR = ["ozet", "sira_nedeni", "belirsizlik", "veri_guvenilirligi"]
SEMA = {
    "type": "object",
    "properties": {k: {"type": "string"} for k in ALANLAR},
    "required": ALANLAR,
    "additionalProperties": False,
}
LLM_DURUMLARI = ("uygun", "uygun_degil")      # digerleri dogrudan sablon
GRUP_UST = {"sanayi": 50, "kamu": 20}         # grup ici "ilk N" esikleri (Monte Carlo)
DENEME_SAYISI = 2                             # sayi tutmazsa LLM'e en fazla bu kadar sorulur


# =====================================================================
# Ad ve etiketler (iki dil)
# =====================================================================
TUR_AD = {
    "en": {"sanayi": "industrial roof", "sanayi_disi": "non-industrial building", "okul": "school",
           "hastane": "hospital", "universite": "university building"},
    "tr": {"sanayi": "sanayi çatısı", "sanayi_disi": "sanayi dışı bina", "okul": "okul",
           "hastane": "hastane", "universite": "üniversite binası"},
}
BOLGE_AD = {"en": {"ataturk_osb": "Atatürk Organised Industrial Zone (OIZ)", "cigli_kamu": "Çiğli"},
            "tr": {"ataturk_osb": "Atatürk OSB", "cigli_kamu": "Çiğli"}}
BOLGE_YER = {"en": {"ataturk_osb": "in Atatürk OIZ", "cigli_kamu": "in Çiğli"},
             "tr": {"ataturk_osb": "Atatürk OSB'de", "cigli_kamu": "Çiğli'de"}}
PANEL_AD = {
    "en": {"panel_yok": "no existing panels on the roof",
           "kismi_panel_dusuldu": "part of the roof already has panels; that part was left out",
           "tam_dolu": "the whole roof is already covered by panels"},
    "tr": {"panel_yok": "çatıda mevcut panel yok",
           "kismi_panel_dusuldu": "çatının bir kısmında mevcut panel var, o kısım düşüldü",
           "tam_dolu": "çatının tamamı mevcut panellerle kaplı"},
}
GEOMETRI_AD = {
    "en": {"sam": "detected automatically from satellite imagery", "insan": "drawn by hand",
           "ayak_izi": "taken from the registered building outline"},
    "tr": {"sam": "uydu görüntüsünden otomatik çıkarıldı", "insan": "elle çizildi",
           "ayak_izi": "kayıtlı bina sınırından alındı"},
}
GRUP_AD = {"en": {"sanayi": "industrial", "kamu": "public"}, "tr": {"sanayi": "sanayi", "kamu": "kamu"}}

# SHAP neden anahtari -> metin ({d}: deger). Anahtarlar ve birimler uygunluk_nedenleri.csv ile ayni.
NEDEN_AD = {
    "en": {
        "small_usable_area": "the net area where panels can go is small ({d} m²)",
        "small_roof": "the roof is small ({d} m²)",
        "narrow_roof": "the roof is narrow (about {d} m wide)",
        "setbacks_take_large_share": "after the edge setbacks, the net area is only {d}% of the roof area",
        "long_narrow_shape": "the roof is long and thin",
        "irregular_shape": "the roof has an irregular shape",
        "split_into_parts": "the roof is split into {d} separate parts",
        "partly_covered_by_pv": "about {d}% of the roof already has panels",
        "openings_in_roof": "the roof has openings",
    },
    "tr": {
        "small_usable_area": "panel konabilecek net alan küçük ({d} m²)",
        "small_roof": "çatı küçük ({d} m²)",
        "narrow_roof": "çatı dar (genişliği yaklaşık {d} m)",
        "setbacks_take_large_share": "kenar boşlukları düşülünce net alan, çatı alanının yalnızca %{d} kadarı",
        "long_narrow_shape": "çatı uzun ve ince",
        "irregular_shape": "çatının biçimi düzensiz",
        "split_into_parts": "çatı {d} ayrı parçadan oluşuyor",
        "partly_covered_by_pv": "çatının yaklaşık %{d} kadarında zaten panel var",
        "openings_in_roof": "çatıda boşluklar var",
    },
}


# =====================================================================
# Talimatlar (system prompt)
# =====================================================================
ORTAK = {
    "en": """You are the explanation layer of the ÇatıGüneş decision support system. You explain the rooftop
solar (PV) analysis result of one roof in İzmir (Atatürk OIZ industrial zone or public buildings in
Çiğli) in plain English for a decision maker with no technical background.

RULES
1. Use only the information in the record you are given. Do not calculate, estimate or add anything
   that is not in the record.
2. Every number in your text must be a rounded value from the record. Never compute a new number
   (difference, ratio, sum) yourself.
3. Do not add opinions or cause-and-effect claims ("this gives a high return", "an advantage").
   Only state the values.
4. Write numbers simply:
   - Money: 1 million TL and above as "60.1 million TL" (one decimal), 10 thousand to 1 million as
     "852 thousand TL", below 10 thousand as a whole number ("8,540 TL"). Negative values with a
     minus sign ("-1.2 million TL").
   - Power: 1,000 kWp and above as "2.52 MW", 10 kWp and above as a whole number ("394 kWp").
   - Production: 1 million kWh and above as "3.72 million kWh", 10 thousand to 1 million as
     "582 thousand kWh", below that as a whole number ("4,509 kWh").
   - Area: "24,085 m²". Percent: "98%". Price: "334.7 kuruş/kWh" (1 TL = 100 kuruş).
5. Do not make decisions or give advice ("you should invest"). The system sets the ranking.
6. Plain, everyday English. At most 2 short sentences per field. No exaggerated adjectives.
7. Explain a technical term the first time it appears: NPV = net present value.
8. Write in English only. Keep names of places and institutions as they are.""",
    "tr": """Sen ÇatıGüneş karar destek sisteminin açıklama katmanısın. Görevin, İzmir Atatürk OSB ve
Çiğli kamu binalarındaki bir çatının çatı GES (güneş enerjisi santrali) analiz sonucunu, teknik
bilgisi olmayan bir karar vericinin anlayacağı sade bir Türkçeyle açıklamaktır.

KURALLAR
1. Yalnızca sana verilen kayıttaki bilgileri kullan. Yeni hesap yapma, tahmin yürütme, kayıtta
   olmayan bir bilgi ekleme.
2. Metinde kullandığın her sayı kayıttaki bir değerin yuvarlanmış hali olmalı. Kayıtta olmayan bir
   sayıyı (fark, oran, toplam gibi) kendin hesaplayıp yazma.
3. Neden-sonuç ilişkisi kurma ve yorum katma ("bu yüksek getiriyi sağlıyor", "avantaj sağlıyor"
   gibi ifadeler kullanma). Değerleri yalnızca söyle.
4. Sayıları sade ve yuvarlanmış yaz:
   - Para: 1 milyon TL ve üstü "60,1 milyon TL" (tek ondalık), 10 bin ile 1 milyon arası
     "852 bin TL", 10 bin TL altı tam sayı ("8.540 TL"). Eksi değerleri eksi işaretiyle yaz
     ("-1,2 milyon TL").
   - Güç: 1.000 kWp ve üstü "2,52 MW", 10 kWp ve üstü tam sayı ("394 kWp").
   - Üretim: 1 milyon kWh ve üstü "3,72 milyon kWh", 10 bin ile 1 milyon arası "582 bin kWh",
     altı tam sayı ("4.509 kWh").
   - Alan: "24.085 m²". Yüzde: "%98". Fiyat: "334,7 kuruş/kWh".
5. Karar verme ve tavsiye dili kullanma ("yatırım yapılmalı" deme). Sıralamayı sistem belirler.
6. Sade, günlük bir Türkçe kullan. "yer almaktadır" yerine "yer alıyor", "öngörülmektedir" yerine
   "bekleniyor" yaz. Her başlık en fazla 2 kısa cümle. Abartılı sıfat kullanma.
7. Teknik terimleri ilk geçtiği yerde açıkla: NPV = net bugünkü değer.
8. Yalnızca Türkçe yaz. Yer ve kurum adlarını olduğu gibi bırak.""",
}

ALAN_TALIMATI = {
    ("en", "uygun"): """FIELDS (the record has status "suitable": the suitability model found panels can be installed)
- ozet: Building type, location, roof area, net area for panels, installable power and annual production.
- sira_nedeni: Rank within its group (if it has one) and overall, and the values behind it: investment,
  NPV, payback period, electricity price. Buildings outside the groups have only an overall rank.
- belirsizlik: Result of the 10,000-scenario Monte Carlo test, in two sentences:
  1st: "In 80% of the scenarios, NPV is between X and Y". If the lower end is negative, add "there is
  also a small chance of a loss in bad scenarios".
  2nd: the share of profitable scenarios ("profitable in N% of the scenarios", kept separate from the
  80%) and the share of staying in the top group. If that share is below 5%, give no percent and say
  "it almost never makes the top 50" (or top 20 / top 100).
  Do not mention calculation assumptions; the site shows them separately.
- veri_guvenilirligi: Where the roof outline comes from, whether the automatic outline was flagged as
  unreliable and not used, and whether existing panels were subtracted.""",
    ("tr", "uygun"): """BAŞLIKLAR (kaydın durumu "uygun": uygunluk modeli panel kurulabilir buldu)
- ozet: Çatının türü, bulunduğu yer, çatı alanı, panel konabilecek net alan, kurulabilir güç ve yıllık üretim.
- sira_nedeni: Kendi grubundaki sırası (varsa) ve genel sırası, ve bu sırayı belirleyen değerler:
  yatırım, NPV, geri ödeme süresi, elektrik fiyatı. Grup dışı binaların yalnızca genel sırası vardır.
- belirsizlik: 10.000 senaryoluk Monte Carlo testinin sonucu, iki cümlede:
  1. cümle: "senaryoların %80'inde NPV X ile Y arasında". Alt uç eksiyse "kötü senaryolarda küçük
     bir zarar ihtimali de var" ekle.
  2. cümle: kârlı çıkan senaryo oranı ("senaryoların %N'inde kârlı", %80 ile karışmayacak biçimde
     ayrı) ve üst sırada kalma oranı. Bu oran %5'in altındaysa yüzde verme, "senaryoların neredeyse
     hiçbirinde ilk 50'ye (ya da ilk 20'ye / ilk 100'e) girmiyor" de.
  Hesap varsayımlarından söz etme; bu not sitede ayrıca gösteriliyor.
- veri_guvenilirligi: Çatı sınırının nereden geldiği, otomatik çıkarım şüpheli bulunup kullanılmadıysa
  bu bilgi, mevcut panel düşüldüyse bu bilgi.""",
    ("en", "uygun_degil"): """FIELDS (the record has status "not suitable": the suitability model found that panels
cannot reasonably be installed, so no economics or ranking was calculated for this roof)
- ozet: Building type, location, roof area and net area for panels, and that the suitability model did
  not find this roof suitable for rooftop solar.
- sira_nedeni: Why it was not found suitable. Use only the reasons in "reasons", in the given order,
  with their values. Do not add other reasons. Say that it is therefore not ranked.
- belirsizlik: How sure the model is: give "suitability_probability" as written in the record and say
  that below 50% counts as not suitable. Do not mention money, NPV or scenarios.
- veri_guvenilirligi: Where the roof outline comes from, whether the automatic outline was flagged as
  unreliable and not used, and whether existing panels were subtracted.""",
    ("tr", "uygun_degil"): """BAŞLIKLAR (kaydın durumu "uygun değil": uygunluk modeli bu çatıya panel kurulmasını uygun
bulmadı; bu yüzden ekonomi hesabı ve sıralama yapılmadı)
- ozet: Çatının türü, bulunduğu yer, çatı alanı ve panel konabilecek net alan, ve uygunluk modelinin
  bu çatıyı çatı GES için uygun bulmadığı.
- sira_nedeni: Neden uygun bulunmadığı. Yalnızca "reasons" içindeki nedenleri, verilen sırayla ve
  değerleriyle kullan. Başka neden ekleme. Bu yüzden sıralamaya alınmadığını söyle.
- belirsizlik: Modelin ne kadar emin olduğu: "suitability_probability" değerini kayıttaki gibi ver ve
  %50'nin altının "uygun değil" sayıldığını söyle. Para, NPV ya da senaryodan söz etme.
- veri_guvenilirligi: Çatı sınırının nereden geldiği, otomatik çıkarım şüpheli bulunup kullanılmadıysa
  bu bilgi, mevcut panel düşüldüyse bu bilgi.""",
}

BILGI_UYGUN = {
    "en": """FACTS
- In the base calculation every suitable roof has a positive NPV; lower-ranked roofs also pay off, only
  less. A loss is possible only for roofs whose likely range has a negative lower end.
- Industrial roofs are ranked in the industrial group and schools/hospitals/university buildings in the
  public group; non-industrial buildings inside the OIZ only have an overall rank.""",
    "tr": """BİLGİ
- Temel hesapta bütün uygun çatıların NPV'si pozitiftir; düşük sıradaki çatılar da kazandırır, yalnızca
  daha az kazandırır. Zarar ihtimali yalnızca olası aralığın alt ucu eksi olan çatılarda vardır.
- Sanayi çatıları sanayi grubunda, okul/hastane/üniversite kamu grubunda sıralanır; OSB içindeki
  sanayi dışı binalar yalnızca genel sırada yer alır.""",
}


def sistem_talimati(dil, durum):
    parcalar = [ORTAK[dil], ALAN_TALIMATI[(dil, durum)]]
    if durum == "uygun":
        parcalar.append(BILGI_UYGUN[dil])
    return "\n\n".join(parcalar)


# =====================================================================
# Ek veri (CSV) ve LLM girdisi
# =====================================================================
def ek_veri_oku():
    """Veritabaninda olmayan iki bilgi: net alan ve SHAP nedenleri."""
    net = {}
    with open(VERI / "uretim" / "cati_uretim.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            net[int(r["cati_id"])] = round(float(r["net_alan_m2"]))
    nedenler = {}
    yol = VERI / "uygunluk" / "uygunluk_nedenleri.csv"
    if yol.exists():
        with open(yol, encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                liste = []
                for k in (1, 2):
                    anahtar, deger = r.get(f"neden_{k}") or "", r.get(f"deger_{k}") or ""
                    if anahtar:
                        d = float(deger) if deger else None
                        if d is not None and d == int(d):
                            d = int(d)
                        liste.append((anahtar, d))
                nedenler[int(r["cati_id"])] = liste
    else:
        print(f"UYARI: {yol} yok; uygun olmayan catilarda neden yazilamaz", file=sys.stderr)
    return net, nedenler


def net_alan(k, net):
    """Kullanilabilir (net) alan: once veritabanindaki kayit, yoksa CSV."""
    if k.get("net_alan_m2") is not None:
        return round(float(k["net_alan_m2"]))
    return net.get(k["cati_id"])


def uygunluk_olasiligi(k, dil):
    """Modelin uygunluk olasiligi, yuzde metni. Esik 0,5: uygun olmayan bir catinin olasiligi
    yuvarlaninca %50 cikiyorsa (or. 0,499) "%50'nin hemen altinda" yazilir; boylece metin
    "%50 verdi, %50'nin alti uygun degil" diye celismez."""
    p = float(k["p_uygun"]) * 100
    if k["durum"] == "uygun_degil" and round(p) >= 50:
        return "just under 50%" if dil == "en" else "%50'nin hemen altında"
    return yuzde(round(p), dil)


def sayi(v):
    """Veritabanindan gelen Decimal/None degerleri sade sayiya cevirir."""
    if v is None:
        return None
    f = float(v)
    return int(f) if f == int(f) else f


def llm_girdisi(k, dil, net, nedenler):
    """LLM'e giden kayit: yalnizca metinde kullanilabilecek, anlami acik ve yuvarlanmis alanlar."""
    cid = k["cati_id"]
    g = {
        "roof_id": cid,
        "status": {"uygun": "suitable", "uygun_degil": "not suitable"}.get(k["durum"], k["durum"]),
        "building_type": TUR_AD[dil][k["tur"]],
        "location": BOLGE_AD[dil][k["bolge_kod"]],
        "institution_name": k["kurum_ad"],
        "roof_area_m2": round(float(k["cati_alan_m2"])),
        "net_area_for_panels_m2": net_alan(k, net),
        "existing_panels": PANEL_AD[dil][k["panel_durumu"]],
        "outline_source": GEOMETRI_AD[dil][k["geometri_kaynagi"]],
        "outline_flagged_unreliable": bool(k["supheli"]),
    }
    if k["durum"] == "uygun":
        g.update({
            "installable_power_kwp": sayi(k["kwp"]),
            "annual_production_kwh": sayi(k["kwh_yil"]),
            "annual_production_low_kwh": sayi(k["kwh_alt"]),
            "annual_production_high_kwh": sayi(k["kwh_ust"]),
            "electricity_price_kurus_per_kwh": sayi(k["tarife_kr_kwh"]),
            "investment_tl": sayi(k["yatirim_tl"]),
            "npv_tl": sayi(k["npv_tl"]),
            "payback_years": sayi(k["geri_odeme_yil"]),
            "npv_80pct_range_low_tl": sayi(k["npv_p10"]),
            "npv_80pct_range_high_tl": sayi(k["npv_p90"]),
            "profitable_scenarios_pct": round(float(k["p_npv_poz"]) * 100),
            "overall_rank": k["sira_npv"],
            "overall_roof_count": k["genel_sayisi"],
        })
        if k["grup"] in GRUP_UST:
            n = GRUP_UST[k["grup"]]
            g.update({"group": GRUP_AD[dil][k["grup"]], "group_rank": k["sira_grup"],
                      "group_roof_count": k["grup_sayisi"],
                      f"stays_in_group_top_{n}_pct": round(float(k["grup_ilk_orani"]) * 100)})
        else:
            g["group"] = "none (only an overall rank)" if dil == "en" else "yok (yalnızca genel sıra)"
            g["stays_in_overall_top_100_pct"] = round(float(k["ilk100_orani"]) * 100)
    elif k["durum"] == "uygun_degil":
        g["suitability_probability"] = uygunluk_olasiligi(k, dil)
        g["reasons"] = [NEDEN_AD[dil][a].format(d=fmt_neden(d, dil)) for a, d in nedenler.get(cid, [])]
    return g


# =====================================================================
# Sayi bicimi (sablonlar icin) ve sayi kontrolu
# =====================================================================
def bicim(x, dil, ondalik=0):
    s = f"{x:,.{ondalik}f}"                       # 1,234.5
    if dil == "tr":
        s = s.replace(",", "_").replace(".", ",").replace("_", ".")   # 1.234,5
    return s


def fmt_neden(d, dil):
    if d is None:
        return ""
    return bicim(d, dil, 0 if d == int(d) else 1)


def para(tl, dil):
    m, b = ("million", "thousand") if dil == "en" else ("milyon", "bin")
    a = abs(tl)
    if a >= 1e6:
        s = f"{bicim(tl / 1e6, dil, 1)} {m} TL"
    elif a >= 1e4:
        s = f"{bicim(round(tl / 1e3), dil)} {b} TL"
    else:
        s = f"{bicim(round(tl), dil)} TL"
    return s


def guc(kwp, dil):
    return f"{bicim(kwp / 1000, dil, 2)} MW" if kwp >= 1000 else f"{bicim(round(kwp), dil)} kWp"


def uretim(kwh, dil):
    m, b = ("million", "thousand") if dil == "en" else ("milyon", "bin")
    if kwh >= 1e6:
        return f"{bicim(kwh / 1e6, dil, 2)} {m} kWh"
    if kwh >= 1e4:
        return f"{bicim(round(kwh / 1e3), dil)} {b} kWh"
    return f"{bicim(round(kwh), dil)} kWh"


def yuzde(p, dil):
    return f"{p}%" if dil == "en" else f"%{p}"


# eksi isareti yalniz bosluktan sonra gelirse sayilir; "12,3–69,0" gibi araliktaki tire eksi sayilmaz
SAYI = {
    "tr": re.compile(r"(?<![\w])([-−]?)(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?"),
    "en": re.compile(r"(?<![\w])([-−]?)(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?"),
}
EKSI_YAZIYLA = {"tr": r"(?i)\beksi\s+(?=\d)", "en": r"(?i)\bminus\s+(?=\d)"}
BIN_AYRACI = {"tr": ".", "en": ","}


def metindeki_sayilar(metin, dil):
    """TR '60,1' -> 60.1, '24.085' -> 24085; EN '60.1' -> 60.1, '24,085' -> 24085; '-1,2' / 'eksi 1,2' -> -1.2."""
    metin = re.sub(EKSI_YAZIYLA[dil], "-", metin)
    out = []
    for isaret, tam, ondalik in SAYI[dil].findall(metin):
        v = float(tam.replace(BIN_AYRACI[dil], "") + ("." + ondalik if ondalik else ""))
        out.append((-v if isaret else v, len(ondalik)))
    return out


def izinli_degerler(girdi, dil):
    """Kayittaki her sayisal degerin metinde yazilabilecegi bicimler (birim donusumleri dahil)."""
    ham = []
    for v in girdi.values():
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            ham.append(v)
        elif isinstance(v, str):                      # kurum adi, neden metinleri vb. icindeki sayilar
            ham += [x for x, _ in metindeki_sayilar(v, dil)]
        elif isinstance(v, list):
            for s in v:
                ham += [x for x, _ in metindeki_sayilar(str(s), dil)]
    izin = set()
    for v in ham:
        for bolen in (1, 1e3, 1e6, 1e9):
            izin.add(v / bolen)
    # talimattaki sabitler: senaryo sayisi, %80 aralik, %50 esik, ust sira esikleri, %5 alt sinir
    izin.update([10000, 10, 80, 100, 50, 20, 5, 1])
    return izin


def tutarsiz_sayilar(metin, izin, dil):
    sorunlu = []
    for v, basamak in metindeki_sayilar(metin, dil):
        tol = 0.5 * 10 ** (-basamak) + 1e-9  # yazilan basamak kadar yuvarlama payi
        if not any(abs(v - i) <= tol or (i and abs(v - i) / abs(i) < 0.006) for i in izin):
            sorunlu.append(v)
    return sorunlu


def kontrol(cevap, girdi, dil):
    """Bos alan ya da kayitta olmayan sayi varsa {alan: sorun} dondurur; temizse {}."""
    izin = izinli_degerler(girdi, dil)
    sorun = {}
    for alan in ALANLAR:
        metin = (cevap.get(alan) or "").strip()
        if not metin:
            sorun[alan] = "bos"
            continue
        s = tutarsiz_sayilar(metin, izin, dil)
        if s:
            sorun[alan] = s
    return sorun


# =====================================================================
# Sablon metinler (LLM'siz, her zaman dogru sayili)
# =====================================================================
def _ad(k, dil):
    tur = TUR_AD[dil][k["tur"]]
    if k["kurum_ad"]:
        return f"{k['kurum_ad']} ({tur})"
    return f"This {tur}" if dil == "en" else f"Bu {tur}"


def _veri(k, dil):
    kaynak = GEOMETRI_AD[dil][k["geometri_kaynagi"]]
    if dil == "en":
        s = f"The roof outline was {kaynak}."
        if k["supheli"]:
            s += " The automatic outline was flagged as unreliable, so it was not used."
        if k["panel_durumu"] == "kismi_panel_dusuldu":
            s += " Part of the roof already has panels; that part was left out."
    else:
        s = f"Çatı sınırı {kaynak}."
        if k["supheli"]:
            s += " Otomatik çıkarım güvenilir bulunmadığı için kullanılmadı."
        if k["panel_durumu"] == "kismi_panel_dusuldu":
            s += " Çatının bir kısmında mevcut panel var; o kısım düşüldü."
    return s


def sablon(k, dil, net, nedenler):
    """Her durum icin dort alanli, sayilari kayittan dogrudan alinan metin."""
    d, ad, yer = k["durum"], _ad(k, dil), BOLGE_YER[dil][k["bolge_kod"]]
    alan = bicim(round(float(k["cati_alan_m2"])), dil)
    netm = net_alan(k, net)
    net_s = bicim(netm, dil) if netm is not None else None
    en = dil == "en"

    if d == "cati_degil":
        return {
            "ozet": ("Manual checking showed that this record is not a building roof."
                     if en else "Elle kontrolde bu kaydın bir bina çatısı olmadığı görüldü."),
            "sira_nedeni": ("It is not a roof, so it is not ranked and no economics were calculated."
                            if en else "Çatı olmadığı için sıralamaya alınmadı ve ekonomi hesabı yapılmadı."),
            "belirsizlik": ("No scenario analysis was done for this record."
                            if en else "Bu kayıt için senaryo analizi yapılmadı."),
            "veri_guvenilirligi": ("The record came from the building list; manual checking removed it."
                                   if en else "Kayıt bina listesinden geldi; elle kontrolde çıkarıldı."),
        }
    if d == "mevcut_ges":
        return {
            "ozet": (f"{ad} is {yer}. Roof area: {alan} m²; the whole roof is already covered by solar panels."
                     if en else f"{ad} {yer}. Çatı alanı {alan} m²; çatının tamamı mevcut güneş panelleriyle kaplı."),
            "sira_nedeni": ("There is no room left for new panels, so it is not ranked."
                            if en else "Yeni panel için yer kalmadığından sıralamaya alınmadı."),
            "belirsizlik": ("No economics or scenario analysis was done for this roof."
                            if en else "Bu çatı için ekonomi hesabı ve senaryo analizi yapılmadı."),
            "veri_guvenilirligi": _veri(k, dil),
        }
    if d == "uygun_degil":
        p = uygunluk_olasiligi(k, dil)
        liste = [NEDEN_AD[dil][a].format(d=fmt_neden(v, dil)) for a, v in nedenler.get(k["cati_id"], [])]
        if en:
            ozet = f"{ad} is {yer}. Roof area: {alan} m²"
            ozet += f", net area for panels: {net_s} m²." if net_s else "."
            ozet += " The suitability model did not find this roof suitable for rooftop solar."
            neden = ("The features that most affected the decision: " + "; ".join(liste) + "."
                     if liste else "The model's decision is based on the shape and size of the roof.")
            neden += " It is therefore not ranked."
            bel = f"The model gave this roof a suitability probability of {p}; below 50% counts as not suitable."
        else:
            ozet = f"{ad} {yer}. Çatı alanı {alan} m²"
            ozet += f", panel konabilecek net alan {net_s} m²." if net_s else "."
            ozet += " Uygunluk modeli bu çatıyı çatı GES için uygun bulmadı."
            neden = ("Kararı en çok etkileyen özellikler: " + "; ".join(liste) + "."
                     if liste else "Modelin kararı çatının biçimine ve büyüklüğüne dayanıyor.")
            neden += " Bu yüzden sıralamaya alınmadı."
            bel = f"Model bu çatıya {p} uygunluk olasılığı verdi; %50'nin altı uygun değil sayılıyor."
        return {"ozet": ozet, "sira_nedeni": neden, "belirsizlik": bel, "veri_guvenilirligi": _veri(k, dil)}

    # uygun
    kwp, kwh = float(k["kwp"]), float(k["kwh_yil"])
    yat, npv, p10, p90 = (float(k[x]) for x in ("yatirim_tl", "npv_tl", "npv_p10", "npv_p90"))
    tarife = bicim(float(k["tarife_kr_kwh"]), dil, 1)
    karli = round(float(k["p_npv_poz"]) * 100)
    geri = k["geri_odeme_yil"]
    grupta = k["grup"] in GRUP_UST
    if grupta:
        ust = GRUP_UST[k["grup"]]
        oran = round(float(k["grup_ilk_orani"]) * 100)
    else:
        ust, oran = 100, round(float(k["ilk100_orani"]) * 100)
    if en:
        ozet = f"{ad} is {yer}. Roof area: {alan} m²"
        ozet += f", net area for panels: {net_s} m²." if net_s else "."
        ozet += f" Installable power is {guc(kwp, dil)} and annual production about {uretim(kwh, dil)}."
        if grupta:
            sira = (f"It ranks {k['sira_grup']} of {k['grup_sayisi']} in the {GRUP_AD[dil][k['grup']]} group "
                    f"and {k['sira_npv']} of {k['genel_sayisi']} overall.")
        else:
            sira = (f"It is outside the groups, so it has only an overall rank: "
                    f"{k['sira_npv']} of {k['genel_sayisi']}.")
        sira += f" Investment {para(yat, dil)}, NPV (net present value) {para(npv, dil)}"
        sira += f", payback period {bicim(round(float(geri)), dil)} years" if geri is not None else ""
        sira += f", electricity price {tarife} kuruş/kWh."
        bel = f"In 80% of the 10,000 scenarios, NPV is between {para(p10, dil)} and {para(p90, dil)}"
        bel += "; there is also a small chance of a loss in bad scenarios." if p10 < 0 else "."
        bel += f" It is profitable in {yuzde(karli, dil)} of the scenarios"
        bel += (f" and stays in the top {ust} in {yuzde(oran, dil)} of them." if oran >= 5
                else f", but it almost never makes the top {ust}.")
    else:
        ozet = f"{ad} {yer}. Çatı alanı {alan} m²"
        ozet += f", panel konabilecek net alan {net_s} m²." if net_s else "."
        ozet += f" Kurulabilir güç {guc(kwp, dil)}, yıllık üretim yaklaşık {uretim(kwh, dil)}."
        if grupta:
            sira = (f"{GRUP_AD[dil][k['grup']].capitalize()} grubundaki {k['grup_sayisi']} çatı arasında "
                    f"{k['sira_grup']}. sırada, genel sırası {k['genel_sayisi']} çatı arasında {k['sira_npv']}.")
        else:
            sira = (f"Grup dışında olduğu için yalnızca genel sırası var: "
                    f"{k['genel_sayisi']} çatı arasında {k['sira_npv']}.")
        sira += f" Yatırım {para(yat, dil)}, NPV (net bugünkü değer) {para(npv, dil)}"
        sira += f", geri ödeme süresi {bicim(round(float(geri)), dil)} yıl" if geri is not None else ""
        sira += f", elektrik fiyatı {tarife} kuruş/kWh."
        bel = f"10.000 senaryonun %80'inde NPV {para(p10, dil)} ile {para(p90, dil)} arasında"
        bel += "; kötü senaryolarda küçük bir zarar ihtimali de var." if p10 < 0 else "."
        bel += f" Kârlı çıkan senaryo oranı {yuzde(karli, dil)}"
        bel += (f", ilk {ust} içinde kalma oranı {yuzde(oran, dil)}." if oran >= 5
                else f"; senaryoların neredeyse hiçbirinde ilk {ust} içine girmiyor.")
    return {"ozet": ozet, "sira_nedeni": sira, "belirsizlik": bel, "veri_guvenilirligi": _veri(k, dil)}


# =====================================================================
# LLM cagrisi (servis degisirse yalniz burasi degisir)
# =====================================================================
class AyarHatasi(Exception):
    """Istek hic kabul edilmiyor (yanlis anahtar, kredi bitti, model adi/parametre hatasi).
    Sablona dusup tum catilari sablonla doldurmak yerine calisma durdurulur."""


def claude(istemci, sistem, girdi):
    """Kaydi dort alanli JSON aciklamaya cevirir. Gecici hatada RuntimeError, ayar hatasinda AyarHatasi."""
    import anthropic
    mesaj = [{"role": "user", "content": "Roof record:\n" + json.dumps(girdi, ensure_ascii=False, indent=1)}]
    try:
        cevap = istemci.messages.create(
            model=MODEL, max_tokens=1500, temperature=0.2, system=sistem, messages=mesaj,
            extra_body={"output_config": {"format": {"type": "json_schema", "schema": SEMA}}},
        )
    except anthropic.APIStatusError as e:
        if e.status_code in (400, 401, 403, 404):
            raise AyarHatasi(f"Claude {e.status_code}: {str(e.message)[:300]}")
        raise RuntimeError(f"Claude {e.status_code}: {str(e.message)[:200]}")
    except anthropic.APIConnectionError:
        raise RuntimeError("Claude servisine ulasilamadi")
    if cevap.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"Claude cevabi tamamlanmadi: {cevap.stop_reason}")
    metin = next((b.text for b in cevap.content if b.type == "text"), "")
    bas, son = metin.find("{"), metin.rfind("}")
    if bas < 0:
        raise RuntimeError("Claude JSON dondurmedi")
    return json.loads(metin[bas:son + 1])


def bir_dil(istemci, k, dil, net, nedenler, sadece_sablon):
    """Bir cati ve bir dil icin metni uretir. (metin, model, sorun_raporu, girdi) dondurur."""
    if sadece_sablon or k["durum"] not in LLM_DURUMLARI:
        g = llm_girdisi(k, dil, net, nedenler)
        return sablon(k, dil, net, nedenler), "sablon", None, g
    girdi = llm_girdisi(k, dil, net, nedenler)
    sistem = sistem_talimati(dil, k["durum"])
    son_sorun = None
    for _ in range(DENEME_SAYISI):
        try:
            cevap = claude(istemci, sistem, girdi)
        except (RuntimeError, json.JSONDecodeError) as e:
            son_sorun = {"hata": str(e)}
            continue
        sorun = kontrol(cevap, girdi, dil)
        if not sorun:
            return {a: cevap[a].strip() for a in ALANLAR}, MODEL, None, girdi
        son_sorun = {"uyusmayan": sorun, "cevap": cevap}
    return sablon(k, dil, net, nedenler), "sablon", son_sorun, girdi


# =====================================================================
# Veritabani
# =====================================================================
def ayar(ad, zorunlu=True):
    for satir in (KOK.parent / "web" / ".env").read_text(encoding="utf-8").splitlines():
        if satir.startswith(ad + "=") and satir.split("=", 1)[1].strip():
            return satir.split("=", 1)[1].strip()
    if zorunlu:
        sys.exit(f".env dosyasinda {ad} yok")
    return None


KAYIT_SQL = """
    SELECT v.*, (SELECT count(*) FROM v_cati x WHERE x.grup = v.grup AND x.sira_grup IS NOT NULL) AS grup_sayisi,
           (SELECT count(*) FROM v_cati x WHERE x.sira_npv IS NOT NULL) AS genel_sayisi
    FROM v_cati v {filtre}
    ORDER BY v.cati_id"""


def kayitlari_oku(db, idler):
    import psycopg
    with psycopg.connect(db) as c, c.cursor(row_factory=psycopg.rows.dict_row) as cur:
        if idler:
            cur.execute(KAYIT_SQL.format(filtre="WHERE v.cati_id = ANY(%s)"), (idler,))
        else:
            cur.execute(KAYIT_SQL.format(filtre=""))
        return cur.fetchall()


def var_olanlar_db(db):
    import psycopg
    with psycopg.connect(db) as c:
        return {(r[0], r[1], r[2]) for r in c.execute("SELECT cati_id, tarama_id, dil FROM cati_aciklama")}


def v_cati_yenile(conn):
    """v_cati hazir kopyasini yeniler (aciklama_var alani yorumlara bakar). Eski kurulumda (duz gorunum) bir sey yapmaz."""
    if conn.execute("SELECT 1 FROM pg_matviews WHERE schemaname = 'public' AND matviewname = 'v_cati'").fetchone():
        conn.execute("REFRESH MATERIALIZED VIEW v_cati")
        conn.commit()


def yaz_db(conn, s):
    conn.execute("""
        INSERT INTO cati_aciklama (cati_id, tarama_id, dil, ozet, sira_nedeni, belirsizlik, veri_guvenilirligi,
                                   sayilar_tutarli, model)
        VALUES (%(cati_id)s, %(tarama_id)s, %(dil)s, %(ozet)s, %(sira_nedeni)s, %(belirsizlik)s,
                %(veri_guvenilirligi)s, true, %(model)s)
        ON CONFLICT (cati_id, tarama_id, dil) DO UPDATE SET
          ozet = EXCLUDED.ozet, sira_nedeni = EXCLUDED.sira_nedeni, belirsizlik = EXCLUDED.belirsizlik,
          veri_guvenilirligi = EXCLUDED.veri_guvenilirligi, sayilar_tutarli = true,
          model = EXCLUDED.model, olusturma = now()""", s)
    conn.commit()


# =====================================================================
# Ana akis
# =====================================================================
def calistir(kayitlar, diller, istemci, kaydet, var_olanlar=frozenset(), sadece_sablon=False,
             rapor_yolu=None, bekle=0.0):
    """Her cati ve dil icin metni uretir, hemen kaydet() ile yazar. Ozet sayilari dondurur."""
    net, nedenler = ek_veri_oku()
    sayac = {"llm": 0, "sablon_durum": 0, "sablon_yedek": 0, "atlandi": 0}
    rapor = open(rapor_yolu, "a", encoding="utf-8") if rapor_yolu else None
    try:
        for i, k in enumerate(kayitlar, 1):
            for dil in diller:
                if (k["cati_id"], k["tarama_id"], dil) in var_olanlar:
                    sayac["atlandi"] += 1
                    continue
                metin, model, sorun, girdi = bir_dil(istemci, k, dil, net, nedenler, sadece_sablon)
                if model != "sablon":
                    sayac["llm"] += 1
                elif sorun is None:
                    sayac["sablon_durum"] += 1
                else:
                    sayac["sablon_yedek"] += 1
                kaydet({**metin, "cati_id": k["cati_id"], "tarama_id": k["tarama_id"], "dil": dil,
                        "model": model, "durum": k["durum"]})
                if rapor:
                    rapor.write(json.dumps({"cati_id": k["cati_id"], "dil": dil, "durum": k["durum"],
                                            "model": model, "girdi": girdi, "metin": metin, "sorun": sorun},
                                           ensure_ascii=False, default=str) + "\n")
                    rapor.flush()
                durum = "sablon (yedek)" if sorun else model
                print(f"[{i}/{len(kayitlar)}] cati {k['cati_id']} {dil} {k['durum']}: {durum}", file=sys.stderr)
                if model != "sablon" and bekle:
                    time.sleep(bekle)
    finally:
        if rapor:
            rapor.close()
    return sayac


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--deneme", action="store_true", help="10 deneme catisi")
    g.add_argument("--cati", type=int, nargs="+")
    g.add_argument("--hepsi", action="store_true")
    ap.add_argument("--dil", choices=DILLER, help="tek dil (varsayilan: ikisi de)")
    ap.add_argument("--eksikler", action="store_true", help="veritabaninda zaten olanlari atla")
    ap.add_argument("--kuru", action="store_true", help="veritabanina yazma, aciklama_kuru.jsonl dosyasina yaz")
    ap.add_argument("--sablon", action="store_true", help="LLM kullanma, yalniz sablon (anahtar gerekmez)")
    ap.add_argument("--bekle", type=float, default=0.3, help="LLM istekleri arasi saniye")
    a = ap.parse_args()

    db = ayar("DATABASE_URL")
    istemci = None
    if not a.sablon:
        import anthropic
        istemci = anthropic.Anthropic(api_key=ayar("ANTHROPIC_API_KEY"), max_retries=5, timeout=120)
    idler = DENEME_CATILARI if a.deneme else a.cati
    kayitlar = kayitlari_oku(db, idler)
    diller = (a.dil,) if a.dil else DILLER
    print(f"{len(kayitlar)} cati, diller {diller}, model {'sablon' if a.sablon else MODEL}", file=sys.stderr)

    var_olanlar = var_olanlar_db(db) if a.eksikler and not a.kuru else frozenset()
    if a.kuru:
        cikti = open(KOK / "aciklama_kuru.jsonl", "w", encoding="utf-8")
        def kaydet(s):
            cikti.write(json.dumps(s, ensure_ascii=False) + "\n")
            cikti.flush()
    else:
        import psycopg
        conn = psycopg.connect(db)
        def kaydet(s):
            yaz_db(conn, s)

    try:
        sayac = calistir(kayitlar, diller, istemci, kaydet, var_olanlar, a.sablon,
                         rapor_yolu=KOK / "aciklama_rapor.jsonl", bekle=a.bekle)
    finally:  # yarida kesilse de yazilanlar v_cati'ye yansisin
        if not a.kuru:
            v_cati_yenile(conn)
    (cikti if a.kuru else conn).close()
    print(f"bitti: LLM {sayac['llm']}, sablon (durum geregi) {sayac['sablon_durum']}, "
          f"sablon (LLM basarisiz) {sayac['sablon_yedek']}, atlandi {sayac['atlandi']}", file=sys.stderr)


if __name__ == "__main__":
    main()
