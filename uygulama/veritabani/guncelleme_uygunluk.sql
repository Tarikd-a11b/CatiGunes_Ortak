-- =====================================================================
-- Guncelleme: uygunluk (Extra Trees) sutunlari (2026-11-29)
-- KARARLAR.md 27 Kasim 2026: uygulamada Extra Trees (uygun_et) kullanilir;
-- siralama, harita ve LLM aciklamalari bu sutuna gore yapilir.
-- Uygun olmayan catilarda NPV ve ekonomi alanlari bos birakilir.
-- Mevcut veriyi silmez. 25 Kasim dokumuyle kurulmus veritabanlarinda bir kez calistirilir
-- (yeni kurulumlar sema.sql ya da yedek dokumle zaten guncel gelir):
--   docker exec -i catigunes_db psql -U postgres -d catigunes_web -v ON_ERROR_STOP=1 < guncelleme_uygunluk.sql
-- =====================================================================
BEGIN;

ALTER TABLE cati_sonuc
    ADD COLUMN uygun            BOOLEAN,                 -- Extra Trees karari (uygun_et); eski taramalarda NULL
    ADD COLUMN p_uygun          NUMERIC(4,3) CHECK (p_uygun BETWEEN 0 AND 1),   -- p_uygun_et; tam_dolu'da NULL
    ADD COLUMN uygunluk_kaynagi TEXT CHECK (uygunluk_kaynagi IN ('model', 'kural_tam_dolu_GES')),
    ADD COLUMN cati_degil       BOOLEAN NOT NULL DEFAULT false;  -- etiketlemede cati olmadigi gorulen kayit

-- ekonomi alanlari yalniz uygun catilarda zorunlu; uygun olmayan ve cati olmayan kayitlarda bos
ALTER TABLE cati_sonuc DROP CONSTRAINT cati_sonuc_check3;
ALTER TABLE cati_sonuc ADD CONSTRAINT cati_sonuc_ekonomi_zorunlu CHECK (
    panel_durumu = 'tam_dolu' OR uygun IS FALSE OR cati_degil
    OR (geom_uygun IS NOT NULL AND yatirim_tl IS NOT NULL AND npv_tl IS NOT NULL
        AND geri_odeme_yil IS NOT NULL AND npv_p50 IS NOT NULL));
ALTER TABLE cati_sonuc ADD CONSTRAINT cati_sonuc_uygun_degilse_ekonomi_yok CHECK (
    (uygun IS NOT FALSE AND NOT cati_degil) OR (npv_tl IS NULL AND yatirim_tl IS NULL));

DROP VIEW v_ozet;
DROP VIEW v_cati;

-- Her catinin en guncel hali + durum + siralar. Siralar yalniz durum = 'uygun' catilar arasinda.
CREATE VIEW v_cati AS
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
       g.cati_alan_m2, g.uygun_alan_m2,
       g.kwp, g.kwh_yil, g.kwh_alt, g.kwh_ust,
       g.tarife_kr_kwh, g.yatirim_tl, g.npv_tl,
       round(g.npv_tl::numeric / nullif(g.kwp, 0)) AS npv_tl_kwp,
       g.geri_odeme_yil,
       g.npv_p10, g.npv_p50, g.npv_p90, g.p_npv_poz, g.ilk100_orani, g.grup_ilk_orani,
       r.sira_npv, r.sira_uretim, r.sira_npv_kwp, r.sira_grup,
       (a.cati_id IS NOT NULL AND a.sayilar_tutarli) AS aciklama_var,
       ST_PointOnSurface(g.geom) AS konum,
       g.geom, g.geom_uygun
FROM guncel g
JOIN cati c   USING (cati_id)
JOIN tarama t ON t.tarama_id = g.tarama_id
LEFT JOIN siralar r USING (cati_id)
LEFT JOIN cati_aciklama a ON a.cati_id = g.cati_id AND a.tarama_id = g.tarama_id;

-- Bolge x tur toplamlari. Guc, uretim, yatirim ve NPV yalniz uygun catilardan.
CREATE VIEW v_ozet AS
SELECT bolge_kod, tur,
       count(*)                                            AS cati,
       count(*) FILTER (WHERE durum = 'uygun')             AS uygun_cati,
       count(*) FILTER (WHERE durum = 'uygun_degil')       AS uygun_degil_cati,
       count(*) FILTER (WHERE panel_durumu <> 'panel_yok') AS mevcut_ges_cati,
       round(sum(cati_alan_m2))                            AS cati_alan_m2,
       round(sum(uygun_alan_m2) FILTER (WHERE durum = 'uygun'))     AS uygun_alan_m2,
       round(sum(kwp) FILTER (WHERE durum = 'uygun') / 1000, 2)     AS mwp,
       round(sum(kwh_yil) FILTER (WHERE durum = 'uygun') / 1e6, 2)  AS gwh_yil,
       round(sum(yatirim_tl) / 1e6, 1)                     AS yatirim_milyon_tl,
       round(sum(npv_tl) / 1e6, 1)                         AS npv_milyon_tl
FROM v_cati
GROUP BY bolge_kod, tur;

-- salt okunur sorgu kullanicisi yeniden olusan gorunumleri de okuyabilsin
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sorgu_okur') THEN
    GRANT SELECT ON v_cati, v_ozet TO sorgu_okur;
  END IF;
END $$;

COMMIT;
