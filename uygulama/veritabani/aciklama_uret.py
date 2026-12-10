"""Her catinin sonuclarini Claude ile sade bir aciklamaya cevirir (Ingilizce ve Turkce) ve cati_aciklama tablosuna yazar.

LLM yeni hesap yapmaz ve karar vermez; yalnizca v_cati'deki kaydi karar vericiye kisa, sade bir metne cevirir.
Metin teknik ayrinti yerine kararla ilgili olani one cikarir: uygun mu, ekonomik potansiyeli ne, ne kadar riskli;
uygun degilse neden.
- Uygun catilar (durum = uygun): ozet (degerlendirme ve sira), sira_nedeni (ekonomik potansiyel),
  belirsizlik (risk: senaryo araligi ve karlilik).
- Uygun olmayan catilar (durum = uygun_degil): ozet (karar), sira_nedeni (neden uygun degil: SHAP nedenleri,
  uygunluk_nedenleri.csv), belirsizlik (modelin uygunluk olasiligi). Ekonomi ve sira yok.
- veri_guvenilirligi bos yazilir: cati sininin nasil cizildigi kartta gosterilmiyor (ekip karari, 2 Aralik).
  Sutun veritabaninda zorunlu oldugu icin bos metin. Bu bilgi v_cati.geometri_kaynagi'nda; asistan sorulursa getirir.
- Tam dolu GES (mevcut_ges) ve cati olmayan kayitlar (cati_degil): LLM'e gitmez, sablon metin.
Model: Claude Haiku 5.5, effort medium (temperature gonderilmez; Haiku 5.5 varsayilan disi degeri reddeder).
Her cagrinin token kullanimi aciklama_rapor.jsonl'a yazilir; sonunda maliyet ve tum catilar icin tahmin yazilir.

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
# 7 uygun (sanayi 1., universite, okul, sanayi disi, orta ve son siralar) + 3 uygun olmayan (farkli nedenler)
DENEME_CATILARI = [47, 1493, 1415, 1230, 816, 988, 871, 17, 1469, 20]
ALANLAR = ["ozet", "sira_nedeni", "belirsizlik", "veri_guvenilirligi"]   # veritabanindaki dort baslik
LLM_ALANLARI = ["ozet", "sira_nedeni", "belirsizlik"]                     # LLM'in yazdigi; veri_guvenilirligi bos
SEMA = {
    "type": "object",
    "properties": {k: {"type": "string"} for k in LLM_ALANLARI},
    "required": LLM_ALANLARI,
    "additionalProperties": False,
}
# Claude Haiku 5.5 fiyati (USD / 1 milyon token; 100 bin token'a kadar istem)
FIYAT_GIRIS, FIYAT_CIKIS = 0.10, 0.50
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
    "en": """You write the short commentary of one roof in the ÇatıGüneş decision support system, for a
decision maker (municipality, OIZ management, investor) choosing which roofs in İzmir to put solar panels
on first. They have no technical background and read many roofs, so be brief and focus on the decision.

RULES
1. Use only the values in the record. Do not calculate, estimate or add anything that is not in it.
2. Every number must be a rounded value from the record. Never compute a new number (difference, ratio, sum).
3. Each field: one or two short sentences, at most 30 words. Lead with what matters for the decision.
4. No technical details: do not mention models, algorithms, Monte Carlo, SHAP, coordinates, outlines,
   electricity tariffs or calculation assumptions. Explain NPV once as "net present value".
5. State the values; do not advise ("you should invest"), do not exaggerate, no cause-and-effect claims
   that are not in the record.
6. Numbers: money 1 million TL and above as "60.1 million TL", 10 thousand to 1 million as "852 thousand TL",
   below as a whole number with a thousands comma ("4,638 TL"); negatives with a minus sign. Power: "2.52 MW" from 1,000 kWp, else "394 kWp".
   Production: "3.72 million kWh", "582 thousand kWh". Percent: "98%".
7. English only. Keep place and institution names as they are.
8. Do not start a field with its heading ("Assessment:", "Why not suitable:"); the site shows the headings.
9. Do not qualify the decision or a probability with words like "clearly", "strongly" or "definitely".
10. At most two sentences per field. Do not repeat a value or add filler sentences.
11. Mention a possible loss only when the lower end of the 80% range is negative; otherwise say nothing about loss.
12. Stay with the record: do not explain what a value means or causes (no "which limits panel placement",
    no "close to the threshold"). Write the area unit as m².
13. The overall rank is among the roofs of this study area, not all of İzmir: never write "across İzmir" or
    "in all of İzmir".
14. Write complete, natural sentences; give every share of scenarios as a percent or with the fixed phrase
    in the field instructions (never "the share is high").""",
    "tr": """ÇatıGüneş karar destek sisteminde tek bir çatının kısa yorumunu yazıyorsun. Okuyan, İzmir'de önce
hangi çatılara güneş paneli kurulacağına karar veren biri (belediye, OSB yönetimi, yatırımcı). Teknik bilgisi
yok ve çok sayıda çatıya bakıyor; bu yüzden kısa yaz ve karara odaklan.

KURALLAR
1. Yalnızca kayıttaki değerleri kullan. Yeni hesap yapma, tahmin yürütme, kayıtta olmayan bilgi ekleme.
2. Her sayı kayıttaki bir değerin yuvarlanmış hali olmalı. Fark, oran, toplam gibi yeni sayı üretme.
3. Her başlık bir ya da iki kısa cümle, en fazla 30 kelime. Karar için önemli olanla başla.
4. Teknik ayrıntı yazma: model, algoritma, Monte Carlo, SHAP, koordinat, çatı sınırı, elektrik tarifesi ya da
   hesap varsayımlarından söz etme. NPV'yi bir kez "net bugünkü değer" diye açıkla.
5. Değerleri söyle; tavsiye verme ("yatırım yapılmalı" deme), abartma, kayıtta olmayan neden-sonuç kurma.
6. Sayılar: 1 milyon TL ve üstü "60,1 milyon TL", 10 bin ile 1 milyon arası "852 bin TL", altı tam sayı;
   binlik ayraçla ("4.638 TL"); eksi değerler eksi işaretiyle. Güç: 1.000 kWp'den itibaren "2,52 MW", altı "394 kWp". Üretim: "3,72 milyon kWh",
   "582 bin kWh". Yüzde: "%98".
7. Sade, günlük Türkçe ("yer almaktadır" değil "yer alıyor"). Yer ve kurum adlarını olduğu gibi bırak.
8. Başlığın adını metne yazma ("Değerlendirme:", "Karar:", "Neden uygun değil:" gibi); site başlıkları ayrıca gösteriyor.
9. Kararı ya da olasılığı "açıkça", "kesinlikle", "güçlü biçimde" gibi sözlerle niteleme.
10. Her başlıkta en fazla iki cümle. Bir değeri tekrar etme, dolgu cümle ("bu kapsamda değerlendirildi" gibi) ekleme.
11. Zarar ihtimalinden yalnızca %80 aralığının alt ucu eksiyse söz et; değilse zarar hakkında bir şey yazma.
12. Kayda bağlı kal: bir değerin ne anlama geldiğini ya da neye yol açtığını açıklama ("panel yerleşimini
    sınırlıyor", "eşiğe yakın" gibi ekler yazma). Alan birimini m² yaz.
13. Genel sıra bu çalışma alanındaki çatılar arasındadır, İzmir'in tamamı değil: "İzmir genelinde", "İzmir'in
    tamamında" gibi yazma.
14. Cümleler tam ve doğal olsun. Senaryo oranlarını yüzdeyle ya da başlık talimatındaki kalıpla ver; "oranı yüksek",
    "kalma oranı neredeyse hiç" gibi yüzdesiz ya da yarım ifadeler yazma.""",
}

ALAN_TALIMATI = {
    ("en", "uygun"): """FIELDS (status: suitable for rooftop solar)
- ozet: The verdict: suitable for panels, and its rank (in its group and overall; buildings outside the
  groups have only an overall rank).
- sira_nedeni: Economic potential: investment, NPV (net present value over 25 years), payback period, and
  annual production with installable power.
- belirsizlik: Risk in plain words: "In 80% of the scenarios NPV is between X and Y"; if
  "loss_possible_in_80pct_range" is true add "a small loss is possible", if false do not mention loss at all. Then the share of profitable scenarios, and the share of staying in
  the top group written in full: "it stays in its group's top 50 in 23% of scenarios" (if below 5%, give no
  percent and use only: "it almost never makes the top 50 / 20 / 100").""",
    ("tr", "uygun"): """BAŞLIKLAR (durum: çatı GES için uygun)
- ozet: Çatının panel kurulumuna uygun olduğu ve sırası (kendi grubunda ve genelde; grup dışı binaların
  yalnız genel sırası var).
- sira_nedeni: Yatırım, NPV (25 yıllık net bugünkü değer), geri ödeme süresi, kurulabilir güç ve yıllık üretim.
- belirsizlik: "Senaryoların %80'inde NPV X ile Y arasında"; "loss_possible_in_80pct_range" true ise "küçük bir
  zarar ihtimali var" ekle, false ise zarardan hiç söz etme. Ardından kârlı senaryo oranı yüzdeyle ("%91'i kârlı")
  ve gruptaki ilk N çatı içinde kalma oranı yüzdeyle. Bu oran %5'in altındaysa yüzde verme ve "oran" sözcüğünü
  kullanma, yalnız şu kalıbı yaz: "ilk 50'ye neredeyse hiç girmiyor" (20'ye / 100'e).""",
    ("en", "uygun_degil"): """FIELDS (status: NOT suitable; no economics or ranking were calculated)
- ozet: One sentence: not suitable for rooftop solar, so it is not ranked and its return was not calculated.
- sira_nedeni: Why not suitable: only the items in "reasons", in the given order, with their values, in plain
  words. Do not add other reasons and do not explain their effect.
- belirsizlik: Exactly two facts and nothing else: the "suitability_probability" as written, and that below 50%
  counts as not suitable.""",
    ("tr", "uygun_degil"): """BAŞLIKLAR (durum: çatı GES için UYGUN DEĞİL; ekonomi ve sıra hesaplanmadı)
- ozet: Tek cümle: çatının GES için uygun olmadığı, bu yüzden sıralamaya alınmadığı ve getirisinin
  hesaplanmadığı.
- sira_nedeni: Yalnızca "reasons" içindeki maddeler, verilen sırayla ve değerleriyle, sade dille. Başka neden ekleme,
  etkilerini açıklama.
- belirsizlik: Yalnızca iki bilgi, başka bir şey değil: "suitability_probability" değeri kayıttaki gibi ve %50'nin
  altının uygun değil sayıldığı.""",
}

BILGI_UYGUN = {
    "en": """FACTS
- Every suitable roof has a positive NPV in the base calculation; lower-ranked roofs also pay off, only less.
- Industrial roofs are ranked in the industrial group, schools/hospitals/university buildings in the public
  group; non-industrial buildings in the OIZ have only an overall rank.""",
    "tr": """BİLGİ
- Temel hesapta bütün uygun çatıların NPV'si pozitif; düşük sıradaki çatılar da kazandırır, yalnızca daha az.
- Sanayi çatıları sanayi grubunda, okul/hastane/üniversite kamu grubunda sıralanır; OSB içindeki sanayi dışı
  binaların yalnızca genel sırası var.""",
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
    """LLM'e giden kayit: yalnizca metinde kullanilabilecek, karar icin gerekli ve yuvarlanmis alanlar.
    Teknik alanlar (cati siniri kaynagi, tarife, koordinat) gonderilmez; veri satiri sablondan gelir."""
    cid = k["cati_id"]
    g = {
        "roof_id": cid,
        "status": {"uygun": "suitable", "uygun_degil": "not suitable"}.get(k["durum"], k["durum"]),
        "building_type": TUR_AD[dil][k["tur"]],
        "location": BOLGE_AD[dil][k["bolge_kod"]],
        "institution_name": k["kurum_ad"],
    }
    if k["durum"] == "uygun":
        g.update({
            "installable_power_kwp": sayi(k["kwp"]),
            "annual_production_kwh": sayi(k["kwh_yil"]),
            "investment_tl": sayi(k["yatirim_tl"]),
            "npv_tl": sayi(k["npv_tl"]),
            "npv_years": 25,
            "payback_years": sayi(k["geri_odeme_yil"]),
            "npv_80pct_range_low_tl": sayi(k["npv_p10"]),
            "npv_80pct_range_high_tl": sayi(k["npv_p90"]),
            "loss_possible_in_80pct_range": float(k["npv_p10"]) < 0,
            "profitable_scenarios_pct": round(float(k["p_npv_poz"]) * 100),
            "overall_rank": k["sira_npv"],
            "overall_roof_count": k["genel_sayisi"],
        })
        if k["grup"] in GRUP_UST:
            n = GRUP_UST[k["grup"]]
            g.update({"group": GRUP_AD[dil][k["grup"]], "group_rank": k["sira_grup"],
                      "group_roof_count": k["grup_sayisi"],
                      f"share_of_scenarios_staying_among_top_{n}_roofs_of_group_pct": round(float(k["grup_ilk_orani"]) * 100)})
        else:
            g["group"] = "none (only an overall rank)" if dil == "en" else "yok (yalnızca genel sıra)"
            g["share_of_scenarios_staying_among_top_100_roofs_overall_pct"] = round(float(k["ilk100_orani"]) * 100)
    elif k["durum"] == "uygun_degil":
        g["roof_area_m2"] = round(float(k["cati_alan_m2"]))
        g["usable_area_m2"] = net_alan(k, net)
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
    izin.update([10000, 10, 80, 100, 50, 20, 5, 1, 25])
    return izin


def tutarsiz_sayilar(metin, izin, dil):
    sorunlu = []
    for v, basamak in metindeki_sayilar(metin, dil):
        tol = 0.5 * 10 ** (-basamak) + 1e-9  # yazilan basamak kadar yuvarlama payi
        # yalniz dogru yuvarlama kabul edilir: yazilan basamakta en fazla yarim birim fark (247,6 bin -> 248, 247 degil)
        if not any(abs(v - i) <= tol for i in izin):
            sorunlu.append(v)
    return sorunlu


BASLIK_ONEKI = re.compile(r"^\s*(Değerlendirme|Karar|Ekonomik potansiyel|Sade dille risk|Risk|Neden uygun değil|"
                          r"Assessment|Verdict|Economic potential|Why not suitable)\s*:\s*", re.I)


def temizle(metin):
    """LLM metnin basina baslik adini yazdiysa ("Karar: ...") siler; site basliklari ayrica gosteriyor."""
    m = BASLIK_ONEKI.sub("", metin.strip(), count=1)
    return m[:1].upper() + m[1:] if m else m


# Sayi kontrolunun yakalayamadigi anlam hatalari (10 catilik denemede goruldu):
# kayitta olmayan nitelemeler ve %80 araliginin alt ucu pozitifken "zarar" demek.
NITELEME = {"tr": re.compile(r"(?i)\b(açıkça|açık bir|net bir şekilde|kesinlikle|kesin olarak|şüphesiz|güçlü biçimde)\b"),
            "en": re.compile(r"(?i)\b(clearly|definitely|certainly|strongly|undoubtedly|is clear)\b")}
ZARAR = {"tr": re.compile(r"(?i)zarar"), "en": re.compile(r"(?i)\bloss")}
# kayitta olmayan etki/yorum ekleri (10 catilik denemede uygun olmayan catilarda goruldu) ve yanlis birim
EK_YORUM = {"tr": re.compile(r"(?i)(sınırlı|sınırlıyor|zorlaştır|eşiğ|sınırda|elendi|dışarıda kal|öne çık|dikkat çek|"
                             r"önemli|en iyi|cazip|avantaj|\bm2\b)"),
            "en": re.compile(r"(?i)(\blimit|difficult|threshold|borderline|ruled out|set aside|stands? out|notabl|"
                             r"worth noting|attractive|advantage|excellent|\bm2\b)")}


# Ekip kontrolunde (Yigit, 2026-12-08) gorulen ifade hatalari: yanlis kapsam ("Izmir genelinde 848 cati"),
# yarim ya da ters okunabilen "kalma orani neredeyse hic (degil)", yuzdesiz "orani yuksek", binlik ayraci olmayan sayi.
IFADE = {"tr": [(re.compile(r"(?i)İzmir\w*\s+(genel\w*|çapında|bütün\w*|tamam\w*)"), "kapsam: İzmir geneli"),
                (re.compile(r"(?i)\boran\w*\s+neredeyse\s+hiç(?!\s+yok\b)"), "yarım ifade: oranı neredeyse hiç"),
                (re.compile(r"(?i)neredeyse\s+hiç\s+değil"), "ters okunabilir: neredeyse hiç değil"),
                (re.compile(r"(?i)\boran\w*\s+(çok\s+)?(yüksek|düşük|fazla|az)\b(?![^.;]*%)"), "yüzdesiz oran"),
                (re.compile(r"(?i)neredeyse\s+hiç\b.*neredeyse\s+hiç\b"), "tekrar: neredeyse hiç iki kez"),
                (re.compile(r"(?i)\b\w+(ın|in|un|ün)\s+ilk\s+\d+'(ye|ya|e|a)\b"), "bozuk ek: grubunun ilk 50'ye"),
                (re.compile(r"(?i)ilk\s+\d+[^.;]{0,40}neredeyse\s+hiç\s+ilk\s+\d+"), "tekrar: ilk 50 içinde ... ilk 50'ye"),
                (re.compile(r"(?i)(içinde|arasında)\s+neredeyse\s+hiç\s+girmiyor"), "bozuk ek: içinde ... girmiyor"),
                (re.compile(r"(?i)%5'in\s+altında"), "talimattaki eşik metne girmiş: %5'in altında"),
                (re.compile(r"(?i)neredeyse\s+hiçinde|senaryoların\s+neredeyse\s+hiç\b(?!bir)"), "bozuk: neredeyse hiçinde"),
                (re.compile(r"(?i)kârlı\s+senaryoların\s+%"), "ters anlam: kârlı senaryoların %X'i"),
                (re.compile(r"(?i)çatının\s+\d+'s[ıi]\b"), "bozuk sıra: 848 çatının 426'sı"),
                (re.compile(r"(?i)%50'nin\s+hemen\s+altında[^.]*%50'nin\s+altında"), "tekrar: %50'nin altında")],
         "en": [(re.compile(r"(?i)\b(across|throughout|all of|the whole of|entire)\s+(İ|I)zmir|(İ|I)zmir[- ]wide"),
                 "scope: all of Izmir"),
                (re.compile(r"(?i)\b(share|rate|proportion|ratio)\b[^.;%]{0,40}\b(is|are)\s+(very\s+)?(high|low)\b(?![^.;]*%)"),
                 "share without percent"),
                (re.compile(r"(?i)\bnot\s+almost\s+never|almost\s+never\s+not\b"), "double negative"),
                (re.compile(r"(?i)almost\s+never\b.*almost\s+never\b"), "repeat: almost never twice"),
                (re.compile(r"(?i)below\s+5\s?%"), "instruction threshold leaked: below 5%"),
                (re.compile(r"(?i)\btop\s+\d+[^.;]{0,40}\bin\s+\d+\s?%\s*([.;]|$)|;\s*\d+\s?%\s+keep"), "unclear share phrasing")]}
# her iki dil: veritabani alan adi metne girmis ("suitability_probability")
ALAN_ADI = re.compile(r"\b[a-z]+_[a-z_]+\b")
_TAM = r"(?<![\d{a}])-?(\d{{2,3}}{a}\d{{3}}|\d{{1,3}}{a}\d{{3}}{a}\d{{3}})(?![\d{a}])(?=[^.;]{{0,20}}?\b(TL|kWh))"
TAM_RAKAM = {"tr": re.compile(_TAM.format(a=r"\.")), "en": re.compile(_TAM.format(a=","))}
AYRACSIZ = re.compile(r"(?<![\d.,])\d{4,}(?=\s?(TL|kWh|kWp|MW|m²))")


def ifade_sorunu(metin, dil):
    """Sayilar dogru olsa da bozuk ya da yaniltici ifade; varsa kisa aciklama, yoksa None."""
    for kalip, ad in IFADE[dil]:
        if kalip.search(metin):
            return ad
    if ALAN_ADI.search(metin):
        return "alan adı: " + ALAN_ADI.search(metin).group(0)
    # 10 binin ustu para / uretim "852 bin TL", "2,5 milyon TL" diye yazilir; "2.465.752 TL" gibi tam rakam degil
    m = TAM_RAKAM[dil].search(metin)
    if m:
        return "yuvarlanmamış büyük sayı: " + m.group(0)
    m = AYRACSIZ.search(metin)
    return "binlik ayraçsız sayı: " + m.group(0) if m else None


def kontrol(cevap, girdi, dil):
    """Bos alan, kayitta olmayan sayi ya da anlam hatasi varsa {alan: sorun} dondurur; temizse {}."""
    izin = izinli_degerler(girdi, dil)
    sorun = {}
    for alan in LLM_ALANLARI:
        metin = (cevap.get(alan) or "").strip()
        if not metin:
            sorun[alan] = "bos"
            continue
        s = tutarsiz_sayilar(metin, izin, dil)
        if s:
            sorun[alan] = s
        elif NITELEME[dil].search(metin):
            sorun[alan] = "niteleme: " + NITELEME[dil].search(metin).group(0)
        elif girdi.get("loss_possible_in_80pct_range") is False and ZARAR[dil].search(metin):
            sorun[alan] = "alt uc pozitifken zarar"
        elif EK_YORUM[dil].search(metin):
            sorun[alan] = "kayitta olmayan ek: " + EK_YORUM[dil].search(metin).group(0)
        elif ifade_sorunu(metin, dil):
            sorun[alan] = ifade_sorunu(metin, dil)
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
    """veri_guvenilirligi alani: bos. Cati sininin nasil cizildigi kartta gosterilmiyor (2 Aralik)."""
    return ""


def sablon(k, dil, net, nedenler):
    """Her durum icin dort alanli, kisa, sayilari kayittan dogrudan alinan metin (LLM'siz ya da yedek)."""
    d = k["durum"]
    en = dil == "en"

    if d == "cati_degil":
        return {
            "ozet": ("Not a building roof; it is not ranked." if en else "Bina çatısı değil; sıralamaya alınmadı."),
            "sira_nedeni": ("Manual checking showed this record is not a roof." if en
                            else "Elle kontrolde bu kaydın çatı olmadığı görüldü."),
            "belirsizlik": ("No economics were calculated." if en else "Ekonomi hesabı yapılmadı."),
            "veri_guvenilirligi": _veri(k, dil),
        }
    if d == "mevcut_ges":
        return {
            "ozet": ("The whole roof already has solar panels; it is not ranked." if en
                     else "Çatının tamamında zaten güneş paneli var; sıralamaya alınmadı."),
            "sira_nedeni": ("No room is left for new panels." if en else "Yeni panel için yer kalmadı."),
            "belirsizlik": ("No economics were calculated." if en else "Ekonomi hesabı yapılmadı."),
            "veri_guvenilirligi": _veri(k, dil),
        }
    if d == "uygun_degil":
        p = uygunluk_olasiligi(k, dil)
        liste = [NEDEN_AD[dil][a].format(d=fmt_neden(v, dil)) for a, v in nedenler.get(k["cati_id"], [])]
        if en:
            ozet = "Not suitable for rooftop solar, so it is not ranked and its return was not calculated."
            neden = ("Main reasons: " + "; ".join(liste) + "." if liste
                     else "The decision is based on the shape and size of the roof.")
            bel = f"Suitability probability {p}; below 50% counts as not suitable."
        else:
            ozet = "Çatı GES için uygun değil; bu yüzden sıralamaya alınmadı ve getirisi hesaplanmadı."
            neden = ("Başlıca nedenler: " + "; ".join(liste) + "." if liste
                     else "Karar çatının biçimine ve büyüklüğüne dayanıyor.")
            bel = f"Uygunluk olasılığı {p}; %50'nin altı uygun değil sayılıyor."
        return {"ozet": ozet, "sira_nedeni": neden, "belirsizlik": bel, "veri_guvenilirligi": _veri(k, dil)}

    # uygun
    kwp, kwh = float(k["kwp"]), float(k["kwh_yil"])
    yat, npv, p10, p90 = (float(k[x]) for x in ("yatirim_tl", "npv_tl", "npv_p10", "npv_p90"))
    karli = round(float(k["p_npv_poz"]) * 100)
    geri = k["geri_odeme_yil"]
    grupta = k["grup"] in GRUP_UST
    if grupta:
        ust, oran = GRUP_UST[k["grup"]], round(float(k["grup_ilk_orani"]) * 100)
    else:
        ust, oran = 100, round(float(k["ilk100_orani"]) * 100)
    if en:
        if grupta:
            ozet = (f"Suitable for rooftop solar: ranks {k['sira_grup']} of {k['grup_sayisi']} in the "
                    f"{GRUP_AD[dil][k['grup']]} group and {k['sira_npv']} of {k['genel_sayisi']} overall.")
        else:
            ozet = f"Suitable for rooftop solar: ranks {k['sira_npv']} of {k['genel_sayisi']} overall."
        eko = f"Investment {para(yat, dil)}, NPV (net present value over 25 years) {para(npv, dil)}"
        eko += f", payback {bicim(round(float(geri)), dil)} years." if geri is not None else "."
        eko += f" About {uretim(kwh, dil)} a year from {guc(kwp, dil)}."
        bel = f"In 80% of the scenarios NPV is between {para(p10, dil)} and {para(p90, dil)}"
        bel += "; a small loss is possible." if p10 < 0 else "."
        bel += f" Profitable in {yuzde(karli, dil)} of the scenarios"
        bel += (f", stays in the top {ust} in {yuzde(oran, dil)} of the scenarios." if oran >= 5
                else f", but almost never makes the top {ust}.")
    else:
        if grupta:
            ozet = (f"Çatı GES için uygun: {GRUP_AD[dil][k['grup']]} grubundaki {k['grup_sayisi']} çatı arasında "
                    f"{k['sira_grup']}., genelde {k['genel_sayisi']} çatı arasında {k['sira_npv']}. sırada.")
        else:
            ozet = f"Çatı GES için uygun: genelde {k['genel_sayisi']} çatı arasında {k['sira_npv']}. sırada."
        eko = f"Yatırım {para(yat, dil)}, 25 yıllık NPV (net bugünkü değer) {para(npv, dil)}"
        eko += f", geri ödeme {bicim(round(float(geri)), dil)} yıl." if geri is not None else "."
        eko += f" {guc(kwp, dil)} güçle yılda yaklaşık {uretim(kwh, dil)} üretir."
        bel = f"Senaryoların %80'inde NPV {para(p10, dil)} ile {para(p90, dil)} arasında"
        bel += "; küçük bir zarar ihtimali var." if p10 < 0 else "."
        bel += f" Senaryoların {yuzde(karli, dil)} kadarında kârlı"
        bel += (f", {yuzde(oran, dil)} kadarında ilk {ust} içinde kalıyor." if oran >= 5
                else f", ama neredeyse hiç ilk {ust} içine girmiyor.")
    return {"ozet": ozet, "sira_nedeni": eko, "belirsizlik": bel, "veri_guvenilirligi": _veri(k, dil)}


# =====================================================================
# LLM cagrisi (servis degisirse yalniz burasi degisir)
# =====================================================================
class AyarHatasi(Exception):
    """Istek hic kabul edilmiyor (yanlis anahtar, kredi bitti, model adi/parametre hatasi).
    Sablona dusup tum catilari sablonla doldurmak yerine calisma durdurulur."""


EFFORT = "medium"   # --effort ile degisir; 10 catilik denemede medium kurallara 20/20 uydu, low 19/20 (yedek)


def claude(istemci, sistem, girdi, kullanim):
    """Kaydi uc alanli JSON aciklamaya cevirir; token kullanimini kullanim'a ekler.
    Gecici hatada RuntimeError, ayar hatasinda AyarHatasi."""
    import anthropic
    mesaj = [{"role": "user", "content": "Roof record:\n" + json.dumps(girdi, ensure_ascii=False, indent=1)}]
    try:
        # Haiku 5.5: temperature gonderilmez (varsayilan disi deger 400). Dusunme acik; effort low ile kisa tutulur.
        # max_tokens dusunmeyi de kapsar.
        cevap = istemci.messages.create(
            model=MODEL, max_tokens=4000, system=sistem, messages=mesaj,
            extra_body={"output_config": {"effort": EFFORT, "format": {"type": "json_schema", "schema": SEMA}}},
        )
    except anthropic.APIStatusError as e:
        if e.status_code in (400, 401, 403, 404):
            raise AyarHatasi(f"Claude {e.status_code}: {str(e.message)[:300]}")
        raise RuntimeError(f"Claude {e.status_code}: {str(e.message)[:200]}")
    except anthropic.APIConnectionError:
        raise RuntimeError("Claude servisine ulasilamadi")
    u = cevap.usage
    kullanim["giris"] += (u.input_tokens or 0) + (u.cache_creation_input_tokens or 0) + (u.cache_read_input_tokens or 0)
    kullanim["cikis"] += u.output_tokens or 0
    kullanim["istek"] += 1
    if cevap.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"Claude cevabi tamamlanmadi: {cevap.stop_reason}")
    metin = next((b.text for b in cevap.content if b.type == "text"), "")
    bas, son = metin.find("{"), metin.rfind("}")
    if bas < 0:
        raise RuntimeError("Claude JSON dondurmedi")
    return json.loads(metin[bas:son + 1])


def bir_dil(istemci, k, dil, net, nedenler, sadece_sablon):
    """Bir cati ve bir dil icin metni uretir. (metin, model, sorun_raporu, girdi, kullanim) dondurur.
    LLM uc alani yazar; veri_guvenilirligi bos."""
    kullanim = {"giris": 0, "cikis": 0, "istek": 0}
    hazir = sablon(k, dil, net, nedenler)
    girdi = llm_girdisi(k, dil, net, nedenler)
    if sadece_sablon or k["durum"] not in LLM_DURUMLARI:
        return hazir, "sablon", None, girdi, kullanim
    sistem = sistem_talimati(dil, k["durum"])
    son_sorun = None
    for _ in range(DENEME_SAYISI):
        try:
            cevap = claude(istemci, sistem, girdi, kullanim)
        except (RuntimeError, json.JSONDecodeError) as e:
            son_sorun = {"hata": str(e)}
            continue
        sorun = kontrol(cevap, girdi, dil)
        if not sorun:
            metin = {a: temizle(cevap[a]) for a in LLM_ALANLARI}
            metin["veri_guvenilirligi"] = hazir["veri_guvenilirligi"]
            return metin, MODEL, None, girdi, kullanim
        son_sorun = {"uyusmayan": sorun, "cevap": cevap}
    return hazir, "sablon", son_sorun, girdi, kullanim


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
    sayac = {"llm": 0, "sablon_durum": 0, "sablon_yedek": 0, "atlandi": 0, "giris": 0, "cikis": 0, "istek": 0}
    rapor = open(rapor_yolu, "a", encoding="utf-8") if rapor_yolu else None
    try:
        for i, k in enumerate(kayitlar, 1):
            for dil in diller:
                if (k["cati_id"], k["tarama_id"], dil) in var_olanlar:
                    sayac["atlandi"] += 1
                    continue
                metin, model, sorun, girdi, kul = bir_dil(istemci, k, dil, net, nedenler, sadece_sablon)
                for x in ("giris", "cikis", "istek"):
                    sayac[x] += kul[x]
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
                                            "model": model, "kullanim": kul, "girdi": girdi, "metin": metin,
                                            "sorun": sorun},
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
    ap.add_argument("--effort", choices=("low", "medium", "high"), default="medium",
                    help="dusunme derinligi (low: ucuz; medium: kurallara daha iyi uyar, biraz pahali)")
    a = ap.parse_args()
    global EFFORT
    EFFORT = a.effort

    db = ayar("DATABASE_URL")
    istemci = None
    if not a.sablon:
        import anthropic
        istemci = anthropic.Anthropic(api_key=ayar("ANTHROPIC_API_KEY"), max_retries=5, timeout=120)
    idler = DENEME_CATILARI if a.deneme else a.cati
    kayitlar = kayitlari_oku(db, idler)
    diller = (a.dil,) if a.dil else DILLER
    print(f"{len(kayitlar)} cati, diller {diller}, model {'sablon' if a.sablon else MODEL}, effort {EFFORT}", file=sys.stderr)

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
    maliyet_yaz(sayac, kayitlar, diller)


def maliyet_yaz(sayac, kayitlar, diller):
    """Bu calismanin token kullanimi, maliyeti ve tum catilar icin kaba tahmin (ayni ortalamayla)."""
    if not sayac["istek"]:
        return
    usd = sayac["giris"] / 1e6 * FIYAT_GIRIS + sayac["cikis"] / 1e6 * FIYAT_CIKIS
    llm_metin = sayac["llm"] + sayac["sablon_yedek"]          # LLM'e giden cati x dil
    metin_basi = usd / llm_metin if llm_metin else 0
    print(f"kullanim: {sayac['istek']} istek, giris {sayac['giris']:,} token, cikis {sayac['cikis']:,} token "
          f"(dusunme dahil); maliyet ~${usd:.4f} ({MODEL}: ${FIYAT_GIRIS}/${FIYAT_CIKIS} / 1M token)", file=sys.stderr)
    print(f"cati x dil basina ~${metin_basi:.5f}; tum uygun + uygun olmayan catilar (1.019 x 2 dil) icin "
          f"tahmin ~${metin_basi * 1019 * 2:.2f}", file=sys.stderr)


if __name__ == "__main__":
    main()
