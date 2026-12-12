"""CatiGunes sitesinin GitHub Pages surumunu uretir (sunucusuz, sabit dosya).

Kaynak: bu repodaki uygulama/web/static/. Veri: calisan yerel API'den (varsayilan
http://127.0.0.1:8000) JSON olarak dokulur. Asistan sorulari Render'daki catigunes-api sunucusuna gider (ASISTAN).
Hedef: Tarikd-a11b/solarmap-dss reposunun yerel klonu (yalniz yayin kopyasi; orada elle degisiklik yapilmaz).

Kullanim (yerel sunucu acikken, repo kokunden):
    python uygulama/yayin/pages_uret.py [--api http://127.0.0.1:8000] [--hedef ../CatiGunes_pages]
Sonra hedef klasorde: git add -A, git commit, git push.
"""
import argparse
import json
import shutil
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KAYNAK = REPO / "uygulama" / "web" / "static"
_a = argparse.ArgumentParser()
_a.add_argument("--api", default="http://127.0.0.1:8000")
_a.add_argument("--hedef", default=str(REPO.parent / "CatiGunes_pages"))
_arg = _a.parse_args()
API = _arg.api
HEDEF = Path(_arg.hedef).resolve()
assert (HEDEF / ".git").exists(), f"hedef bir git klonu degil: {HEDEF}"
ASISTAN = "https://catigunes-api.onrender.com"  # Render adresi (catigunes-api reposu)
KORU = {".git", ".nojekyll"}
BENIOKU = """# SolarMap DSS

Rooftop solar suitability and prioritization decision support system for İzmir Atatürk OIZ and public buildings in Çiğli (MIS411 graduation project, İzmir Bakırçay University).

Live site: https://tarikd-a11b.github.io/solarmap-dss/ (English by default, Turkish with the EN | TR switch).

**This repository is a generated publishing copy. Do not edit it by hand.** The source lives in the team repository
(Tarikd-a11b/SolarMapDSS): site code in `uygulama/web/static/`, generator in `uygulama/yayin/pages_uret.py`.
Data comes from the project database as JSON files in `veri/`; assistant questions go to the Render server (catigunes-api).
"""


def al(yol):
    with urllib.request.urlopen(API + yol, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def yaz(yol, veri):
    p = HEDEF / "veri" / yol
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(veri, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def degistir(p, a, b):
    s = p.read_text(encoding="utf-8")
    assert s.count(a) == 1, (p.name, a[:70], s.count(a))
    p.write_text(s.replace(a, b), encoding="utf-8")


# 1. site dosyalari (eski cikti silinir, araclar/README/.git kalir)
for x in HEDEF.iterdir():
    if x.name not in KORU:
        shutil.rmtree(x, ignore_errors=True) if x.is_dir() else x.unlink()  # klasor acik kalmissa (Gezgin) ici bosaltilir
for x in KAYNAK.iterdir():
    if x.name == "tiles":
        continue
    shutil.copytree(x, HEDEF / x.name, dirs_exist_ok=True) if x.is_dir() else shutil.copy2(x, HEDEF / x.name)
(HEDEF / ".nojekyll").write_text("", encoding="utf-8")
(HEDEF / "README.md").write_text(BENIOKU, encoding="utf-8")

# 2. veri
for ad in ["bolgeler", "ozet", "analiz", "catilar"]:
    yaz(f"{ad}.json", al(f"/api/{ad}"))
idler = [f["properties"]["cati_id"] for f in al("/api/catilar")["features"]]
for i in idler:
    yaz(f"catilar/{i}.json", al(f"/api/catilar/{i}"))
for olcut in ["npv", "npv_kwp", "uretim"]:
    for grup in ["", "sanayi", "kamu"]:
        yaz(f"siralama_{olcut}_{grup or 'hepsi'}.json", al(f"/api/siralama?olcut={olcut}&limit=200" + (f"&grup={grup}" if grup else "")))
print("veri:", len(idler), "cati")

# 3. sistem/app.js: /api yerine ../veri; asistan sorulari Render'daki sunucuya (ASISTAN)
app = HEDEF / "sistem" / "app.js"
degistir(app, 'async function getir(yol) {\n  const r = await fetch(yol);\n  if (!r.ok) throw new Error(yol + " → " + r.status);\n  return kurumlariCevir(await r.json());\n}',
         """// GitHub Pages surumu: veri ../veri/*.json dosyalarindan, asistan Render'daki sunucudan (araclar/pages_uret.py)
const STATIK = true;
const ASISTAN = "%s";
async function getir(yol) {
  const u = new URL(yol, "http://x");
  const ad = u.pathname.replace(/^\\/api\\//, "");
  const dosya = ad === "siralama"
    ? `siralama_${u.searchParams.get("olcut") || "npv"}_${u.searchParams.get("grup") || "hepsi"}`
    : ad;
  const r = await fetch(`../veri/${dosya}.json`);
  if (!r.ok) throw new Error(yol + " → " + r.status);
  const j = await r.json();
  return kurumlariCevir(ad === "siralama" ? j.slice(0, Number(u.searchParams.get("limit") || 10)) : j);
}""" % ASISTAN)
degistir(app, 'fetch("/api/sohbet", {', 'fetch(ASISTAN + "/api/sohbet", {')
degistir(app, "  sohbetGonder.disabled = true;\n  try {",
         """  sohbetGonder.disabled = true;
  // ucretsiz sunucu uyuyorsa ilk cevap gec gelir; kullanici beklemesi gerektigini bilsin
  const uyaniyor = setTimeout(() => bekleyen.insertAdjacentHTML("beforeend",
    `<small class="uyaniyor">${dl("Sunucu uyanıyor, ilk cevap bir dakika sürebilir…", "The server is waking up; the first answer can take a minute…")}</small>`), 8000);
  try {""")
degistir(app, "  } finally {\n    sohbetGonder.disabled = false;", "  } finally {\n    clearTimeout(uyaniyor);\n    sohbetGonder.disabled = false;")
degistir(app, "\nkarsilamaEkle();\n", """
karsilamaEkle();
// asistan bolumune yaklasilinca uyuyan sunucu onceden uyandirilir
new IntersectionObserver((g, o) => {
  if (g.some((x) => x.isIntersecting)) { o.disconnect(); fetch(ASISTAN + "/api/bolgeler").catch(() => {}); }
}, { rootMargin: "600px 0px" }).observe(document.getElementById("asistan"));
""")
css = HEDEF / "sistem" / "style.css"
css.write_text(css.read_text(encoding="utf-8") + "\n/* Pages surumu: sunucu uyanirken not */\n.uyaniyor { display: block; margin-top: 6px; font-size: 12px; color: #64748b; }\n", encoding="utf-8")
print("tamam:", HEDEF)
