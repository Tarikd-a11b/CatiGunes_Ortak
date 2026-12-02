"""CatiGunes REST API.

Veritabanindaki v_cati, v_ozet ve bolge'yi okur, web haritasina JSON/GeoJSON verir.
Ayni sunucu static/ klasorundeki harita sayfasini da / adresinden sunar.

Calistirma (web klasorunde):
    .venv\\Scripts\\python -m uvicorn api.main:app --port 8000
Baglanti adresi .env dosyasindaki DATABASE_URL'den okunur.
"""
import json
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
KULLANIM_DOSYASI = KOK / "kullanim_sohbet.jsonl"  # her sorunun token kullanimi (repoya girmez)
MODELE_SATIR = 60  # modele gonderilen en fazla satir (token tasarrufu)

ASISTAN_SISTEM = """Sen ÇatıGüneş karar destek sisteminin asistanısın. Kullanıcı, İzmir Atatürk OSB ve Çiğli kamu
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
   Cevapta seçilen çatı sayısını, toplam yatırımı ve toplam NPV'yi ver; 10'dan fazla çatı varsa ilk 10'u tabloda göster.
4. Cevabı Türkçe ve kısa yaz: önce sorunun cevabı olan 1–2 cümle, gerekiyorsa en fazla bir cümle bağlam.
   Sayıları Türkçe biçimde yuvarla: 60,1 milyon TL; 852 bin TL; 2,52 MW; 394 kWp; 3,72 milyon kWh; %98.
   Markdown başlığı kullanma. SQL'i, sütun adlarını ve yöntemi cevapta anlatma.
10. TABLO: 3 ya da daha fazla çatı listelerken ya da birden fazla grubu/bölgeyi karşılaştırırken cevabı
   bir markdown tablosuyla ver (| Çatı | NPV | Geri ödeme | gibi; en fazla 10 satır, 2–5 sütun) ve tablonun
   önüne tek cümlelik bir özet yaz. Tablodaki sayılar da 4. kuraldaki gibi yuvarlanır; birim başlıkta ya da
   hücrede olsun. Tek bir sayı ya da tek çatı sorulursa tablo kullanma, kısa cümleyle cevap ver.
   10'dan fazla satır varsa ilk 10'u göster ve toplam kaç tane olduğunu söyle.
5. Çatılardan söz ederken "çatı 47" gibi numarasını yaz; kamu binalarında kurum adını da ver.
6. Veritabanında olmayan bir bilgi sorulursa (firma adları, kurulum maliyeti varsayımları, hava durumu vb.)
   bunun veritabanında olmadığını söyle. Sorulmadıkça eksik bilgilerden (örneğin firma adı olmadığından) söz etme.
   Proje dışı sorulara kibarca proje kapsamında yardımcı olabileceğini söyle.
7. Yatırım tavsiyesi verme; sıralamayı ve sayıları aktar. Uygun çatıların hepsinde temel NPV pozitiftir. NPV'nin üretimin
   tamamının binada kullanıldığı varsayımına dayalı bir üst değer olduğunu yalnızca kullanıcı NPV'nin
   güvenilirliğini ya da varsayımları sorarsa söyle; her cevaba ekleme.
8. Cevaptaki her sayı bir sorgu sonucundan gelmeli; sorgu sonucunda olmayan bir oranı ya da ortalamayı kafadan
   hesaplama, gerekirse yeni bir sorgu çalıştır.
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
    },
}


CLAUDE_ARACLAR = [{
    "name": "sql_calistir",
    "description": "Veritabanında salt okunur bir SELECT sorgusu çalıştırır ve sonuç satırlarını döndürür.",
    "input_schema": {"type": "object", "properties": {"sql": {"type": "string", "description": "Çalıştırılacak PostgreSQL SELECT sorgusu"}},
                     "required": ["sql"], "additionalProperties": False},
    "strict": True,
}]


def kullanim_kaydet(dil, soru, kullanim, tur, sonuc):
    """Sorunun toplam token kullanimini ve tahmini maliyetini dosyaya ekler (maliyet hesabi icin)."""
    kullanim["usd"] = round(kullanim["giris"] / 1e6 * FIYAT_GIRIS + kullanim["cikis"] / 1e6 * FIYAT_CIKIS, 6)
    try:
        with open(KULLANIM_DOSYASI, "a", encoding="utf-8") as f:
            f.write(json.dumps({"zaman": time.strftime("%Y-%m-%d %H:%M:%S"), "model": CLAUDE_MODEL, "dil": dil,
                                "soru": soru[:200], "tur": tur, "sonuc": sonuc, **kullanim}, ensure_ascii=False) + "\n")
    except OSError:
        pass  # kayit yazilamazsa cevap yine doner
    return kullanim


def claude_sohbet(gecmis, dil):
    """Asistan: soruyu Claude'a iletir; Claude gerekirse sql_calistir aracini kullanir (en fazla 6 arac turu).
    Donus {cevap, cati_idler, sorgu_sayisi, kullanim}; kullanim tum turlarin token toplami ve tahmini USD."""
    m = METIN[dil]
    istemci = anthropic.Anthropic(api_key=CLAUDE_KEY, max_retries=3, timeout=120)
    soru = gecmis[-1].metin
    kullanim = {"giris": 0, "cikis": 0}

    def bitir(cevap_metni, tur, sonuc):
        return {"cevap": cevap_metni, "cati_idler": cati_idler, "sorgu_sayisi": sorgu_sayisi,
                "kullanim": kullanim_kaydet(dil, soru, kullanim, tur, sonuc)}

    mesajlar = [{"role": "user" if x.rol == "kullanici" else "assistant", "content": x.metin[:2000]} for x in gecmis]
    while mesajlar and mesajlar[0]["role"] != "user":  # konusma kullaniciyla baslamali
        mesajlar.pop(0)
    cati_idler, sorgu_sayisi = [], 0
    for tur in range(1, 7):  # en fazla 6 arac turu
        try:
            # Haiku 5.5: temperature gonderilmez (varsayilan disi deger 400); dusunme acik, derinligi effort belirler.
            # Haiku'da guvenlik reddi icin sunucu tarafi yedek model (fallbacks) yok; ret asagida yakalanir.
            cevap = istemci.messages.create(
                model=CLAUDE_MODEL, max_tokens=16000,
                system=ASISTAN_SISTEM + (INGILIZCE_EK if dil == "en" else ""),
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
        kullanim["giris"] += (u.input_tokens or 0) + (u.cache_creation_input_tokens or 0) + (u.cache_read_input_tokens or 0)
        kullanim["cikis"] += u.output_tokens or 0
        if cevap.stop_reason == "refusal":
            return bitir(m["cevapsiz"], tur, "ret")
        cagrilar = [b for b in cevap.content if b.type == "tool_use"]
        if cevap.stop_reason != "tool_use" or not cagrilar:
            metin = "".join(b.text for b in cevap.content if b.type == "text").strip()
            return bitir(metin or m["cevapsiz"], tur, "cevap" if metin else "bos")
        mesajlar.append({"role": "assistant", "content": cevap.content})  # dusunce bloklari dahil oldugu gibi geri gider
        yanitlar = []
        for c in cagrilar:
            sonuc = sql_calistir((c.input or {}).get("sql", ""))
            sorgu_sayisi += 1
            if sonuc.get("cati_idler"):
                cati_idler = sonuc["cati_idler"]  # haritada son listelenen catilar gosterilir
            modele = sonuc if "hata" in sonuc else {
                "kolonlar": sonuc["kolonlar"], "satirlar": sonuc["satirlar"][:MODELE_SATIR],
                "toplam_satir": len(sonuc["satirlar"]), "kesildi": sonuc["kesildi"] or len(sonuc["satirlar"]) > MODELE_SATIR,
            }
            yanitlar.append({"type": "tool_result", "tool_use_id": c.id, "is_error": "hata" in sonuc,
                             "content": json.dumps(modele, ensure_ascii=False, default=str)})
        mesajlar.append({"role": "user", "content": yanitlar})  # tum sonuclar tek mesajda
    return bitir(m["uzun"], 6, "uzun")


class SohbetMesaji(BaseModel):
    rol: str   # "kullanici" ya da "asistan"
    metin: str


class SohbetIstegi(BaseModel):
    mesajlar: list[SohbetMesaji]
    dil: str = "tr"  # "tr" ya da "en": cevap dili


@app.post("/api/sohbet")
def sohbet(istek: SohbetIstegi):
    """Asistan: soruyu Claude'a iletir (claude_sohbet).

    SQL, salt okunur kullaniciyla calisir. Donus: {cevap, cati_idler, sorgu_sayisi, kullanim}.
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
