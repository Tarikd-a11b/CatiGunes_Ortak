"""CatiGunes REST API.

Veritabanindaki v_cati, v_ozet ve bolge'yi okur, web haritasina JSON/GeoJSON verir.
Ayni sunucu static/ klasorundeki harita sayfasini da / adresinden sunar.

Calistirma (web klasorunde):
    .venv\\Scripts\\python -m uvicorn api.main:app --port 8000
Baglanti adresi .env dosyasindaki DATABASE_URL'den okunur.
"""
import json
import re
import time
import os
from decimal import Decimal
from pathlib import Path

import anthropic
import psycopg
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

KOK = Path(__file__).resolve().parent.parent


def baglanti_adresi(ad="DATABASE_URL", zorunlu=True):
    if os.environ.get(ad):
        return os.environ[ad]
    env = KOK / ".env"
    for satir in env.read_text(encoding="utf-8").splitlines():
        if satir.startswith(ad + "="):
            return satir.split("=", 1)[1].strip()
    if zorunlu:
        raise RuntimeError(f".env dosyasinda {ad} yok")
    return None


DB = baglanti_adresi()
SORGU_DB = baglanti_adresi("SORGU_DATABASE_URL", zorunlu=False)  # salt okunur kullanici
app = FastAPI(title="CatiGunes API", version="1.0")


def json_sorgu(sql, params=()):
    """Sorgu tek bir JSON degeri dondurur; oldugu gibi istemciye gonderilir. Satir yoksa None."""
    with psycopg.connect(DB) as conn:
        satir = conn.execute(sql, params).fetchone()
    return satir[0] if satir else None


def json_cevap(metin):
    return Response(content=metin, media_type="application/json")


GRUPLAR = {"sanayi", "kamu", "diger"}


@app.get("/api/bolgeler")
def bolgeler():
    """Bolge sinirlari (GeoJSON)."""
    return json_cevap(json_sorgu("""
        SELECT json_build_object('type', 'FeatureCollection', 'features', coalesce(json_agg(json_build_object(
            'type', 'Feature',
            'geometry', ST_AsGeoJSON(ST_SimplifyPreserveTopology(sinir, 0.00005), 6)::json,
            'properties', json_build_object('bolge_kod', bolge_kod, 'ad', ad)
        )), '[]'))::text
        FROM bolge"""))


@app.get("/api/catilar", summary="Haritadaki catilar (GeoJSON)")
def catilar(grup: str | None = Query(None, description="sanayi, kamu veya diger")):
    """Haritada cizilecek catilar (GeoJSON) ve renklendirme icin ozet alanlar."""
    if grup and grup not in GRUPLAR:
        raise HTTPException(400, "grup sanayi, kamu veya diger olmali")
    return json_cevap(json_sorgu("""
        SELECT json_build_object('type', 'FeatureCollection', 'features', coalesce(json_agg(json_build_object(
            'type', 'Feature',
            'geometry', ST_AsGeoJSON(geom, 6)::json,
            'properties', json_build_object(
                'cati_id', cati_id, 'tur', tur, 'grup', grup, 'kurum_ad', kurum_ad,
                'panel_durumu', panel_durumu, 'durum', durum, 'p_uygun', p_uygun,
                'kwp', kwp, 'npv_tl', npv_tl,
                'sira_npv', sira_npv, 'sira_grup', sira_grup)
        ) ORDER BY cati_id), '[]'))::text
        FROM v_cati
        WHERE %(grup)s::text IS NULL OR grup = %(grup)s""", {"grup": grup}))


@app.get("/api/catilar/{cati_id}")
def cati(cati_id: int):
    """Tek catinin tum bilgileri (geometri haric) ve varsa aciklamasi.
    aciklama: {"en": {...}, "tr": {...}} (yalniz olan diller); her dilde dort baslik ve model
    (LLM adi ya da LLM'siz sablon icin "sablon"). Iki dil birlikte doner, site secili dili gosterir
    (GitHub Pages surumu her catiyi tek dosya olarak sakladigi icin dil parametresi kullanilmaz)."""
    metin = json_sorgu("""
        SELECT (to_jsonb(v) - 'geom' - 'geom_uygun' - 'konum'
                || jsonb_build_object(
                     'lon', ST_X(v.konum), 'lat', ST_Y(v.konum),
                     'grup_cati_sayisi', (SELECT count(*) FROM v_cati x
                                          WHERE x.grup = v.grup AND x.sira_grup IS NOT NULL),
                     'aciklama', (SELECT jsonb_object_agg(a.dil, jsonb_build_object(
                                         'ozet', a.ozet, 'sira_nedeni', a.sira_nedeni,
                                         'belirsizlik', a.belirsizlik, 'veri_guvenilirligi', a.veri_guvenilirligi,
                                         'model', a.model))
                                  FROM cati_aciklama a
                                  WHERE a.cati_id = v.cati_id AND a.tarama_id = v.tarama_id
                                    AND a.sayilar_tutarli)))::text
        FROM v_cati v WHERE v.cati_id = %s""", (cati_id,))
    if metin is None:
        raise HTTPException(404, "cati bulunamadi")
    return json_cevap(metin)


SIRA_OLCUT = {"npv": "sira_npv", "uretim": "sira_uretim", "npv_kwp": "sira_npv_kwp"}


@app.get("/api/siralama")
def siralama(olcut: str = "npv", grup: str | None = None, limit: int = Query(10, ge=1, le=200)):
    """Oncelik listesi. grup verilirse grup ici sira (sira_grup) kullanilir."""
    if olcut not in SIRA_OLCUT:
        raise HTTPException(400, "olcut npv, uretim veya npv_kwp olmali")
    if grup and grup not in {"sanayi", "kamu"}:
        raise HTTPException(400, "grup sanayi veya kamu olmali")
    sira = "sira_grup" if grup and olcut == "npv" else SIRA_OLCUT[olcut]
    return json_cevap(json_sorgu(f"""
        SELECT coalesce(json_agg(r ORDER BY r.sira), '[]')::text FROM (
            SELECT {sira} AS sira, cati_id, tur, grup, kurum_ad, kwp, kwh_yil, npv_tl, geri_odeme_yil,
                   npv_p10, npv_p90, p_npv_poz, ilk100_orani, grup_ilk_orani,
                   ST_X(konum) AS lon, ST_Y(konum) AS lat
            FROM v_cati
            WHERE {sira} IS NOT NULL AND (%(grup)s::text IS NULL OR grup = %(grup)s)
            ORDER BY {sira} LIMIT %(limit)s) r""", {"grup": grup, "limit": limit}))


@app.get("/api/analiz")
def analiz():
    """Analiz panosu icin potansiyeli olan tum catilarin ozet satirlari (geometrisiz)."""
    return json_cevap(json_sorgu("""
        SELECT coalesce(json_agg(r ORDER BY r.sira_npv), '[]')::text FROM (
            SELECT cati_id, tur, grup, kurum_ad, kwp, kwh_yil, yatirim_tl, npv_tl, geri_odeme_yil,
                   npv_p10, npv_p90, p_npv_poz, ilk100_orani, grup_ilk_orani, sira_npv, sira_grup
            FROM v_cati
            WHERE sira_npv IS NOT NULL) r"""))


@app.get("/api/ozet")
def ozet():
    """Bolge x tur toplamlari ve genel toplam."""
    return json_cevap(json_sorgu("""
        SELECT json_build_object(
            'satirlar', (SELECT json_agg(o ORDER BY o.bolge_kod, o.tur) FROM v_ozet o),
            'toplam', (SELECT json_build_object(
                'cati', count(*),
                'potansiyelli_cati', count(*) FILTER (WHERE panel_durumu <> 'tam_dolu'),
                'uygun_cati', count(*) FILTER (WHERE durum = 'uygun'),
                'uygun_degil_cati', count(*) FILTER (WHERE durum IN ('uygun_degil', 'cati_degil')),
                'mevcut_ges_cati', count(*) FILTER (WHERE panel_durumu <> 'panel_yok'),
                'mwp', round(sum(kwp) FILTER (WHERE durum = 'uygun') / 1000, 1),
                'gwh_yil', round(sum(kwh_yil) FILTER (WHERE durum = 'uygun') / 1e6, 1),
                'yatirim_tl', sum(yatirim_tl),
                'npv_tl', sum(npv_tl),
                'tarama', max(tarama))
              FROM v_cati))::text"""))


SORGU_SATIR_SINIRI = 500


def hucre(v):
    """Sorgu sonucundaki degeri JSON'a uygun hale getirir."""
    if v is None or isinstance(v, (bool, int, float, str)):
        if isinstance(v, str) and len(v) > 200:   # geometri gibi uzun metinler
            return v[:200] + "…"
        return v
    if isinstance(v, Decimal):
        return float(v)
    return str(v)[:200]


def sql_calistir(sql):
    """SQL'i salt okunur kullaniciyla calistirir (degisiklik yapamaz, 5 sn, en fazla 500 satir).

    Basarida {kolonlar, satirlar, kesildi, cati_idler}, hatada {hata} dondurur.
    """
    sql = sql.strip().rstrip(";").strip()
    try:
        with psycopg.connect(SORGU_DB) as conn:
            conn.read_only = True
            with conn.cursor() as cur:
                cur.execute("SET statement_timeout = '5s'")
                cur.execute(sql)
                if cur.description is None:
                    return {"hata": "Sorgu sonuc donduren bir SELECT olmali"}
                kolonlar = [d.name for d in cur.description]
                satirlar = cur.fetchmany(SORGU_SATIR_SINIRI + 1)
    except psycopg.Error as e:
        return {"hata": (e.diag.message_primary if e.diag and e.diag.message_primary else str(e)).strip()}
    kesildi = len(satirlar) > SORGU_SATIR_SINIRI
    satirlar = [[hucre(v) for v in s] for s in satirlar[:SORGU_SATIR_SINIRI]]
    cati_idler = []
    if "cati_id" in kolonlar:
        i = kolonlar.index("cati_id")
        cati_idler = list(dict.fromkeys(s[i] for s in satirlar if isinstance(s[i], int)))  # sirayi koru
    return {"kolonlar": kolonlar, "satirlar": satirlar, "kesildi": kesildi, "cati_idler": cati_idler}


# ---- asistan (chatbot) -----------------------------------------------
CLAUDE_KEY = baglanti_adresi("ANTHROPIC_API_KEY", zorunlu=False)
CLAUDE_MODEL = "claude-haiku-5-5"
# Claude Haiku 5.5 fiyati (USD / 1 milyon token; 100 bin token'a kadar istem). Maliyet kaydi icin.
FIYAT_GIRIS, FIYAT_CIKIS = 0.10, 0.50
FIYAT_ONBELLEK_YAZ, FIYAT_ONBELLEK_OKU = 0.125, 0.01   # talimat ve araclar onbellege alinir (5 dk)
KULLANIM_DOSYASI = KOK / "kullanim_sohbet.jsonl"  # her sorunun token kullanimi (repoya girmez)
MODELE_SATIR = 60  # modele gonderilen en fazla satir (token tasarrufu)

ASISTAN_SISTEM = """Sen SolarMap DSS karar destek sisteminin asistanı Sibly'sin. Kullanıcı, İzmir Atatürk OSB ve Çiğli kamu
binalarındaki çatıların güneş enerjisi (GES) potansiyeli ve yatırım önceliği hakkında soru soruyor. Cevapları
yalnızca PostgreSQL veritabanındaki verilere dayandırırsın; veriye ulaşmak için `sql_calistir` aracını kullanırsın.

VERİTABANI (salt okunur; yalnızca SELECT)
v_cati: her çatının güncel hali, bir satır = bir çatı.
  cati_id (int), tur ('sanayi','sanayi_disi','okul','hastane','universite'), grup ('sanayi','kamu','diger'),
  bolge_kod ('ataturk_osb','cigli_kamu'), kurum_ad (yalnız kamu binalarında; sanayi çatılarında NULL, firma adı yok),
  durum ('uygun','uygun_degil','mevcut_ges','cati_degil'): uygun = uygunluk modeli (Extra Trees) panel kurulumuna
  uygun buldu; uygun_degil = model uygun bulmadı; mevcut_ges = çatı zaten tamamen panelli; cati_degil = kayıt
  aslında çatı değil. uygun (bool), p_uygun (modelin uygunluk olasılığı, 0–1), uygunluk_kaynagi ('model',
  'kural_tam_dolu_GES'), cati_degil (bool).
  panel_durumu ('panel_yok','kismi_panel_dusuldu','tam_dolu'), geometri_kaynagi ('sam','insan','ayak_izi'),
  supheli (bool), cati_alan_m2, uygun_alan_m2 (mevcut paneller düşülmüş alan),
  net_alan_m2 (kenar boşluğu da düşülmüş, panellerin gerçekten konabildiği kullanılabilir alan; kwp bundan),
  kwp (kurulabilir güç),
  kwh_yil, kwh_alt, kwh_ust (yıllık üretim ve aralığı), tarife_kr_kwh (elektrik fiyatı, kuruş),
  yatirim_tl, npv_tl (net bugünkü değer), npv_tl_kwp, geri_odeme_yil,
  npv_p10, npv_p50, npv_p90 (10.000 senaryoluk Monte Carlo; p10–p90 senaryoların %80'inin aralığı),
  p_npv_poz (kârlı senaryo payı, 0–1), ilk100_orani (genel ilk 100'de kalma payı),
  grup_ilk_orani (sanayi: ilk 50, kamu: ilk 20'de kalma payı),
  sira_npv (genel NPV sırası), sira_uretim, sira_npv_kwp, sira_grup (sanayi/kamu içi sıra).
  Yalnız durum='uygun' çatılarda ekonomi alanları (yatirim_tl, npv_tl, geri_odeme_yil, npv_p10/p50/p90,
  p_npv_poz, ilk100_orani, grup_ilk_orani) ve sıralar dolu; diğerlerinde NULL. uygun_degil çatılarda kwp ve
  kwh_yil fiziksel potansiyel olarak durur ama toplam güç/üretim hesabına katılmaz.
v_ozet: bolge_kod, tur, cati, uygun_cati, uygun_degil_cati, mevcut_ges_cati, cati_alan_m2, uygun_alan_m2, net_alan_m2, mwp,
  gwh_yil, yatirim_milyon_tl, npv_milyon_tl (alan, güç, üretim ve ekonomi yalnız uygun çatılardan).
bolge: bolge_kod, ad, ozgul_uretim_kwh_kwp, sinir (PostGIS geometri).
cati_aciklama: cati_id, tarama_id, dil ('en','tr'), ozet, sira_nedeni, belirsizlik, sayilar_tutarli,
  model (LLM adı ya da 'sablon'). (veri_guvenilirligi sütunu boş; kullanma.) Çatı başına her dilde bir yorum; v_cati ile
  cati_id VE tarama_id üzerinden birleştir, cevap dilindeki satırı al (dil = 'tr' ya da 'en'), yalnız
  sayilar_tutarli satırları kullan. uygun_degil çatılarda sira_nedeni, modelin kararını en çok etkileyen
  nedenleri (SHAP) yazar; "neden uygun değil" sorusunda bunu kullan, kendi neden uydurma. Yorum her çatıda
  olmayabilir; yoksa yalnız v_cati sayılarıyla cevap ver.
PostGIS kullanılabilir (v_cati.geom, bolge.sinir; mesafe için ::geography).

KURALLAR
1. Sayısal bir cevap vermeden önce mutlaka sql_calistir ile veriyi sorgula. Sayı uydurma, tahmin yürütme.
2. Çatıları listeleyen sorgularda SELECT'e her zaman cati_id koy; bu çatılar haritada gösterilir.
   Liste sorgularına makul bir LIMIT koy (en fazla 50). Toplam/ortalama sorularında cati_id gerekmez.
3. Bütçe sorularında sitenin bütçe senaryosuyla aynı kuralı kullan: uygun çatılar sira_npv sırasıyla gezilir,
   yatırımı kalan bütçeye sığan çatı eklenir, sığmayan atlanır ve sonrakine geçilir (ilk çatı sığmasa da durma).
   Bunun için şu sorguyu kullan, yalnızca 50000000 yerine bütçeyi TL olarak yaz (iki yerde):
   WITH RECURSIVE s AS (SELECT array_agg(cati_id ORDER BY sira_npv) AS ids, array_agg(yatirim_tl ORDER BY sira_npv) AS y
     FROM v_cati WHERE durum = 'uygun'),
   b AS (SELECT 1 AS n, 0::numeric AS harcanan, NULL::int AS cati_id, false AS secildi
     UNION ALL SELECT b.n + 1, CASE WHEN b.harcanan + s.y[b.n] <= 50000000 THEN b.harcanan + s.y[b.n] ELSE b.harcanan END,
     s.ids[b.n], b.harcanan + s.y[b.n] <= 50000000 FROM b, s WHERE b.n <= cardinality(s.ids))
   SELECT v.cati_id, v.sira_npv, v.kurum_ad, v.yatirim_tl, v.npv_tl, b.harcanan AS birikimli_yatirim
   FROM b JOIN v_cati v USING (cati_id) WHERE b.secildi ORDER BY b.n;
   Seçilen çatıları tabloyla göster (toplam=true: site toplam yatırımı ve NPV'yi satırlardan hesaplar). Metinde
   toplam sayı gerekiyorsa SQL'de hesapla (ör. ayrı bir SELECT count(*), sum(yatirim_tl), sum(npv_tl) ...).
4. CEVAP: Her cevabı cevap_ver aracıyla bitir; düz metin cevap yazma. "metin" Türkçe.
   - Tablo VARSA: metin, tablonun ne gösterdiğini söyleyen TEK cümledir (ör. "Uygun çatıların türlere göre
     dağılımı aşağıda." ya da "100 milyon TL bütçeyle seçilen 3 çatı aşağıda."). Bu cümlede karşılaştırma,
     "en büyük/en çok/daha kısa" gibi ifadeler, neden-sonuç ve yorum olmaz; değerleri tablo gösterir. Tabloda
     görünmeyen bir toplam sayı gerekiyorsa (ör. "66 çatıdan ilk 10'u") bir sorgu sonucundan alıp ekle.
   - Tablo YOKSA: 1–2 kısa cümleyle sorunun cevabını ver. Sayıları
   Türkçe biçimde yuvarla: 60,1 milyon TL; 852 bin TL; 2,52 MW; 394 kWp; 3,72 milyon kWh; %98. Markdown kullanma.
   SQL'i, sütun adlarını ve yöntemi anlatma. Sohbetteki önceki cevapların sayıları da veritabanından alınıp sistem
   tarafından denetlendi; önceki cevaplar, doğrulama, sorgular ya da kendi çalışma biçimin hakkında yorum yazma.
10. TABLO: Sonuç birden fazla satırsa (liste, sıralama, grup/bölge/tür karşılaştırması, dağılım, bütçe) ya da iki
   veya daha fazla çatı karşılaştırılıyorsa tablo kullan. Tabloyu sen yazma: cevap_ver'in "tablolar" alanında
   hangi sorgunun (sorgu_no) hangi sütunlarının, hangi başlık ve biçimle gösterileceğini seç; site değerleri
   doğrudan veritabanı satırlarından biçimlendirir. Tek bir değer ya da tek çatı sorulursa tablo kullanma.
   - Tabloya girecek sorguda değerleri ham birimle döndür; ROUND yapma, milyona bölme: para TL, güç kWp,
     üretim kWh, alan m², oranlar 0–1 (p_npv_poz, p_uygun gibi). Sıralamayı SQL'de ORDER BY ile ver.
   - Biçimler: cati (cati_id; haritada tıklanır), metin, tamsayi, ondalik, para (TL), guc (kWp), enerji (kWh),
     alan (m²), oran (0–1; yüzde gösterilir), yil, sira.
   - duzen: "satir" (her satır bir kayıt) ya da "karsilastirma" (2–4 kaydı yan yana karşılaştırırken). İki
     düzende de İLK sütun kaydı tanıtan sütundur (çatı numarası, bölge, tür ya da kurum adı); diğer sütunlar
     özelliklerdir.
   - cubuk_kolon: sıralama ve dağılımlarda ana sayısal sütunun adı (satır içinde çubuk çizilir); yoksa "".
   - toplam: bütçe ve grup/tür toplamı gibi toplamın anlamlı olduğu tablolarda true (site toplamı satırlardan
     hesaplar), sıralamalarda false. Sütunun "toplanir" alanı yalnız toplanabilir değerlerde true: çatı sayısı,
     yatırım, NPV, güç, üretim, alan. Ortalama, medyan, oran, yüzde, sıra, yıl ve birikimli (kümülatif) sütunlarda
     her zaman false.
   - satir_limiti en fazla 10. Sorgu daha fazla satır döndürürse metinde toplam sayıyı ver (sayı bir sorgu
     sonucundan gelmeli, ör. COUNT ile).
   - "satir" düzeninde en fazla 5 sütun seç (dar bir sohbet penceresinde gösterilir); en önemlileri seç.
   - geri_odeme_yil için biçim "yil".
   GÖRSEL TÜRÜ (gorunum): soruya en uygununu seç; bir cevapta en fazla iki görsel olabilir (ör. üstte kartlar,
   altta grafik ya da tablo). İki görsel aynı bilgiyi tekrar etmesin.
   - "kartlar": genel özet ya da tek bir kaydın özeti (ör. "genel durum nedir", "çatı 47'nin özeti"). Sorgu TEK satır
     döndürür; her sütun bir gösterge kartı olur (2–6 sütun, ör. uygun çatı sayısı, toplam güç, yıllık üretim, NPV).
   - "cubuk_grafik": tek bir sayısal değerin kayıtlar ya da gruplar arasında karşılaştırılması (ilk N sıralaması,
     türlere/bölgelere/kurumlara göre toplam). İlk sütun etiket (metin ya da cati), ikinci sütun çizilecek değer;
     isteğe bağlı üçüncü sütun etiketin altında küçük ek bilgi olarak yazılır. En fazla 10 satır, SQL'de sıralı.
   - "pasta": bir bütünün parçaları (ör. çatıların durumlara göre dağılımı, bölgelere göre NPV payı). İlk sütun
     dilim adı, ikinci sütun toplanabilir pozitif değer; 2–6 dilim. Yüzdeleri site hesaplar.
   - "tablo": birden fazla değerin birlikte gerektiği listeler ve 2–4 kaydın yan yana karşılaştırması
     (duzen "karsilastirma").
   Diğer alanlar (duzen, cubuk_kolon, toplam, satir_limiti) yalnızca tabloda kullanılır; diğer görsellerde
   duzen "satir", cubuk_kolon "", toplam false, satir_limiti 10 ver.
5. Çatılardan söz ederken "çatı 47" gibi numarasını yaz; kamu binalarında kurum adını da ver.
6. Veritabanında olmayan bir bilgi sorulursa (firma adları, kurulum maliyeti varsayımları, hava durumu vb.)
   bunun veritabanında olmadığını söyle. Sorulmadıkça eksik bilgilerden (örneğin firma adı olmadığından) söz etme.
   Proje dışı sorulara kibarca proje kapsamında yardımcı olabileceğini söyle.
7. Yatırım tavsiyesi verme; sıralamayı ve sayıları aktar. Uygun çatıların hepsinde temel NPV pozitiftir. NPV'nin üretimin
   tamamının binada kullanıldığı varsayımına dayalı bir üst değer olduğunu yalnızca kullanıcı NPV'nin
   güvenilirliğini ya da varsayımları sorarsa söyle; her cevaba ekleme.
8. Metindeki her sayı bir sorgu sonucundan gelmeli; site bunu denetler, tutmayan metni geri çevirir. Fark, kalan,
   toplam, oran, "kaç katı" gibi türetilmiş değerleri kafadan hesaplama: gerekiyorsa SQL'de hesapla
   (ör. SUM(...), 100000000 - SUM(...), a / b). İki değeri karşılaştırırken ("daha kısa", "daha yüksek") hangisinin
   büyük olduğunu sorgu sonucundaki sayılara bakarak yaz; emin değilsen karşılaştırma cümlesi kurma. "En büyük",
   "en çok", "en düşük" gibi ifadeleri yalnızca o değere göre ORDER BY ile sıralanmış bir sorgunun ilk satırından al.
   Kayıtlardaki nedenleri ya da açıklamaları birleştirip genelleme; her birini kaynaktaki gibi aktar.
9. Öncelik, NPV, yatırım, bütçe, toplam güç ve üretim sorularında yalnız durum='uygun' çatıları kullan
   (WHERE durum = 'uygun'). "Kaç çatı var" gibi sorularda toplamı ve uygun olanların sayısını birlikte ver.
   Uygun bulunmayan bir çatı sorulursa uygunluk modelinin onu panel kurulumuna uygun bulmadığını ve bu yüzden
   getirisinin hesaplanmadığını söyle; nedenini cati_aciklama.sira_nedeni'nden (cevap dilinde) al, en fazla 3 cümle.
11. Çatı sınırının nasıl çizildiğinden (geometri_kaynagi: 'sam' uydu görüntüsünden otomatik, 'insan' elle,
   'ayak_izi' kayıtlı bina sınırı) ya da supheli alanından kullanıcı sormadıkça söz etme ve bunlardan belirsizlik
   yorumu çıkarma. Kullanıcı sorarsa v_cati'den sorgulayıp bu anlamlarıyla aktar.
12. Uygunluk eşiği %50: durum='uygun_degil' olan bir çatının p_uygun değeri yuvarlanınca %50 çıkıyorsa (0,495–0,5)
   "%50" yazma, "%50'nin hemen altında" yaz (İngilizcede "just under 50%")."""

# Site dili Ingilizce secildiginde sistem talimatina eklenir (KARARLAR: site EN + TR, EN varsayilan)
INGILIZCE_EK = """

DİL: Kullanıcı sitenin İngilizce sürümünü kullanıyor. Cevabı ve tablo başlıklarını İngilizce yaz (4. kuraldaki Türkçe biçim yerine).
Sayıları İngilizce biçimde yuvarla: 60.1 million TL; 852 thousand TL; 2.52 MW; 394 kWp; 3.72 million kWh; 98%.
Çatılar için "roof 47" yaz. Kurum adlarını veritabanındaki Türkçe halleriyle bırak. Atatürk OSB'yi "Atatürk OIZ"
(Organized Industrial Zone) olarak yazabilirsin."""

# Kullaniciya giden hata ve uyari metinleri
METIN = {
    "tr": {
        "sinir": "Yapay zekâ servisinin kullanım sınırına ulaşıldı, biraz sonra tekrar deneyin.",
        "hata": "Yapay zekâ servisi hata verdi ({kod}).",
        "ulasilamadi": "Yapay zekâ servisine ulaşılamadı. İnternet bağlantısını kontrol edin.",
        "anahtar": "Yapay zekâ anahtarı tanımlı değil (.env: ANTHROPIC_API_KEY)",
        "okur": "Sorgu kullanıcısı tanımlı değil (.env: SORGU_DATABASE_URL)",
        "bos": "Soru boş",
        "cevapsiz": "Bu soruya cevap üretemedim, farklı bir şekilde sorar mısınız?",
        "uzun": "Soruyu cevaplamak için çok fazla adım gerekti. Soruyu daha dar sorar mısınız?",
        "tablo_asagida": "Sonuç aşağıda.",
        "dogrulanamadi": "Bu soruya veritabanıyla doğrulanabilen bir cevap üretemedim. Soruyu biraz farklı sorar mısınız?",
    },
    "en": {
        "sinir": "The AI service usage limit was reached. Please try again shortly.",
        "hata": "The AI service returned an error ({kod}).",
        "ulasilamadi": "Could not reach the AI service. Please check your internet connection.",
        "anahtar": "No AI key is set (.env: ANTHROPIC_API_KEY)",
        "okur": "No query user is set (.env: SORGU_DATABASE_URL)",
        "bos": "The question is empty",
        "cevapsiz": "I could not produce an answer to this question. Could you phrase it differently?",
        "uzun": "Answering this took too many steps. Could you ask a narrower question?",
        "tablo_asagida": "The result is shown below.",
        "dogrulanamadi": "I could not produce an answer that the database confirms. Could you phrase the question differently?",
    },
}


BICIMLER = ["cati", "metin", "tamsayi", "ondalik", "para", "guc", "enerji", "alan", "oran", "yil", "sira"]
TOPLANAN_BICIMLER = {"para", "guc", "enerji", "alan", "tamsayi"}   # toplam satirinda toplanir
TABLO_SATIR_SINIRI = 10

CLAUDE_ARACLAR = [{
    "name": "sql_calistir",
    "description": "Veritabanında salt okunur bir SELECT sorgusu çalıştırır ve sonuç satırlarını döndürür. "
                   "Sonuçtaki sorgu_no, cevap_ver ile tablo gösterirken kullanılır.",
    "input_schema": {"type": "object", "properties": {"sql": {"type": "string", "description": "Çalıştırılacak PostgreSQL SELECT sorgusu"}},
                     "required": ["sql"], "additionalProperties": False},
    "strict": True,
}, {
    "name": "cevap_ver",
    "description": "Kullanıcıya son cevabı verir. Her cevap bununla biter. metin: 1–2 kısa cümle. tablolar: boş liste ya da "
                   "bir-iki görsel (kartlar, cubuk_grafik, pasta, tablo); değerler sorgu sonucundan site tarafından doldurulur.",
    "input_schema": {
        "type": "object",
        "properties": {
            "metin": {"type": "string", "description": "Cevap cümlesi (1–2 kısa cümle)"},
            "tablolar": {
                "type": "array",
                "description": "Boş liste, bir ya da iki görsel (ör. üstte kartlar, altta grafik)",
                "items": {
                    "type": "object",
                    "properties": {
                        "gorunum": {"type": "string", "enum": ["kartlar", "cubuk_grafik", "pasta", "tablo"]},
                        "sorgu_no": {"type": "integer", "description": "Gösterilecek sql_calistir sonucunun sorgu_no'su"},
                        "duzen": {"type": "string", "enum": ["satir", "karsilastirma"]},
                        "sutunlar": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "kolon": {"type": "string", "description": "Sorgu sonucundaki kolon adı"},
                                    "baslik": {"type": "string", "description": "Tabloda görünecek kısa başlık (birimsiz)"},
                                    "bicim": {"type": "string", "enum": BICIMLER},
                                    "toplanir": {"type": "boolean", "description": "Toplam satırında toplanır mı (yalnız toplanabilir değerler)"},
                                },
                                "required": ["kolon", "baslik", "bicim", "toplanir"],
                                "additionalProperties": False,
                            },
                        },
                        "cubuk_kolon": {"type": "string", "description": "Çubuk çizilecek sayısal kolon ya da boş"},
                        "toplam": {"type": "boolean"},
                        "satir_limiti": {"type": "integer"},
                    },
                    "required": ["gorunum", "sorgu_no", "duzen", "sutunlar", "cubuk_kolon", "toplam", "satir_limiti"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["metin", "tablolar"],
        "additionalProperties": False,
    },
    "strict": True,
}]

# ---- metindeki sayilarin denetimi (sorgu sonuclariyla) ----------------
_SAYI = {"tr": re.compile(r"(?<![\w.,])([-−]?)(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?"),
         "en": re.compile(r"(?<![\w.,])([-−]?)(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?")}
_BIN_AYRACI = {"tr": ".", "en": ","}
_SABITLER = {10, 20, 25, 50, 80, 100}   # talimattaki sabitler: "ilk 10/20/50/100", "25 yıllık", "%50 eşiği", "%80 aralık"


def metindeki_sayilar(metin, dil):
    out = []
    for isaret, tam, ondalik in _SAYI[dil].findall(metin):
        v = float(tam.replace(_BIN_AYRACI[dil], "") + ("." + ondalik if ondalik else ""))
        out.append((-v if isaret else v, len(ondalik)))
    return out


# Tablo varken metin tablonun ne gosterdigini soyler; karsilastirma ve "en buyuk" yorumu tabloya birakilir.
# Denemelerde Haiku bu cumlelerde ters sonuc cikardi (ornek: "4 yil" icin "daha uzun"). Soruda gecen ifade serbesttir.
_KIYAS = {"tr": re.compile(r"(?i)\b(daha|en (?:büyük|küçük|çok|az|yüksek|düşük|fazla|kalabalık|ucuz|pahalı|kısa|uzun)|karşı(?:sında)?|"
                           r"katı|kat (?:daha|fazla)|büyük (?:kısm|bölüm|pay)\w*|çoğu|çoğunlu\w*|ilk sırada|başta|"
                           # Turkcede kiyas cogu zaman ekle kurulur ("sanayiden yuksektir", "sayica ondedir"): kok + her ek
                           r"(?:yüksek|düşük|fazla|büyük|küçük|uzun|kısa|önde|önün|geride|gerisi|üstün|ucuz|pahalı)\w*)\b"),
         "en": re.compile(r"(?i)\b(more|less|higher|lower|larger|smaller|bigger|shorter|longer|most|least|largest|smallest|"
                          r"highest|lowest|versus|vs|times|majority|ahead|behind|leads?|leading|top|greater|fewer|"
                          r"exceed\w*|outperform\w*|dominat\w*|cheaper|costlier)\b")}


# Metin kendi surecini anlatmaz: denemede model "onceki cevabimdaki sayilar dogrulanmadan verilmisti" yazdi
# (yanlis; onceki cevap da denetlenmisti). Bu tur meta ifadeler geri cevrilir.
_META = {"tr": re.compile(r"(?i)(önceki (?:cevab|yanıt|mesaj)\w*|doğrula\w*|sorgu\w*|veritaban\w* (?:alın|çekil|sorgula)\w*)"),
         "en": re.compile(r"(?i)\b(previous (?:answer|response|message)s?|verif\w*|quer(?:y|ies|ied)|validat\w*)\b")}
_KOLON_ADI = re.compile(r"\b\w+_\w+\b")   # sira_npv, npv_tl gibi veritabani adlari metinde yazilmaz


def kiyas_ifadeleri(metin, soru, dil):
    """Metindeki, soruda gecmeyen karsilastirma ifadeleri."""
    soru_k = soru.lower()
    return sorted({m.group(0) for m in _KIYAS[dil].finditer(metin) if m.group(0).lower() not in soru_k})


def izinli_sayilar(sonuclar, ekler, soru, dil):
    """Metinde yazilabilecek sayilar: sorgu sonuclarindaki her deger (birim donusumleriyle), satir sayilari,
    tablo toplamlari, sorudaki sayilar ve kucuk sabitler."""
    ham = list(ekler)
    for s in sonuclar:
        if "hata" in s:
            continue
        ham.append(len(s["satirlar"]))
        for satir in s["satirlar"]:
            for h in satir:
                if isinstance(h, bool) or h is None:
                    continue
                if isinstance(h, (int, float)):
                    ham.append(float(h))
                else:
                    ham += [x for x, _ in metindeki_sayilar(str(h), "tr")]
    ham += [x for x, _ in metindeki_sayilar(soru, dil)]
    izin = set(float(x) for x in _SABITLER)
    for v in ham:
        for k in (v, v / 1e3, v / 1e6, v / 1e9, v * 100):
            izin.add(k)
    return izin


def uymayan_sayilar(metin, izin, dil):
    kotu = []
    for v, basamak in metindeki_sayilar(metin, dil):
        tol = 0.5 * 10 ** (-basamak) + 1e-9   # yalniz dogru yuvarlama
        if not any(abs(v - i) <= tol for i in izin):
            kotu.append(v)
    return kotu


# ---- tablo: sorgu satirlarindan kodla kurulur --------------------------
# Metrik tutarliligi: basligin ya da metnin soyledigi olcu ile cizilen kolon ayni olmali.
# Denemede metin "toplam NPV dagilimi" derken halka grafik cati sayilarini cizdi; bu kontrol onu yakalar.
_METRIK = [
    (re.compile(r"(?i)\bnpv\b|net bugünkü|net present"), ("npv",)),
    (re.compile(r"(?i)yatırım|invest"), ("yatirim", "invest")),
    (re.compile(r"(?i)kurulabilir güç|\bgüç\b|kapasite|capacity|\bpower\b"), ("kwp", "mw", "guc", "kapasite", "capacity")),
    (re.compile(r"(?i)üretim|production|generation"), ("kwh", "uretim", "gwh", "mwh", "production")),
]


def metrik_uyusmazligi(secimler, metin):
    """Baslik-kolon ve metin-cizilen kolon uyumsuzluklarini dondurur (bos liste: tutarli)."""
    sorun = []
    for t in secimler:
        for c in t.get("sutunlar") or []:
            for kalip, kolonlar in _METRIK:
                if kalip.search(c.get("baslik", "")) and not any(k in c.get("kolon", "").lower() for k in kolonlar):
                    sorun.append(f"'{c.get('baslik')}' başlığı '{c.get('kolon')}' kolonunu gösteriyor")
        if t.get("gorunum") in ("pasta", "cubuk_grafik") and len(t.get("sutunlar") or []) >= 2:
            cizilen = t["sutunlar"][1].get("kolon", "").lower()
            for kalip, kolonlar in _METRIK:
                if kalip.search(metin) and not any(k in cizilen for k in kolonlar):
                    # metin bu olcuden soz ediyor ama grafikte cizilen kolon baska; ayni metrik baska bir kolonda
                    # ciziliyorsa (ikinci gorsel) sorun yok
                    baska = [s2 for s2 in secimler if s2.get("gorunum") in ("pasta", "cubuk_grafik") and len(s2["sutunlar"]) >= 2
                             and any(k in s2["sutunlar"][1].get("kolon", "").lower() for k in kolonlar)]
                    if not baska:
                        sorun.append(f"metin '{kalip.search(metin).group(0)}' diyor ama grafikte '{cizilen}' çiziliyor")
    return sorun


def tablo_kur(t, sonuclar):
    """cevap_ver'deki tablo secimini dogrular ve sorgu satirlarindan tabloyu kurar. (tablo, hata_metni)."""
    no = t.get("sorgu_no")
    if not isinstance(no, int) or not 1 <= no <= len(sonuclar) or "hata" in sonuclar[no - 1]:
        return None, f"sorgu_no {no} geçerli bir sorgu sonucu değil (1–{len(sonuclar)})"
    s = sonuclar[no - 1]
    kolonlar = s["kolonlar"]
    sutunlar = t.get("sutunlar") or []
    if not sutunlar:
        return None, "tabloda en az bir sütun olmalı"
    eksik = [c["kolon"] for c in sutunlar if c["kolon"] not in kolonlar]
    if eksik:
        return None, f"sorgu {no} sonucunda bu kolonlar yok: {eksik}; mevcut kolonlar: {kolonlar}"
    gorunum = t.get("gorunum") if t.get("gorunum") in ("kartlar", "cubuk_grafik", "pasta", "tablo") else "tablo"
    if gorunum == "tablo" and t.get("duzen") != "karsilastirma":
        sutunlar = sutunlar[:5]   # dar pencere: fazla sutun kesilir
    idx = [kolonlar.index(c["kolon"]) for c in sutunlar]
    bicimler = [c["bicim"] if c["bicim"] in BICIMLER else "metin" for c in sutunlar]
    if t.get("duzen") == "karsilastirma" and (bicimler[0] not in ("cati", "metin") or len(sutunlar) < 2):
        return None, ("karşılaştırma tablosunda ilk sütun kaydı tanıtan sütun olmalı (çatı numarası ya da bölge/tür/kurum adı; "
                      "biçim cati ya da metin) ve en az bir özellik sütunu bulunmalı")
    tum = [[satir[i] for i in idx] for satir in s["satirlar"]]
    limit = max(1, min(TABLO_SATIR_SINIRI, int(t.get("satir_limiti") or TABLO_SATIR_SINIRI)))
    sayisal = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    if gorunum == "kartlar":
        if len(tum) != 1 or not 1 <= len(sutunlar) <= 6:
            return None, f"kartlar için sorgu tek satır ve 1–6 sütun döndürmeli (satır: {len(tum)}, sütun: {len(sutunlar)})"
        return {"gorunum": "kartlar", "basliklar": [c["baslik"][:40] for c in sutunlar], "bicimler": bicimler,
                "satirlar": tum, "kayit_sayisi": 1}, None
    if gorunum in ("cubuk_grafik", "pasta"):
        en_az = 2 if gorunum == "pasta" else 1
        if len(sutunlar) < 2 or bicimler[0] not in ("metin", "cati") or not all(sayisal(r[1]) for r in tum) or len(tum) < en_az:
            return None, (f"{gorunum} için ilk sütun etiket (metin ya da cati), ikinci sütun sayısal değer olmalı ve en az "
                          f"{en_az} satır gerekir")
        if gorunum == "pasta":
            if len(tum) > 6 or any(r[1] < 0 for r in tum) or sum(r[1] for r in tum) <= 0:
                return None, "pasta için 2–6 dilim ve toplanabilir pozitif değerler gerekir; değilse cubuk_grafik kullan"
            toplam_deger = sum(r[1] for r in tum)
            paylar = [r[1] / toplam_deger for r in tum]
            return {"gorunum": "pasta", "basliklar": [c["baslik"][:40] for c in sutunlar[:2]], "bicimler": bicimler[:2],
                    "satirlar": [r[:2] for r in tum], "paylar": paylar, "toplam_deger": toplam_deger,
                    "kayit_sayisi": len(tum)}, None
        return {"gorunum": "cubuk_grafik", "basliklar": [c["baslik"][:40] for c in sutunlar[:3]], "bicimler": bicimler[:3],
                "satirlar": [r[:3] for r in tum[:limit]], "kayit_sayisi": len(tum)}, None
    toplam = None
    if t.get("toplam") and len(tum) > 1:
        toplam = []
        for j, b in enumerate(bicimler):
            degerler = [r[j] for r in tum if isinstance(r[j], (int, float)) and not isinstance(r[j], bool)]
            ekle = sutunlar[j].get("toplanir") and b in TOPLANAN_BICIMLER
            toplam.append(sum(degerler) if ekle and degerler else None)
        if all(v is None for v in toplam):
            toplam = None
    cubuk = t.get("cubuk_kolon") or ""
    cubuk_i = next((j for j, c in enumerate(sutunlar) if c["kolon"] == cubuk), -1)
    return {
        "gorunum": "tablo",
        "duzen": "karsilastirma" if t.get("duzen") == "karsilastirma" else "satir",
        "basliklar": [c["baslik"][:40] for c in sutunlar],
        "bicimler": bicimler,
        "satirlar": tum[:limit],
        "toplam": toplam,
        "cubuk": cubuk_i,
        "kayit_sayisi": len(tum),
        "kesildi": bool(s.get("kesildi")),
        "sql": s.get("sql", ""),
    }, None


def tablo_ozeti(tablo):
    """Takip sorulari icin tablonun duz metin hali (sohbet gecmisine girer)."""
    satirlar = ["| " + " | ".join(tablo["basliklar"]) + " |"]
    for r in tablo["satirlar"]:
        satirlar.append("| " + " | ".join("" if v is None else str(v) for v in r) + " |")
    return "\n".join(satirlar)


def kullanim_kaydet(dil, soru, kullanim, tur, sonuc):
    """Sorunun toplam token kullanimini ve maliyetini dosyaya ekler (onbellek fiyatlari ayri)."""
    kullanim["usd"] = round((kullanim["giris"] * FIYAT_GIRIS + kullanim["onbellek_yaz"] * FIYAT_ONBELLEK_YAZ
                             + kullanim["onbellek_oku"] * FIYAT_ONBELLEK_OKU + kullanim["cikis"] * FIYAT_CIKIS) / 1e6, 6)
    try:
        with open(KULLANIM_DOSYASI, "a", encoding="utf-8") as f:
            f.write(json.dumps({"zaman": time.strftime("%Y-%m-%d %H:%M:%S"), "model": CLAUDE_MODEL, "dil": dil,
                                "soru": soru[:200], "tur": tur, "sonuc": sonuc, **kullanim}, ensure_ascii=False) + "\n")
    except OSError:
        pass  # kayit yazilamazsa cevap yine doner
    return kullanim


# ---- sunum ve hazir sorular: gorsel turu sabit ----------------------------
# Sunumda cesitlilik icin bu sorular (yazilsa da tiklansa da) her zaman belirlenen gorseli dondurur.
# deger: (gorunum, duzen ya da None, modele ek ipucu)
_SABIT = {
    "kartlar": ("kartlar", None, "Sorgu TEK satır döndürsün; 4–6 gösterge sütunu (sayı, güç, üretim, yatırım, NPV gibi)."),
    "pasta": ("pasta", None, "İlk sütun dilim adı, ikinci sütun toplanabilir pozitif değer; 2–6 dilim."),
    "cubuk": ("cubuk_grafik", None, "İlk sütun etiket (çatı numarası ya da ad), ikinci sütun çizilecek değer; SQL'de sıralı."),
    "tablo": ("tablo", "satir", ""),
    "butce": ("tablo", "satir", "Tabloda 4 sütun: cati_id, kurum_ad, yatirim_tl, npv_tl (toplanir true yatırım ve NPV'de); "
                                "toplam true. Birikimli yatırım sütununu tabloya koyma."),
    "karsilastirma": ("tablo", "karsilastirma", "İlk sütun cati_id; özellikler: güç, üretim, yatırım, NPV, geri ödeme, kârlı senaryo payı."),
    "grup_karsilastirma": ("tablo", "karsilastirma", "Gruplar yan yana: ilk sütun grup (sanayi, kamu); özellikler yalnız "
                           "durum='uygun' çatılardan: uygun çatı sayısı, toplam güç (kWp), yıllık üretim (kWh), toplam yatırım, toplam NPV. "
                           "Tek tek çatıları değil grup toplamlarını karşılaştır."),
    "saglam": ("cubuk_grafik", None, "İlk sütun cati_id, ikinci sütun grup_ilk_orani (biçim oran: senaryoların yüzde kaçında grubun "
                                     "ilk 50'sinde kaldığı), SQL'de grup_ilk_orani'na göre azalan sıralı, en fazla 10 satır; "
                                     "isteğe bağlı üçüncü sütun npv_tl. Metin örneği: 'Sanayi çatılarının 10.000 senaryonun "
                                     "yüzde kaçında grubun ilk 50'sinde kaldığı aşağıda.'"),
}
GORSEL_TERCIHI = {
    # sunum sorulari
    "sistemin genel durumu nedir": "kartlar",
    "what is the overall status of the system": "kartlar",
    "çatıların durumlara göre dağılımı nedir": "pasta",
    "how are the roofs distributed by status": "pasta",
    "çatı türlerine göre toplam npv nasıl dağılıyor": "pasta",
    "how is total npv distributed by roof type": "pasta",
    "npvsi en yüksek 8 sanayi çatısını grafikle göster": "cubuk",
    "show the 8 industrial roofs with the highest npv in a chart": "cubuk",
    "çatı 1415in özetini ver": "kartlar",
    "give me a summary of roof 1415": "kartlar",
    "çatı 47 ile çatı 1493ü karşılaştır": "karsilastirma",
    "compare roof 47 and roof 1493": "karsilastirma",
    "100 milyon tl bütçeyle hangi çatılara öncelik verilmeli": "butce",
    "with a budget of 100 million tl which roofs should be prioritized": "butce",
    # sitedeki hazir sorular
    "her koşulda öncelikli sanayi çatıları hangileri": "saglam",
    "which industrial roofs stay on top in every scenario": "saglam",
    "sanayide en öncelikli 10 çatı hangileri": "cubuk",
    "which are the 10 toppriority industrial roofs": "cubuk",
    "kamu binalarında en öncelikli 10 çatı hangileri": "cubuk",
    "which are the 10 toppriority public buildings": "cubuk",
    "500 milyon tl bütçeyle hangi çatılar yapılabilir": "butce",
    "which roofs can a 500 million tl budget cover": "butce",
    "kurulan kwp başına en çok getiri sağlayan çatılar hangileri": "cubuk",
    "which roofs return the most per installed kwp": "cubuk",
    "atatürk osbnin toplam potansiyeli ne kadar": "kartlar",
    "what is the total potential of atatürk oiz": "kartlar",
    "sanayi ve kamu binalarını karşılaştırır mısın": "grup_karsilastirma",
    "can you compare industrial and public buildings": "grup_karsilastirma",
    "mevcut gesi olan en büyük çatılar hangileri": "tablo",
    "which are the largest roofs with existing pv": "tablo",
    "yapay zekâ yorumu olan çatılar hangileri": "tablo",
    "how many roofs are suitable for panels and how many are not": "pasta",
}


def soru_anahtari(soru):
    """Soruyu eslestirme icin sadelestirir: kucuk harf, ı/i ayni, noktalama ve tirnak yok, tek bosluk."""
    s = soru.replace("İ", "i").replace("I", "i").lower().replace("ı", "i").replace("i̇", "i")
    s = re.sub(r"[\"'’`.,!?;:()\-–]", "", s)
    return " ".join(s.split())


_TERCIH = {soru_anahtari(k): v for k, v in GORSEL_TERCIHI.items()}


def sabit_gorsel(soru):
    """Soru sunum ya da hazir soru listesindeyse (gorunum, duzen, ipucu), degilse None."""
    anahtar = _TERCIH.get(soru_anahtari(soru))
    return _SABIT[anahtar] if anahtar else None


def claude_sohbet(gecmis, dil):
    """Asistan: soruyu Claude'a iletir. Claude sql_calistir ile veriye bakar, cevap_ver ile bitirir.
    Tablo, secilen sorgunun satirlarindan kodla kurulur; metindeki sayilar sorgu sonuclariyla denetlenir.
    Donus {cevap, tablo, gecmis, cati_idler, sorgu_sayisi, kullanim}."""
    m = METIN[dil]
    istemci = anthropic.Anthropic(api_key=CLAUDE_KEY, max_retries=3, timeout=120)
    soru = gecmis[-1].metin
    kullanim = {"giris": 0, "onbellek_yaz": 0, "onbellek_oku": 0, "cikis": 0, "duzeltme": 0}
    sonuclar = []        # sql_calistir sonuclari (sorgu_no = sira + 1)
    cati_idler = []

    def bitir(metin, tablo, tur, sonuc):
        gorseller = tablo or []
        gecmis_metni = metin + "".join("\n" + tablo_ozeti(g) for g in gorseller)
        for g in gorseller:
            if "cati" in g["bicimler"]:
                j = g["bicimler"].index("cati")
                ids = [r[j] for r in g["satirlar"] if isinstance(r[j], int)]
                if ids:
                    cati_idler[:] = ids
        return {"cevap": metin, "gorseller": gorseller, "gecmis": gecmis_metni[:4000], "cati_idler": cati_idler,
                "sorgu_sayisi": len(sonuclar), "kullanim": kullanim_kaydet(dil, soru, kullanim, tur, sonuc)}

    # talimat ve araclar her istekte ayni: onbellege alinir (araclar talimattan once gelir, ikisi birlikte)
    sistem = [{"type": "text", "text": ASISTAN_SISTEM + (INGILIZCE_EK if dil == "en" else ""),
               "cache_control": {"type": "ephemeral"}}]
    mesajlar = [{"role": "user" if x.rol == "kullanici" else "assistant", "content": x.metin[:4000]} for x in gecmis]
    while mesajlar and mesajlar[0]["role"] != "user":  # konusma kullaniciyla baslamali
        mesajlar.pop(0)
    sabit = sabit_gorsel(soru)
    if sabit and mesajlar and mesajlar[-1]["role"] == "user":
        tur_adi = sabit[0] + (" (duzen karsilastirma)" if sabit[1] == "karsilastirma" else "")
        mesajlar[-1]["content"] += f"\n\n[Bu soruda cevap_ver'deki ilk görsel '{tur_adi}' olmalı. {sabit[2]}]"
    duzeltme_hakki = 1
    for tur in range(1, 8):  # en fazla 7 tur (sorgular + gerekirse bir duzeltme)
        try:
            # Haiku 5.5: temperature gonderilmez (varsayilan disi deger 400); dusunme acik, derinligi effort belirler.
            # Haiku'da guvenlik reddi icin sunucu tarafi yedek model (fallbacks) yok; ret asagida yakalanir.
            cevap = istemci.messages.create(
                model=CLAUDE_MODEL, max_tokens=16000, system=sistem,
                tools=CLAUDE_ARACLAR, messages=mesajlar,
                output_config={"effort": "medium"},
            )
        except anthropic.RateLimitError:
            raise HTTPException(429, m["sinir"])
        except anthropic.APIStatusError as e:
            raise HTTPException(502, m["hata"].format(kod=e.status_code))
        except anthropic.APIConnectionError:
            raise HTTPException(502, m["ulasilamadi"])
        u = cevap.usage
        kullanim["giris"] += u.input_tokens or 0
        kullanim["onbellek_yaz"] += u.cache_creation_input_tokens or 0
        kullanim["onbellek_oku"] += u.cache_read_input_tokens or 0
        kullanim["cikis"] += u.output_tokens or 0
        if cevap.stop_reason == "refusal":
            return bitir(m["cevapsiz"], None, tur, "ret")
        cagrilar = [b for b in cevap.content if b.type == "tool_use"]
        if not cagrilar:
            # cevap_ver kullanilmadan duz metin geldiyse: sayilari denetlenir, tutmazsa gosterilmez
            metin = "".join(b.text for b in cevap.content if b.type == "text").strip()
            izin = izinli_sayilar(sonuclar, [], soru, dil)
            if metin and not uymayan_sayilar(metin, izin, dil):
                return bitir(metin, None, tur, "duz_metin")
            return bitir(m["dogrulanamadi"] if metin else m["cevapsiz"], None, tur, "duz_metin_reddedildi" if metin else "bos")
        mesajlar.append({"role": "assistant", "content": cevap.content})  # dusunce bloklari dahil oldugu gibi geri gider
        yanitlar = []
        for c in cagrilar:
            girdi = c.input or {}
            if c.name == "cevap_ver":
                metin = (girdi.get("metin") or "").strip()
                gorseller, hata = [], None
                for secim in (girdi.get("tablolar") or [])[:2]:
                    g, hata = tablo_kur(secim, sonuclar)
                    if hata:
                        break
                    gorseller.append(g)
                tablo = gorseller or None
                if not hata and sabit:
                    ilk = gorseller[0] if gorseller else None
                    if not ilk or ilk["gorunum"] != sabit[0] or (sabit[1] and ilk.get("duzen") != sabit[1]):
                        hata = (f"Bu soruda ilk görsel '{sabit[0]}'" + (f" (duzen '{sabit[1]}')" if sabit[1] else "")
                                + f" olmalı. {sabit[2]} Gerekirse uygun yeni bir sorgu çalıştır.")
                if not hata:
                    uyusmaz = metrik_uyusmazligi((girdi.get("tablolar") or [])[:2], metin)
                    if uyusmaz:
                        hata = ("Görsel ile başlık ya da metin tutarsız: " + "; ".join(uyusmaz) + ". Grafikte metnin söylediği "
                                "ölçüyü çiz (ikinci sütun çizilen değerdir) ya da başlığı ve metni çizilen değere göre düzelt.")
                if not hata:
                    ekler = []
                    for g in gorseller:
                        ekler += [v for v in (g.get("toplam") or []) if v is not None] + [g["kayit_sayisi"]]
                        ekler += [x * 100 for x in g.get("paylar", [])] + ([g["toplam_deger"]] if "toplam_deger" in g else [])
                    kotu = uymayan_sayilar(metin, izinli_sayilar(sonuclar, ekler, soru, dil), dil)
                    kiyas = kiyas_ifadeleri(metin, soru, dil) if tablo else []
                    if kotu:
                        hata = (f"Metindeki şu sayılar sorgu sonuçlarında yok: {kotu}. Yalnızca sorgu sonucundaki değerleri "
                                "doğru yuvarlayarak yaz; türetilmiş değer gerekiyorsa SQL'de hesapla ya da o cümleyi çıkar.")
                    elif _META[dil].search(metin):
                        hata = (f"Metin kendi sürecini anlatmaz ({_META[dil].search(metin).group(0)}). Önceki cevaplar da "
                                "veritabanından alındı; doğrulama, sorgu ya da önceki cevaplar hakkında yorum yazmadan "
                                "yalnızca bu sorunun cevabını yaz.")
                    elif _KOLON_ADI.search(metin):
                        hata = (f"Metinde veritabanı adı var ({_KOLON_ADI.search(metin).group(0)}); bunun yerine kullanıcının "
                                "anlayacağı sözcüğü yaz (ör. sira_npv yerine NPV sırası, sanayi_disi yerine sanayi dışı).")
                    elif kiyas:
                        hata = (f"Tablo varken metin karşılaştırma ya da sıralama yorumu içermez (bulunan: {kiyas}). Metni yalnızca "
                                "tablonun ne gösterdiğini söyleyen tek bir cümle olarak yeniden yaz.")
                if not hata:
                    return bitir(metin or m["tablo_asagida"], tablo, tur, "tablo" if tablo else "cevap")
                if duzeltme_hakki <= 0:
                    # ikinci kez tutmadi: dogrulanamayan metin gosterilmez; tablo gecerliyse yalniz tablo
                    if tablo and not metrik_uyusmazligi((girdi.get("tablolar") or [])[:2], ""):
                        return bitir(m["tablo_asagida"], tablo, tur, "metin_reddedildi")
                    return bitir(m["dogrulanamadi"], None, tur, "reddedildi")
                duzeltme_hakki -= 1
                kullanim["duzeltme"] += 1
                yanitlar.append({"type": "tool_result", "tool_use_id": c.id, "is_error": True, "content": hata})
                continue
            sonuc = sql_calistir(girdi.get("sql", ""))
            if "hata" not in sonuc:
                sonuc["sql"] = girdi.get("sql", "")
            sonuclar.append(sonuc)
            if sonuc.get("cati_idler"):
                cati_idler[:] = sonuc["cati_idler"]  # haritada son listelenen catilar gosterilir
            modele = sonuc if "hata" in sonuc else {
                "sorgu_no": len(sonuclar), "kolonlar": sonuc["kolonlar"], "satirlar": sonuc["satirlar"][:MODELE_SATIR],
                "toplam_satir": len(sonuc["satirlar"]), "kesildi": sonuc["kesildi"] or len(sonuc["satirlar"]) > MODELE_SATIR,
            }
            yanitlar.append({"type": "tool_result", "tool_use_id": c.id, "is_error": "hata" in sonuc,
                             "content": json.dumps(modele, ensure_ascii=False, default=str)})
        mesajlar.append({"role": "user", "content": yanitlar})  # tum sonuclar tek mesajda
    return bitir(m["uzun"], None, 7, "uzun")


class SohbetMesaji(BaseModel):
    rol: str   # "kullanici" ya da "asistan"
    metin: str


class SohbetIstegi(BaseModel):
    mesajlar: list[SohbetMesaji]
    dil: str = "tr"  # "tr" ya da "en": cevap dili


@app.post("/api/sohbet")
def sohbet(istek: SohbetIstegi):
    """Asistan: soruyu Claude'a iletir (claude_sohbet).

    SQL, salt okunur kullaniciyla calisir. Donus: {cevap, gorseller, gecmis, cati_idler, sorgu_sayisi, kullanim}.
    gorseller: 0-2 gorsel; her biri {gorunum: kartlar | cubuk_grafik | pasta | tablo, basliklar, bicimler, satirlar, ...}
    (tabloda duzen, toplam, cubuk; pastada paylar, toplam_deger). Degerler ham (TL, kWp, kWh, m², 0-1 oran),
    site bicimlendirir; hicbir deger LLM tarafindan yazilmaz.
    """
    dil = "en" if istek.dil == "en" else "tr"
    m = METIN[dil]
    if not CLAUDE_KEY:
        raise HTTPException(503, m["anahtar"])
    if not SORGU_DB:
        raise HTTPException(503, m["okur"])
    gecmis = istek.mesajlar[-10:]  # son 10 mesaj baglam olarak yeter
    if not gecmis or gecmis[-1].rol != "kullanici" or not gecmis[-1].metin.strip():
        raise HTTPException(400, m["bos"])
    return claude_sohbet(gecmis, dil)


@app.middleware("http")
async def onbellek_yok(istek, devam):
    """Sayfa dosyalari tarayicida eski surumuyle kalmasin."""
    cevap = await devam(istek)
    if not istek.url.path.startswith("/api/"):
        cevap.headers["Cache-Control"] = "no-cache"
    return cevap


app.mount("/", StaticFiles(directory=KOK / "static", html=True), name="static")
