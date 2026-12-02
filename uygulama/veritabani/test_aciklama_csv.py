"""Test aciklama_uret.py without a database: rebuild v_cati-like rows from the repo CSVs.

Checks
 1. Every template text (all 1,085 roofs, EN and TR) passes the number check.
 2. A planted wrong number is caught, in both languages.
 3. The main loop with a fake LLM: good answers are kept, wrong ones are retried and then
    replaced by the template, a service error falls back to the template, every roof and
    language is saved exactly once, and --eksikler style skipping works.

Usage: python test_aciklama_csv.py /path/to/CatiGunes_Ortak /path/to/uygunluk_nedenleri.csv
"""
import json
import sys
from pathlib import Path

import pandas as pd

import aciklama_uret as au

GRUP = {"sanayi": "sanayi", "okul": "kamu", "hastane": "kamu", "universite": "kamu", "sanayi_disi": "diger"}


def build_rows(repo):
    v = Path(repo) / "model_verisi"
    roofs = pd.read_csv(v / "catilar.csv")[["cati_id", "bolge", "tur", "kurum_ad", "supheli"]] \
        if "supheli" in pd.read_csv(v / "catilar.csv", nrows=0).columns else \
        pd.read_csv(v / "catilar.csv")[["cati_id", "bolge", "tur", "kurum_ad"]]
    prod = pd.read_csv(v / "uretim" / "cati_uretim.csv")
    npv = pd.read_csv(v / "ekonomi" / "cati_npv.csv")
    mc = pd.read_csv(v / "ekonomi" / "mc_cati.csv")
    uy = pd.read_csv(v / "uygunluk" / "cati_uygunluk.csv")
    d = (roofs.drop(columns=[c for c in ["supheli"] if c in roofs]).merge(
            prod[["cati_id", "panel_durumu", "geometri_kaynagi", "supheli", "cati_alan_m2", "uygun_alan_m2"]], on="cati_id")
         .merge(npv[["cati_id", "kwp_merkez", "kwh_merkez", "kwh_alt", "kwh_ust", "tarife_kr_kWh",
                     "yatirim_TL", "npv_TL", "geri_odeme_yil"]], on="cati_id")
         .merge(mc[["cati_id", "npv_p10", "npv_p90", "p_npv_poz", "ilk100_hepsi", "ilk50_sanayi", "ilk20_kamu"]],
                on="cati_id", how="left")
         .merge(uy[["cati_id", "uygun_et", "p_uygun_et", "cati_degil"]], on="cati_id"))
    assert len(d) == 1085

    def durum(r):
        if r.panel_durumu == "tam_dolu":
            return "mevcut_ges"
        if bool(r.cati_degil):
            return "cati_degil"
        return "uygun" if r.uygun_et == 1 else "uygun_degil"

    d["durum"] = d.apply(durum, axis=1)
    d["grup"] = d["tur"].map(GRUP)
    ok = d[d.durum == "uygun"].sort_values(["npv_TL", "cati_id"], ascending=[False, True])
    d["sira_npv"] = d["cati_id"].map(dict(zip(ok.cati_id, range(1, len(ok) + 1))))
    d["sira_grup"] = None
    for g in ("sanayi", "kamu"):
        sub = ok[ok.grup == g]
        d.loc[d.cati_id.isin(sub.cati_id), "sira_grup"] = d["cati_id"].map(dict(zip(sub.cati_id, range(1, len(sub) + 1))))
    grup_sayisi = ok.groupby("grup").size().to_dict()

    rows = []
    for r in d.itertuples():
        u = r.durum == "uygun"
        rows.append({
            "cati_id": r.cati_id, "tarama_id": 2, "durum": r.durum, "tur": r.tur, "bolge_kod": r.bolge,
            "grup": r.grup, "kurum_ad": None if pd.isna(r.kurum_ad) else r.kurum_ad,
            "cati_alan_m2": r.cati_alan_m2, "panel_durumu": r.panel_durumu,
            "geometri_kaynagi": r.geometri_kaynagi, "supheli": bool(r.supheli),
            "kwp": r.kwp_merkez, "kwh_yil": round(r.kwh_merkez), "kwh_alt": round(r.kwh_alt), "kwh_ust": round(r.kwh_ust),
            "tarife_kr_kwh": r.tarife_kr_kWh,
            "yatirim_tl": round(r.yatirim_TL) if u else None, "npv_tl": round(r.npv_TL) if u else None,
            "geri_odeme_yil": r.geri_odeme_yil if u else None,
            "npv_p10": round(r.npv_p10) if u else None, "npv_p90": round(r.npv_p90) if u else None,
            "p_npv_poz": r.p_npv_poz if u else None, "ilk100_orani": r.ilk100_hepsi if u else None,
            "grup_ilk_orani": (r.ilk50_sanayi if r.grup == "sanayi" else r.ilk20_kamu) if u else None,
            "p_uygun": r.p_uygun_et, "sira_npv": None if pd.isna(r.sira_npv) else int(r.sira_npv),
            "sira_grup": None if r.sira_grup is None or pd.isna(r.sira_grup) else int(r.sira_grup),
            "grup_sayisi": grup_sayisi.get(r.grup, 0), "genel_sayisi": len(ok),
        })
    return rows


class FakeLLM:
    """Stands in for the Anthropic client. mode per roof: good / wrong / error."""
    def __init__(self, modes):
        self.modes, self.calls = modes, 0
        self.messages = self

    def create(self, **kw):
        self.calls += 1
        girdi = json.loads(kw["messages"][0]["content"].split("\n", 1)[1])
        mode = self.modes.get(girdi["roof_id"], "good")
        if mode == "error":
            import anthropic
            raise anthropic.APIConnectionError(request=None)
        dil = "en" if "English only" in kw["system"] else "tr"
        k = ROWS[girdi["roof_id"]]
        text = au.sablon(k, dil, NET, NEDEN)                     # a correct answer
        if mode == "wrong":
            text = {**text, "ozet": text["ozet"] + (" It produces 987654 kWh." if dil == "en" else " 987.654 kWh üretiyor.")}
        block = type("B", (), {"type": "text", "text": json.dumps(text, ensure_ascii=False)})
        usage = type("U", (), {"input_tokens": 900, "output_tokens": 250,
                               "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0})
        return type("R", (), {"stop_reason": "end_turn", "content": [block], "usage": usage})


def main():
    global ROWS, NET, NEDEN
    repo, nedenler_csv = sys.argv[1], sys.argv[2]
    au.VERI = Path(repo) / "model_verisi"
    # point the reasons file at the freshly generated one
    orig = au.ek_veri_oku
    def ek():
        net, _ = orig()
        df = pd.read_csv(nedenler_csv)
        ned = {}
        for r in df.itertuples():
            lst = []
            for k in (1, 2):
                a, v = getattr(r, f"neden_{k}"), getattr(r, f"deger_{k}")
                if isinstance(a, str):
                    lst.append((a, None if pd.isna(v) else (int(v) if float(v) == int(v) else float(v))))
            ned[r.cati_id] = lst
        return net, ned
    au.ek_veri_oku = ek
    NET, NEDEN = ek()

    rows = build_rows(repo)
    ROWS = {r["cati_id"]: r for r in rows}
    print("status counts:", pd.Series([r["durum"] for r in rows]).value_counts().to_dict())

    # 1. templates pass the number check everywhere
    bad, n_numbers = [], 0
    for r in rows:
        for dil in au.DILLER:
            t = au.sablon(r, dil, NET, NEDEN)
            g = au.llm_girdisi(r, dil, NET, NEDEN)
            n_numbers += sum(len(au.metindeki_sayilar(t[a], dil)) for a in au.ALANLAR)
            s = au.kontrol(t, g, dil)
            if s:
                bad.append((r["cati_id"], dil, s))
    print(f"1. templates: {len(rows) * 2} texts, {n_numbers} numbers, {len(bad)} failing")
    for b in bad[:10]:
        print("   ", b)

    # 2. a planted wrong number is caught
    r = next(x for x in rows if x["durum"] == "uygun")
    for dil in au.DILLER:
        t = au.sablon(r, dil, NET, NEDEN)
        t["sira_nedeni"] += " 123,456 TL." if dil == "en" else " 123.456 TL."
        print(f"2. planted error caught ({dil}):", bool(au.kontrol(t, au.llm_girdisi(r, dil, NET, NEDEN), dil)))

    # 3. main loop with a fake LLM
    sample = [ROWS[i] for i in au.DENEME_CATILARI] + \
             [next(x for x in rows if x["durum"] == s) for s in ("uygun_degil", "mevcut_ges", "cati_degil")]
    ids = [x["cati_id"] for x in sample]
    modes = {ids[0]: "wrong", ids[1]: "error"}
    fake, saved = FakeLLM(modes), []
    sayac = au.calistir(sample, au.DILLER, fake, saved.append, rapor_yolu="/tmp/rapor_test.jsonl")
    keys = [(s["cati_id"], s["dil"]) for s in saved]
    print("3. counters:", sayac, "| llm calls:", fake.calls)
    print("   every roof x language saved once:", sorted(keys) == sorted((i, d) for i in ids for d in au.DILLER))
    by = {(s["cati_id"], s["dil"]): s for s in saved}
    print("   wrong-number roof ->", by[(ids[0], "en")]["model"], "| error roof ->", by[(ids[1], "tr")]["model"],
          "| good roof ->", by[(ids[2], "en")]["model"])
    skip = {(ids[3], 2, "en"), (ids[3], 2, "tr")}
    saved2 = []
    au.calistir(sample[3:5], au.DILLER, FakeLLM({}), saved2.append, var_olanlar=skip)
    print("   skipping existing:", [(s["cati_id"], s["dil"]) for s in saved2])

    # show the texts of one roof per status, both languages
    for s in ("uygun", "uygun_degil", "mevcut_ges"):
        r = next(x for x in rows if x["durum"] == s and x["kurum_ad"] is None)
        for dil in au.DILLER:
            print(f"\n--- {s} {r['cati_id']} {dil}")
            for a, t in au.sablon(r, dil, NET, NEDEN).items():
                print(f"{a}: {t}")


if __name__ == "__main__":
    main()
