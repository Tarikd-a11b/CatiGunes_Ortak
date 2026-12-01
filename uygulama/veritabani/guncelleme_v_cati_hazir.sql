-- =====================================================================
-- Guncelleme: v_cati hazir (materialized) kopya olarak tutulur (2026-12-02)
-- Sorun: v_cati siralari tum catilara gore hesapladigi icin tek bir cati istense de
-- (haritada catiya tiklayinca) her seferinde 1.085 catinin hepsini isliyordu (~0,4 sn).
-- Cozum: hesap v_cati_hesap gorunumunde kalir; v_cati onun cati_id indeksli hazir kopyasidir,
-- tek cati istegi yalniz o satiri okur. Kolonlar ve satirlar ayni; API ve asistan degismez.
-- Veri ya da yorum degisince yenilenir: REFRESH MATERIALIZED VIEW v_cati;
-- (yukle.py ciktisi ve aciklama_uret.py bunu kendisi yapar.)
--
-- Yeni kurulumda gerekmez: sema.sql ve yedek/catigunes_web.sql bunu icerir.
-- net_alan ve dil guncellemelerinden sonra calistirilir. Tekrar calistirmak zararsizdir.
--
-- Calistirma:
--   docker cp guncelleme_v_cati_hazir.sql catigunes_db:/tmp/g.sql
--   docker exec catigunes_db psql -U postgres -d catigunes_web -v ON_ERROR_STOP=1 -f /tmp/g.sql
-- Bu dosya sema.sql'deki gorunum tanimlarindan uretildi; sema degisirse yeniden uretin.
-- =====================================================================
BEGIN;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                 WHERE table_name = 'cati_sonuc' AND column_name = 'net_alan_m2') THEN
    RAISE EXCEPTION 'cati_sonuc.net_alan_m2 yok: once guncelleme_net_alan.py ciktisini calistirin (ya da kur.bat ile yeniden kurun)';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                 WHERE table_name = 'cati_aciklama' AND column_name = 'dil') THEN
    RAISE EXCEPTION 'cati_aciklama.dil yok: once guncelleme_aciklama_dil.sql calistirin (ya da kur.bat ile yeniden kurun)';
  END IF;
END $$;

-- eski gorunumler kaldirilir (v_cati duz gorunum ya da hazir kopya olabilir)
DO $$ BEGIN
  DROP VIEW IF EXISTS v_ozet;
  IF EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
             WHERE n.nspname = 'public' AND c.relname = 'v_cati' AND c.relkind = 'm') THEN
    DROP MATERIALIZED VIEW v_cati;
  ELSIF EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relname = 'v_cati' AND c.relkind = 'v') THEN
    DROP VIEW v_cati;
  END IF;
  DROP VIEW IF EXISTS v_cati_hesap;
END $$;

-- Her catinin en guncel hali + durum + siralar. Siralar yalniz durum = 'uygun' catilar arasinda.
-- v_cati_hesap hesabi yapar; site ve asistan hazir tutulan v_cati'yi okur (asagida).
CREATE VIEW v_cati_hesap AS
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
LEFT JOIN siralar r USING (cati_id);

-- v_cati: v_cati_hesap'in hazir (materialized) kopyasi, cati_id indeksli.
-- Siralar tum catilara gore hesaplandigi icin v_cati_hesap tek cati istense de hepsini isler
-- (~0,4 sn). Hazir kopyada bir cati istegi yalniz o satiri okur. Veri ya da yorum degisince
-- yenilenmelidir: REFRESH MATERIALIZED VIEW v_cati; (yukle.py ve aciklama_uret.py bunu yapar).
CREATE MATERIALIZED VIEW v_cati AS SELECT * FROM v_cati_hesap;
CREATE UNIQUE INDEX v_cati_cati_id ON v_cati (cati_id);
CREATE INDEX v_cati_sira_npv ON v_cati (sira_npv);

-- Bolge x tur toplamlari. Guc, uretim, yatirim ve NPV yalniz uygun catilardan.
CREATE VIEW v_ozet AS
SELECT bolge_kod, tur,
       count(*)                                            AS cati,
       count(*) FILTER (WHERE durum = 'uygun')             AS uygun_cati,
       count(*) FILTER (WHERE durum = 'uygun_degil')       AS uygun_degil_cati,
       count(*) FILTER (WHERE panel_durumu <> 'panel_yok') AS mevcut_ges_cati,
       round(sum(cati_alan_m2))                            AS cati_alan_m2,
       round(sum(uygun_alan_m2) FILTER (WHERE durum = 'uygun'))     AS uygun_alan_m2,
       round(sum(net_alan_m2) FILTER (WHERE durum = 'uygun'))       AS net_alan_m2,
       round(sum(kwp) FILTER (WHERE durum = 'uygun') / 1000, 2)     AS mwp,
       round(sum(kwh_yil) FILTER (WHERE durum = 'uygun') / 1e6, 2)  AS gwh_yil,
       round(sum(yatirim_tl) / 1e6, 1)                     AS yatirim_milyon_tl,
       round(sum(npv_tl) / 1e6, 1)                         AS npv_milyon_tl
FROM v_cati
GROUP BY bolge_kod, tur;

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sorgu_okur') THEN
    GRANT SELECT ON v_cati_hesap, v_cati, v_ozet TO sorgu_okur;
  END IF;
END $$;

COMMIT;
