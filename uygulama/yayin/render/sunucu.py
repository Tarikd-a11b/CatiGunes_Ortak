"""CatiGunes asistan sunucusu (Render). GitHub Pages'teki site yalniz /api/sohbet icin buraya gelir.

api/main.py ekip reposundaki uygulama/web/api/main.py'nin kopyasidir; burada degistirilmez.
Bu dosya ustune yalniz yayin icin gerekenleri ekler:
- CORS: yalniz sitenin adresi (ve yerel deneme) istek atabilir
- harcama siniri: IP basina ve toplam gunluk soru sayisi, soru uzunlugu
- acilista kurulum: veritabani bossa ya da veri dosyasi degismisse veri/catigunes.sql.gz yuklenir,
  asistanin salt okunur kullanicisi (sorgu_okur) olusturulur ve SORGU_DATABASE_URL buradan kurulur
Ortam degiskenleri (render.yaml): DATABASE_URL (Render Postgres), SORGU_SIFRE (Render uretir),
ANTHROPIC_API_KEY (elle), istege bagli GUNLUK_SINIR (varsayilan 100), IP_SINIR (varsayilan 15).
Veri guncellemek: yerel veritabanindan dokum alinip veri/catigunes.sql.gz degistirilir ve push edilir.
"""
import gzip
import hashlib
import json
import os
import time
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import psycopg
from psycopg import sql as psql

VERI = Path(__file__).resolve().parent / "veri" / "catigunes.sql.gz"


def kurulum():
    db = os.environ.get("DATABASE_URL")
    if not db:
        return
    surum = hashlib.sha256(VERI.read_bytes()).hexdigest()[:16]
    with psycopg.connect(db, autocommit=True) as c:
        c.execute("CREATE TABLE IF NOT EXISTS _yukleme (surum text, zaman timestamptz DEFAULT now())")
        mevcut = c.execute("SELECT surum FROM _yukleme ORDER BY zaman DESC LIMIT 1").fetchone()
        if not mevcut or mevcut[0] != surum:
            print("veri yukleniyor:", surum, flush=True)
            c.execute("DROP SCHEMA IF EXISTS public CASCADE")  # postgis dahil; dokum yeniden kurar
            c.execute("CREATE SCHEMA public")
            with c.transaction():
                c.execute(gzip.decompress(VERI.read_bytes()).decode("utf-8"))
            c.execute("SELECT pg_catalog.set_config('search_path', 'public', false)")
            c.execute("CREATE TABLE IF NOT EXISTS public._yukleme (surum text, zaman timestamptz DEFAULT now())")
            c.execute("INSERT INTO public._yukleme (surum) VALUES (%s)", (surum,))
            print("veri yuklendi", flush=True)
        # istatistik: yukleme sonrasi yoksa sorgu planlari kotu olur, asistanin SQL'i 5 sn sinirina takilir
        c.execute("ANALYZE")
        # v_cati gorunumu suzgecle (or. durum='uygun') sorgulaninca planlayici satir sayisini yanlis tahmin edip
        # ic ice dongu seciyor: yerelde 0,3 sn, Render'in ucretsiz veritabaninda 5 sn sinirini asiyordu.
        # Burada veri yalniz yeniden yuklemeyle degistigi icin gorunum ayni adla hazir tabloya cevrilir
        # (ayni kolonlar, ayni satirlar). v_ozet gibi bagimli gorunumler v_cati_kaynak'i okumaya devam eder.
        if c.execute("SELECT relkind FROM pg_class WHERE oid = 'public.v_cati'::regclass").fetchone()[0] == "v":
            with c.transaction():
                c.execute("ALTER VIEW public.v_cati RENAME TO v_cati_kaynak")
                c.execute("CREATE TABLE public.v_cati AS SELECT * FROM public.v_cati_kaynak")
                c.execute("CREATE INDEX ON public.v_cati (cati_id)")
            c.execute("ANALYZE public.v_cati")
            print("v_cati hazir tabloya cevrildi", flush=True)
        sifre = os.environ.get("SORGU_SIFRE")
        if not sifre or os.environ.get("SORGU_DATABASE_URL"):
            return
        try:  # asistanin calistirdigi SQL yalniz bu kullaniciyla: degisiklik yapamaz, 5 sn sinir
            vt = c.execute("SELECT current_database()").fetchone()[0]
            if not c.execute("SELECT 1 FROM pg_roles WHERE rolname = 'sorgu_okur'").fetchone():
                c.execute("CREATE ROLE sorgu_okur LOGIN")
            c.execute(psql.SQL("ALTER ROLE sorgu_okur PASSWORD {}").format(psql.Literal(sifre)))
            c.execute(psql.SQL("GRANT CONNECT ON DATABASE {} TO sorgu_okur").format(psql.Identifier(vt)))
            c.execute("GRANT USAGE ON SCHEMA public TO sorgu_okur")
            c.execute("GRANT SELECT ON ALL TABLES IN SCHEMA public TO sorgu_okur")
            c.execute(psql.SQL("ALTER ROLE sorgu_okur IN DATABASE {} SET default_transaction_read_only = on").format(psql.Identifier(vt)))
            c.execute(psql.SQL("ALTER ROLE sorgu_okur IN DATABASE {} SET statement_timeout = '5s'").format(psql.Identifier(vt)))
        except psycopg.Error as e:  # kullanici acilamazsa asistan kapali kalir (sahip kullaniciyla SQL calistirilmaz)
            print("sorgu_okur olusturulamadi, asistan kapali:", e, flush=True)
            return
    u = urlsplit(db)
    konum = u.netloc.split("@", 1)[1]
    os.environ["SORGU_DATABASE_URL"] = urlunsplit(u._replace(netloc=f"sorgu_okur:{quote(sifre, safe='')}@{konum}"))


kurulum()

from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402

from api.main import app  # noqa: E402  (ortam degiskenleri kurulumdan sonra okunur)

GUNLUK_SINIR = int(os.environ.get("GUNLUK_SINIR", "100"))
IP_SINIR = int(os.environ.get("IP_SINIR", "15"))
SORU_UZUNLUK = 600
GOVDE_SINIR = 40_000

sayac = {"gun": "", "toplam": 0, "ip": defaultdict(int)}
METIN = {
    "tr": {"ip": "Bugünlük soru hakkınız doldu (kişi başı {n}). Yarın tekrar deneyin.",
           "toplam": "Asistan bugünlük soru sınırına ulaştı. Yarın tekrar deneyin.",
           "uzun": "Soru çok uzun; en fazla {n} karakter yazın."},
    "en": {"ip": "You have reached today's question limit ({n} per person). Please try again tomorrow.",
           "toplam": "The assistant has reached today's question limit. Please try again tomorrow.",
           "uzun": "The question is too long; please use at most {n} characters."},
}


@app.middleware("http")
async def sinir(istek, devam):
    if istek.method == "POST" and istek.url.path == "/api/sohbet":
        govde = await istek.body()
        try:
            veri = json.loads(govde or b"{}")
        except ValueError:
            veri = {}
        m = METIN["en" if veri.get("dil") == "en" else "tr"]
        son = (veri.get("mesajlar") or [{}])[-1].get("metin", "") if isinstance(veri.get("mesajlar"), list) else ""
        if len(govde) > GOVDE_SINIR or len(son) > SORU_UZUNLUK:
            return JSONResponse({"detail": m["uzun"].format(n=SORU_UZUNLUK)}, status_code=413)
        gun = time.strftime("%Y-%m-%d", time.gmtime())
        if sayac["gun"] != gun:
            sayac.update(gun=gun, toplam=0, ip=defaultdict(int))
        ip = (istek.headers.get("x-forwarded-for") or (istek.client.host if istek.client else "?")).split(",")[0].strip()
        if sayac["toplam"] >= GUNLUK_SINIR:
            return JSONResponse({"detail": m["toplam"]}, status_code=429)
        if sayac["ip"][ip] >= IP_SINIR:
            return JSONResponse({"detail": m["ip"].format(n=IP_SINIR)}, status_code=429)
        sayac["toplam"] += 1
        sayac["ip"][ip] += 1
    return await devam(istek)


# not: main.py "/" adresine sayfa klasorunu bagladigi icin buraya yeni GET adresi eklenmez;
# site sunucuyu uyandirmak icin /api/bolgeler kullanir.
# en son eklenen en dista calisir: CORS cevabi sinir cevaplarina da eklenir
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://tarikd-a11b.github.io", "http://127.0.0.1:8010", "http://localhost:8010"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
