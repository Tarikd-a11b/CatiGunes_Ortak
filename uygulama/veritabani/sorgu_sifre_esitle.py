"""Yerel veritabanindaki sorgu_okur sifresini uygulama/web/.env'deki SORGU_DATABASE_URL ile esitler.

Sifreler .env'den okunur, hicbiri ekrana yazilmaz. Calistirma (repo kokunden):
    uygulama\\web\\.venv\\Scripts\\python uygulama\\veritabani\\sorgu_sifre_esitle.py
"""
from pathlib import Path
from urllib.parse import urlsplit, unquote

import psycopg
from psycopg import sql

KOK = Path(__file__).resolve().parent
ayar = {}
for satir in (KOK.parent / "web" / ".env").read_text(encoding="utf-8").splitlines():
    if "=" in satir and not satir.lstrip().startswith("#"):
        k, v = satir.split("=", 1)
        ayar[k.strip()] = v.strip().strip('"').strip("'")

yonetici, okur = ayar["DATABASE_URL"], ayar["SORGU_DATABASE_URL"]
okur_sifre = unquote(urlsplit(okur).password or "")
assert okur_sifre, "SORGU_DATABASE_URL icinde sifre yok"

betik = (KOK / "sorgu_kullanicisi.sql").read_text(encoding="utf-8")
betik = "\n".join(s for s in betik.splitlines() if not s.lstrip().startswith("--"))
assert betik.count(":sifre") == 1
with psycopg.connect(yonetici, autocommit=True) as b:
    # DO $$ ... $$ blogu noktali virgul icerdigi icin betik tek parca calistirilir (parametresiz: coklu ifade serbest)
    b.execute(betik.replace(":sifre", sql.Literal(okur_sifre).as_string(b)))
print("sorgu_okur sifresi .env ile esitlendi, yetkiler verildi.")

with psycopg.connect(okur) as b:
    n = b.execute("SELECT count(*) FROM v_cati").fetchone()[0]
print(f"Deneme: sorgu_okur ile baglanildi, v_cati {n} satir. TAMAM")
