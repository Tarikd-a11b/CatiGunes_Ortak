-- =====================================================================
-- Guncelleme: cati_aciklama tablosuna dil sutunu (2026-12-01)
-- Site iki dilli oldugu icin (KARARLAR 27 Kasim) her cati icin EN ve TR
-- aciklama ayri satirda tutulur: anahtar (cati_id, tarama_id, dil).
-- Mevcut yorumlar Turkce oldugu icin dil = 'tr' olarak kalir.
-- v_cati yoruma artik LEFT JOIN ile degil EXISTS ile bakar; boylece iki dil
-- satiri gorunumde catiyi ikilemez. Gorunumun kolonlari ve sirasi degismez.
--
-- Yeni kurulumda gerekmez: sema.sql ve yedek/catigunes_web.sql bunu icerir.
-- net_alan_m2 guncellemesinden (guncelleme_net_alan.py) sonra calistirilir.
-- Bir kez calistirilir; tekrar calistirmak zararsizdir.
--
-- Calistirma:
--   docker cp guncelleme_aciklama_dil.sql catigunes_db:/tmp/g.sql
--   docker exec catigunes_db psql -U postgres -d catigunes_web -v ON_ERROR_STOP=1 -f /tmp/g.sql
-- =====================================================================
BEGIN;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                 WHERE table_name = 'cati_sonuc' AND column_name = 'net_alan_m2') THEN
    RAISE EXCEPTION 'cati_sonuc.net_alan_m2 yok: once guncelleme_net_alan.py ciktisini calistirin (ya da kur.bat ile yeniden kurun)';
  END IF;
END $$;

ALTER TABLE cati_aciklama ADD COLUMN IF NOT EXISTS dil TEXT NOT NULL DEFAULT 'tr';
ALTER TABLE cati_aciklama DROP CONSTRAINT IF EXISTS cati_aciklama_dil_kontrol;
ALTER TABLE cati_aciklama ADD CONSTRAINT cati_aciklama_dil_kontrol CHECK (dil IN ('en', 'tr'));
ALTER TABLE cati_aciklama DROP CONSTRAINT IF EXISTS cati_aciklama_pkey;
ALTER TABLE cati_aciklama ADD PRIMARY KEY (cati_id, tarama_id, dil);

-- v_cati hala duz gorunumse (guncelleme_v_cati_hazir.sql'den once) yorum baglantisi EXISTS'e cevrilir.
-- Hazir kopyaya cevrilmisse (v_cati_hesap var) bu adim atlanir; orada zaten EXISTS kullaniliyor.
DO $do$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
             WHERE n.nspname = 'public' AND c.relname = 'v_cati' AND c.relkind = 'v') THEN
    EXECUTE $g$
CREATE OR REPLACE VIEW v_cati AS
WITH guncel AS (
    SELECT DISTINCT ON (s.cati_id) s.*,
           CASE WHEN s.panel_durumu = 'tam_dolu' THEN 'mevcut_ges'
                WHEN s.cati_degil               THEN 'cati_degil'
                WHEN s.uygun IS FALSE           THEN 'uygun_degil'
                ELSE 'uygun' END AS durum
    FROM cati_sonuc s
    ORDER BY s.cati_id, s.tarama_id DESC
),
siralar AS (
    SELECT g.cati_id,
           row_number() OVER (ORDER BY g.npv_tl DESC, g.cati_id)                          AS sira_npv,
           row_number() OVER (ORDER BY g.kwh_yil DESC, g.cati_id)                         AS sira_uretim,
           row_number() OVER (ORDER BY g.npv_tl::numeric / g.kwp DESC, g.cati_id)         AS sira_npv_kwp,
           CASE WHEN c.grup <> 'diger' THEN
               row_number() OVER (PARTITION BY c.grup ORDER BY g.npv_tl DESC, g.cati_id) END AS sira_grup
    FROM guncel g JOIN cati c USING (cati_id)
    WHERE g.durum = 'uygun'
)
SELECT c.cati_id, c.osm, c.bolge_kod, c.tur, c.grup, c.kurum_ad,
       t.kod AS tarama, g.tarama_id,
       g.durum, g.uygun, g.p_uygun, g.uygunluk_kaynagi, g.cati_degil,
       g.geometri_kaynagi, g.supheli, g.panel_durumu,
       g.cati_alan_m2, g.uygun_alan_m2, g.net_alan_m2,
       g.kwp, g.kwh_yil, g.kwh_alt, g.kwh_ust,
       g.tarife_kr_kwh, g.yatirim_tl, g.npv_tl,
       round(g.npv_tl::numeric / nullif(g.kwp, 0)) AS npv_tl_kwp,
       g.geri_odeme_yil,
       g.npv_p10, g.npv_p50, g.npv_p90, g.p_npv_poz, g.ilk100_orani, g.grup_ilk_orani,
       r.sira_npv, r.sira_uretim, r.sira_npv_kwp, r.sira_grup,
       EXISTS (SELECT 1 FROM cati_aciklama a
               WHERE a.cati_id = g.cati_id AND a.tarama_id = g.tarama_id AND a.sayilar_tutarli) AS aciklama_var,
       ST_PointOnSurface(g.geom) AS konum,
       g.geom, g.geom_uygun
FROM guncel g
JOIN cati c   USING (cati_id)
JOIN tarama t ON t.tarama_id = g.tarama_id
LEFT JOIN siralar r USING (cati_id)
$g$;
  END IF;
END $do$;

COMMIT;
