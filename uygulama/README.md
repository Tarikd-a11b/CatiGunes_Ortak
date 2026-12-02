# ÇatıGüneş web uygulaması

Veritabanı (PostgreSQL + PostGIS), REST API (FastAPI) ve web sayfası (Leaflet). Sayfa yukarıdan aşağı: proje tanıtımı, çatı haritası ve öncelik listesi, analiz panosu (bütçe senaryosu, yoğunlaşma, sanayi/kamu karşılaştırması, 10.000 senaryo testi), yapay zekâ asistanı ve yöntem.

Veri `model_verisi/` klasöründen yüklenmiştir: 1.085 çatı, bunlardan uygunluk modelinin (Extra Trees) panel kurulumuna uygun bulduğu 848 çatı sıralanır. Uygun bulunmayanlar haritada koyu gri gösterilir, getirileri hesaplanmaz.

## Kurulum (bir kez)

Gerekenler: **Docker Desktop** ve **Python 3.11+** (Windows).

1. Docker Desktop'ı açın.
2. `uygulama\kur.bat` dosyasına çift tıklayın.
3. Claude API anahtarı sorulduğunda anahtarı yapıştırın. Anahtar repoda yoktur; ekipten özelden isteyin. Boş bırakırsanız asistan ve yapay zekâ yorumları çalışmaz, sitenin geri kalanı çalışır.

Betik şunları yapar: Docker'da `catigunes_db` container'ını kurar (port 5432), `veritabani/yedek/catigunes_web.sql` dökümünü yükler, asistanın kullandığı salt okunur `sorgu_okur` kullanıcısını oluşturur, `web\.venv` Python ortamını kurar ve `web\.env` dosyasını yazar. `.env` repoya gitmez.

Bilgisayarınızda 5432 portunu kullanan başka bir PostgreSQL varsa önce onu durdurun.

## Çalıştırma

1. Docker Desktop'ı açın.
2. `uygulama\web\baslat.bat` dosyasına çift tıklayın. Açılan pencere kapanmadığı sürece site çalışır.
3. Tarayıcıda http://localhost:8000 adresine gidin.

## Klasörler

| Yol | İçerik |
|---|---|
| `web/api/main.py` | REST API ve asistan (Claude + salt okunur SQL) |
| `web/static/` | Tanıtım sayfası (`/`) ve karar destek sistemi (`/sistem/`), EN + TR |
| `veritabani/sema.sql` | Tablolar ve görünümler |
| `veritabani/yukle.py` | `model_verisi/` klasörünü veritabanına yükler (yeni veri gelince) |
| `veritabani/aciklama_uret.py` | Çatılar için yapay zekâ yorumu üretir (Claude) |
| `veritabani/sorgu_kullanicisi.sql` | Asistanın salt okunur kullanıcısı |
| `veritabani/ornek_sorgular.sql` | pgAdmin için örnek sorgular |
| `veritabani/yedek/catigunes_web.sql` | Kurulumda yüklenen veritabanı dökümü |

API uç noktaları ve alanlar kök dizindeki `API.md` dosyasındadır.

## Yapay zekâ yorumları

Her çatı için İngilizce ve Türkçe ayrı yorum yazılır (Claude Haiku). Şimdilik yalnız 10 deneme çatısında Türkçe yorum var. Üretmek için:

```
cd uygulama\veritabani
..\web\.venv\Scripts\python aciklama_uret.py --deneme --kuru      # 10 çatı, veritabanına yazmaz (aciklama_kuru.jsonl)
..\web\.venv\Scripts\python aciklama_uret.py --deneme             # 10 çatı, veritabanına
..\web\.venv\Scripts\python aciklama_uret.py --hepsi              # 1.085 çatı, iki dil
..\web\.venv\Scripts\python aciklama_uret.py --hepsi --eksikler   # yarıda kaldıysa kalan yerden
..\web\.venv\Scripts\python aciklama_uret.py --hepsi --sablon     # anahtarsız, LLM'siz şablon metin
..\web\.venv\Scripts\python aciklama_uret.py --deneme --effort low # daha ucuz, kurallara daha az uyar (varsayılan medium)
```

Yorum kısa ve karar odaklıdır: uygun çatıda değerlendirme (sıra), ekonomik potansiyel ve risk; uygun olmayanda karar, model nedenleri (SHAP) ve uygunluk olasılığı. Mevcut GES ve çatı olmayan kayıtlar LLM'e gitmez. Tüm çatılar iki dilde yaklaşık 1,5 $ tutar; script sonunda gerçek maliyeti yazar. Metindeki her sayı veritabanındaki değerle karşılaştırılır; tutmazsa bir kez daha denenir, yine tutmazsa şablon yazılır (sitede "otomatik üretildi" diye görünür). Ücretlidir (Claude API hesabından). Veritabanı olmadan deneme: `python test_aciklama_csv.py ..\.. ..\..\model_verisi\uygunluk\uygunluk_nedenleri.csv` (pandas gerekir).

## Yeni veri yükleme

`model_verisi/` güncellenirse:

```
cd uygulama\veritabani
..\web\.venv\Scripts\python yukle.py ..\..\model_verisi 2026-12_final "aciklama" > yukleme.sql
docker exec -i catigunes_db psql -U postgres -d catigunes_web -v ON_ERROR_STOP=1 < yukleme.sql
```

Eski tarama silinmez; sayfa en yeni taramayı gösterir. `model_verisi/uygunluk/cati_uygunluk.csv` varsa `uygun_et` kararı okunur; uygun olmayan çatılarda ekonomi alanları boş yazılır.

2 Aralık'tan önce kurduysanız `kur.bat`'ı yeniden çalıştırıp E deyin. Ya da sırayla: `guncelleme_net_alan.py` çıktısı (net alan yoksa), `guncelleme_aciklama_dil.sql` (yorum dil sütunu), `guncelleme_v_cati_hazir.sql` (`v_cati` hazır kopya). Hepsi tekrar çalıştırılabilir; sırası yanlışsa açık bir mesajla durur.

Veritabanını 25 Kasım dökümüyle kurduysanız `kur.bat`'ı yeniden çalıştırıp "yeniden kurulsun mu" sorusuna E deyin (ya da `veritabani/guncelleme_uygunluk.sql` ile şemayı güncelleyip yeni veriyi yükleyin).
