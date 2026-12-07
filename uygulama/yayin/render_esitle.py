"""Render'daki asistan sunucusunun yayin reposunu (Tarikd-a11b/catigunes-api) bu repodan esitler.

Kaynaklar (yalniz bu repoda duzenlenir):
  uygulama/yayin/render/   sunucu.py, render.yaml, requirements.txt, .python-version, veri/, static/
  uygulama/web/api/main.py API kodu (Render kopyasinda api/main.py olur)

Kullanim (repo kokunden):
    python uygulama/yayin/render_esitle.py [--hedef ../CatiGunes_api] [--kuru]
--kuru: dosya yazmadan yalniz farkli olanlari listeler.
Sonra hedef klasorde: git add -A, git commit, git push  (push Render'da yeniden kurulumu baslatir).
"""
import argparse
import filecmp
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RENDER = REPO / "uygulama" / "yayin" / "render"
API = REPO / "uygulama" / "web" / "api" / "main.py"
BENIOKU = """# catigunes-api

SolarMap DSS asistanı Sibly için sunucu (Render, ücretsiz). Site: https://tarikd-a11b.github.io/catigunes/

**Bu repo yayın kopyasıdır, elle değiştirilmez.** Kaynak ekip reposunda (Tarikd-a11b/CatiGunes_Ortak):
`uygulama/yayin/render/` (sunucu, Blueprint, veri) ve `uygulama/web/api/main.py` (API).
Güncellemek için ekip reposunda `python uygulama/yayin/render_esitle.py`, sonra burada commit + push.
"""

a = argparse.ArgumentParser()
a.add_argument("--hedef", default=str(REPO.parent / "CatiGunes_api"))
a.add_argument("--kuru", action="store_true")
arg = a.parse_args()
HEDEF = Path(arg.hedef).resolve()
assert (HEDEF / ".git").exists(), f"hedef bir git klonu degil: {HEDEF}"

ciftler = [(p, HEDEF / p.relative_to(RENDER)) for p in RENDER.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
ciftler.append((API, HEDEF / "api" / "main.py"))

degisen = [h for k, h in ciftler if not h.exists() or not filecmp.cmp(k, h, shallow=False)]
for h in degisen:
    print(("[kuru] " if arg.kuru else "") + "degisti:", h.relative_to(HEDEF))
if not arg.kuru:
    for k, h in ciftler:
        h.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(k, h)
    (HEDEF / "api" / "__init__.py").touch()
    (HEDEF / "README.md").write_text(BENIOKU, encoding="utf-8")
print(len(degisen), "dosya farkli")
