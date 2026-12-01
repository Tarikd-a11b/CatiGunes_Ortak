"""Guncelleme: cati_sonuc'a net_alan_m2 sutunu (2026-12-01).

uygun_alan_m2 yalniz mevcut GES dusulmus alandir; panellerin gercekten konabildigi
alan kenar boslugu da dusulmus net_alan_m2'dir (kamu 1,2 m, sanayi 2 m; YONTEM.md).
kWp bundan hesaplanir ve sitede "Kullanilabilir alan" olarak bu gosterilir.

Mevcut veriyi silmez, LLM aciklamalarina dokunmaz. Degerler
model_verisi/uretim/cati_uretim.csv'den gelir ve yalniz uygun_alan_m2'si dosyayla
ayni olan satirlara yazilir (farkli geometrili eski taramalar NULL kalir).
Gorunumler (v_cati, v_ozet) sema.sql'deki tanimdan yeniden kurulur.
Bir kez calistirilir; tekrar calistirmak zararsizdir.

Kullanim:
    python guncelleme_net_alan.py ../../model_verisi > guncelleme_net_alan.sql
    psql -U postgres -d catigunes_web -v ON_ERROR_STOP=1 -f guncelleme_net_alan.sql
"""
import csv
import os
import re
import sys

if len(sys.argv) != 2:
    sys.exit(__doc__)
BURASI = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(sys.argv[1], "uretim", "cati_uretim.csv"), encoding="utf-8-sig", newline="") as f:
    satirlar = [(int(r["cati_id"]), float(r["uygun_alan_m2"]), float(r["net_alan_m2"])) for r in csv.DictReader(f)]

sema = open(os.path.join(BURASI, "sema.sql"), encoding="utf-8").read()
m = re.search(r"-- Her catinin en guncel hali.*?\nGROUP BY bolge_kod, tur;\n", sema, re.S)
if not m or "net_alan_m2" not in m.group(0):
    sys.exit("sema.sql'de v_cati/v_ozet tanimi (net_alan_m2 ile) bulunamadi")

out = open(sys.stdout.fileno(), "w", encoding="utf-8", newline="\n", closefd=False)
w = out.write
w("\\set ON_ERROR_STOP on\nBEGIN;\n\n")
w("ALTER TABLE cati_sonuc ADD COLUMN IF NOT EXISTS net_alan_m2 NUMERIC(10,1) CHECK (net_alan_m2 >= 0);\n")
w("ALTER TABLE cati_sonuc DROP CONSTRAINT IF EXISTS cati_sonuc_net_alan;\n")
w("ALTER TABLE cati_sonuc ADD CONSTRAINT cati_sonuc_net_alan CHECK (net_alan_m2 <= uygun_alan_m2);\n\n")
w("UPDATE cati_sonuc s SET net_alan_m2 = d.net\nFROM (VALUES\n")
w(",\n".join(f"  ({i}, {u!r}, {n!r})" for i, u, n in satirlar))
w("\n) AS d(cati_id, uygun, net)\nWHERE s.cati_id = d.cati_id AND s.uygun_alan_m2 = d.uygun;\n\n")
w("-- eski gorunumler kaldirilir (v_cati duz gorunum ya da hazir kopya olabilir)\nDO $$ BEGIN\n  DROP VIEW IF EXISTS v_ozet;\n  IF EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace\n             WHERE n.nspname = 'public' AND c.relname = 'v_cati' AND c.relkind = 'm') THEN\n    DROP MATERIALIZED VIEW v_cati;\n  ELSIF EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace\n                WHERE n.nspname = 'public' AND c.relname = 'v_cati' AND c.relkind = 'v') THEN\n    DROP VIEW v_cati;\n  END IF;\n  DROP VIEW IF EXISTS v_cati_hesap;\nEND $$;\n\n")
w(m.group(0))
w("\nDO $$ BEGIN\n  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sorgu_okur') THEN\n"
  "    GRANT SELECT ON v_cati_hesap, v_cati, v_ozet TO sorgu_okur;\n  END IF;\nEND $$;\n\n")
w("-- guncel taramada her cati dolmus olmali\n"
  "DO $$ DECLARE eksik int; BEGIN\n"
  "  SELECT count(*) INTO eksik FROM v_cati WHERE net_alan_m2 IS NULL;\n"
  "  IF eksik > 0 THEN RAISE EXCEPTION '% catida net_alan_m2 bos kaldi (geometri dosyayla uyusmuyor)', eksik; END IF;\n"
  "END $$;\n\nCOMMIT;\n")
print(f"{len(satirlar)} cati", file=sys.stderr)
