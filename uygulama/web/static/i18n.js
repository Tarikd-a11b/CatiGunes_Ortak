// CatiGunes sayfa dili: Ingilizce (varsayilan) ve Turkce. KARARLAR: site EN + TR, EN varsayilan.
// Secim adres satirinda (?lang=tr) ve tarayicida saklanir. Dil degisince sayfa yeniden yuklenir.

const DIL = (() => {
  const adres = new URLSearchParams(location.search).get("lang");
  if (adres === "tr" || adres === "en") {
    try { localStorage.setItem("dil", adres); } catch (e) { /* saklanamazsa adres yeter */ }
    return adres;
  }
  try {
    const kayit = localStorage.getItem("dil");
    if (kayit === "tr" || kayit === "en") return kayit;
  } catch (e) { /* tarayici depolamasi kapali olabilir */ }
  return "en";
})();
const EN = DIL === "en";

// Sayfadaki sabit metinler: HTML'de data-i18n="anahtar" ile isaretli
const SOZLUK = {
  baslik: ["SolarMap DSS · Çatı GES Karar Destek Sistemi", "SolarMap DSS · Rooftop Solar Decision Support System"],
  acilis_alt: ["Çatı GES uygunluk ve önceliklendirme karar destek sistemi", "Rooftop solar suitability and prioritisation decision support system"],
  marka_alt: ["Karar Destek Sistemi", "Decision Support System"],
  m_proje: ["Proje", "Project"],
  m_harita: ["Harita", "Map"],
  m_analiz: ["Analiz", "Analysis"],
  m_asistan: ["Asistan", "Assistant"],
  m_yontem: ["Yöntem", "Method"],
  dil_secimi: ["Dil", "Language"],
  menu_ac: ["Bölümler menüsü", "Sections menu"],

  g_baslik: ["Hangi çatıdan başlamalı?", "Which roof should come first?"],
  g_metin: [
    "SolarMap DSS, İzmir Atatürk Organize Sanayi Bölgesi ile Çiğli'deki okul, hastane ve üniversite binalarının çatılarını tek tek inceleyen bir karar destek sistemi. Önce bir uygunluk modeli panel kurulumuna uygun çatıları ayırdı. Bu çatılar için kurulabilir güç, yıllık üretim ve yatırımın net bugünkü değeri hesaplandı, çatılar bu değere göre sıralandı. Sonuçlar 10.000 senaryoluk bir Monte Carlo testiyle sınandı.",
    "SolarMap DSS is a decision support system that examines, one by one, the roofs of İzmir Atatürk Organized Industrial Zone and of the school, hospital and university buildings in Çiğli. A suitability model first separated the roofs suitable for solar panels. For these roofs we calculated installable capacity, annual generation and the net present value of the investment, and ranked the roofs by this value. The results were tested with a 10,000-scenario Monte Carlo simulation.",
  ],
  g_harita: ["Haritayı incele", "Explore the map"],
  g_analiz: ["Analize git", "Go to analysis"],
  yukleniyor_veri: ["Veriler yükleniyor…", "Loading data…"],
  h_uygun: ["Uygun çatı", "Suitable roofs"],
  h_guc: ["Kurulabilir güç", "Installable capacity"],
  h_uretim: ["Yıllık üretim", "Annual generation"],
  h_npv: ["Net bugünkü değer", "Net present value"],

  hb_no: ["01 · Harita", "01 · Map"],
  hb_baslik: ["Çatılar ve yatırım önceliği", "Roofs and investment priority"],
  hb_metin: ["Bir çatıya ya da listedeki bir satıra tıklayın. Renk, çatının net bugünkü değerini gösterir.", "Click a roof or a row in the list. Colour shows the roof's net present value."],
  bina_grubu: ["Bina grubu", "Building group"],
  tumu: ["Tümü", "All"],
  sanayi: ["Sanayi", "Industrial"],
  kamu: ["Kamu", "Public"],
  diger: ["Diğer", "Other"],
  ges_anahtar: ["Mevcut GES'li çatılar", "Roofs with existing PV"],
  uygun_degil_anahtar: ["Uygun bulunmayanlar", "Not suitable"],
  altlik: ["Harita altlığı", "Base map"],
  uydu: ["Uydu", "Satellite"],
  acik: ["Açık", "Light"],
  koyu: ["Koyu", "Dark"],
  liste_ak_aralik: ["olası NPV aralığı", "likely NPV range"],
  liste_ak_deger: ["hesaplanan değer", "calculated value"],
  vurgu_kaldir: ["Vurguyu kaldır", "Clear highlight"],
  tekerlek: ["Yakınlaştırmak için haritaya tıklayın", "Click the map to enable zoom"],
  dokun_ipucu: ["Haritayı kaydırmak için önce bir kez dokunun", "Tap the map once to move it"],
  renk_aciklama: ["Renk açıklaması", "Colour legend"],
  milyon_tl: ["milyon TL", "million TL"],
  mevcut_ges: ["Mevcut GES", "Existing PV"],
  uygun_degil_kisa: ["Uygun değil", "Not suitable"],
  kapat: ["Kapat", "Close"],

  an_no: ["02 · Analiz", "02 · Analysis"],
  an_baslik: ["Potansiyel nerede, hangi çatılar öncelikli?", "Where is the potential, and which roofs come first?"],
  an_metin: ["Uygun çatıların NPV'si ve 10.000 senaryoluk Monte Carlo sonuçları.", "NPV of the suitable roofs and the results of the 10,000-scenario Monte Carlo test."],
  an_kapsam: ["Analiz kapsamı", "Analysis scope"],
  bt_baslik: ["Bütçe senaryosu", "Budget scenario"],
  bt_metin: ["Seçilen bütçeyle hangi çatılar yapılabilir? Çatılar sıraya göre eklenir, bütçeye sığmayan atlanır.", "Which roofs can the selected budget cover? Roofs are added in order; any that do not fit the budget are skipped."],
  bt_olcut: ["Sıralama ölçütü", "Ranking criterion"],
  bt_toplam: ["Toplam getiri", "Total return"],
  bt_toplam_t: ["En yüksek toplam net bugünkü değer", "Highest total net present value"],
  bt_verim: ["Lira başına getiri", "Return per lira"],
  bt_verim_t: ["Yatırılan her lira başına en yüksek NPV", "Highest NPV per lira invested"],
  bt_aria: ["Bütçe (milyon TL)", "Budget (million TL)"],
  bt_min: ["25 milyon", "25 million"],
  bt_goster: ["Bu çatıları haritada göster", "Show these roofs on the map"],
  pr_baslik: ["Potansiyel nerede yoğunlaşıyor?", "Where is the potential concentrated?"],
  pr_metin: ["Çatılar NPV'ye göre sıralandığında toplam NPV'nin birikimli payı.", "Cumulative share of total NPV with roofs ranked by NPV."],
  ks_baslik: ["Sanayi ve kamu karşılaştırması", "Industrial and public buildings compared"],
  ks_metin: ["Uygun çatıların ortalaması.", "Averages over the suitable roofs."],
  sg_baslik: ["Hangi çatılar her koşulda öncelikli?", "Which roofs stay on top in every scenario?"],

  as_no: ["03 · Asistan", "03 · Assistant"],
  as_baslik: ["Veriye sorun", "Ask the data"],
  as_metin: ["Sorunuzu yazın ya da hazır sorulardan birini seçin. Asistan cevabı projenin veritabanından bulur; cevaptaki çatılar yandaki haritada gösterilir.", "Type a question or pick one of the suggestions. The assistant finds the answer in the project database, and the roofs in the answer are shown on the map next to it."],
  as_ad: ["Sibly", "Sibly"],
  as_alt: ["Veritabanından cevaplar · genelde birkaç saniye", "Answers from the database · usually a few seconds"],
  as_yeni: ["Yeni sohbet", "New chat"],
  as_ornek: ["Örneğin: Geri ödemesi 5 yıldan kısa olan sanayi çatıları hangileri?", "For example: Which industrial roofs pay back in under 5 years?"],
  as_soru: ["Soru", "Question"],
  as_gonder: ["Gönder", "Send"],
  as_not: ["Cevaplar yapay zekâ (Claude) ile üretilir; sayılar veritabanından alınır.", "Answers are generated by AI (Claude); the numbers come from the database."],
  as_bos: ["Cevapta adı geçen çatılar burada vurgulanır.", "Roofs mentioned in the answer are highlighted here."],

  yt_no: ["04 · Yöntem", "04 · Method"],
  yt_baslik: ["Nasıl hesaplandı?", "How was it calculated?"],
  yt_metin: ["Yalnızca ücretsiz erişilebilen veri kullanıldı. Çatılar yeniden eğitilmemiş hazır bir modelle çıkarıldı.", "Only freely available data was used. Roofs were extracted with an off-the-shelf model that was not retrained."],
  ad_envanter: ["Bina envanteri", "Building inventory"],
  ad_envanter_m: ["OpenStreetMap bina ayak izleri, eksikler Microsoft verisiyle tamamlandı", "OpenStreetMap building footprints, gaps filled with Microsoft data"],
  ad_cikarim: ["Çatı çıkarımı", "Roof extraction"],
  ad_cikarim_m: ["Segment Anything (SAM) modeli uydu görüntüsü üzerinde çalıştırıldı", "The Segment Anything (SAM) model was run on satellite imagery"],
  ad_dogrulama: ["Doğrulama", "Validation"],
  ad_dogrulama_m: ["İnsan çizimiyle karşılaştırıldı, ortanca IoU 0,878", "Compared with hand-drawn outlines, median IoU 0.878"],
  ad_uygunluk: ["Uygunluk", "Suitability"],
  ad_uygunluk_m: ["Panelli çatılar elle işaretlendi. Elle etiketlenmiş çatılarla eğitilen Extra Trees modeli uygun olmayanları ayırdı", "Roofs with panels were marked by hand. An Extra Trees model trained on hand-labelled roofs separated the unsuitable ones"],
  ad_uretim: ["Üretim", "Generation"],
  ad_uretim_m: ["PVGIS v5.3, güneye 10° eğim, kenar boşluğu ve engel payı düşülerek", "PVGIS v5.3, 10° south-facing tilt, after deducting edge setbacks and obstructions"],
  ad_ekonomi: ["Ekonomi", "Economics"],
  ad_ekonomi_m: ["Uygun çatılarda NPV, geri ödeme ve 10.000 senaryoluk Monte Carlo testi", "NPV, payback and a 10,000-scenario Monte Carlo test for the suitable roofs"],
  yt_kaynak: ["Veri kaynakları", "Data sources"],
  yt_epdk: ["EPDK tarifeleri", "EPDK tariffs"],
  yt_tcmb: ["TCMB kurları", "CBRT exchange rates"],
  yt_ekip: ["Proje ekibi", "Project team"],
  yt_tanitim: ["Adım adım anlatım tanıtım sayfasında →", "Step-by-step walkthrough on the overview page →"],
  yt_danisman: ["Danışman", "Advisor"],
  yt_unvan: ["Doç. Dr. Emine Uçar", "Assoc. Prof. Emine Uçar"],
  alt_bilgi: ["İzmir Bakırçay Üniversitesi · Yönetim Bilişim Sistemleri · MIS411 Bitirme Projesi · 2026", "İzmir Bakırçay University · Management Information Systems · MIS411 Graduation Project · 2026"],

  // dinamik metinler (app.js)
  yukleniyor: ["Yükleniyor…", "Loading…"],
  bilgi_yok: ["Bu çatının bilgileri şu an alınamadı. Biraz sonra tekrar deneyin.", "This roof's details could not be loaded right now. Please try again shortly."],
  sayfa_hata: ["Sayfa yüklenemedi: ", "The page could not load: "],
  sayfa_hata_son: [" · Ctrl+F5 ile yenileyin.", " · Reload with Ctrl+F5."],
  dosya_yok: ["bir dosya alınamadı", "a file could not be loaded"],
  sayfa_zaman: ["Sayfa açılamadı. İnternet bağlantısını kontrol edip Ctrl+F5 ile yenileyin.", "The page did not open. Check your internet connection and reload with Ctrl+F5."],
  veri_hata: ["Veriler yüklenemedi: ", "Could not load the data: "],
};

function t(anahtar) {
  const k = SOZLUK[anahtar];
  return k ? k[EN ? 1 : 0] : anahtar;
}

// data-i18n: metin, data-i18n-title / -ph / -aria: nitelik
function sayfayiCevir(kok = document) {
  kok.querySelectorAll("[data-i18n]").forEach((e) => { e.textContent = t(e.dataset.i18n); });
  for (const [nitelik, hedef] of [["data-i18n-title", "title"], ["data-i18n-ph", "placeholder"], ["data-i18n-aria", "aria-label"]]) {
    kok.querySelectorAll(`[${nitelik}]`).forEach((e) => e.setAttribute(hedef, t(e.getAttribute(nitelik))));
  }
  document.documentElement.lang = DIL;
  document.title = t("baslik");
}

function dilDegistir(yeni) {
  if (yeni === DIL) return;
  const adres = new URL(location.href);
  adres.searchParams.set("lang", yeni);
  location.href = adres.toString();
}

// Ceviri sozlugu (ceviri_*.js, CEVIRI) olan sayfalarda data-i18n isareti olmayan sabit metinler.
// Kural: alt elemanlari yalniz satir ici etiket olan eleman metniyle eslesir, innerHTML Ingilizcesiyle degisir.
const SATIR_ICI = new Set(["b", "i", "em", "strong", "small", "sub", "sup", "br", "span", "a", "abbr", "code", "u", "mark"]);
function metinleriCevir(kok = document.body) {
  if (!EN || typeof CEVIRI === "undefined" || !kok) return;
  const norm = (s) => s.replace(/\s+/g, " ").trim();
  const satirIci = (el) => [...el.childNodes].every((c) => c.nodeType !== 1 || (SATIR_ICI.has(c.localName) && satirIci(c)));
  const yuru = (el) => {
    for (const c of [...el.childNodes]) {
      if (c.nodeType === 3) {
        const k = norm(c.nodeValue), en = CEVIRI.dugum[k];
        if (en) c.nodeValue = c.nodeValue.replace(c.nodeValue.trim(), en);
      } else if (c.nodeType === 1 && !["script", "style", "noscript", "template"].includes(c.localName)) {
        const en = c.childNodes.length && satirIci(c) ? CEVIRI.eleman[norm(c.textContent)] : undefined;
        if (en !== undefined) c.innerHTML = en;
        else yuru(c);
      }
    }
  };
  yuru(kok);
  for (const n of ["alt", "aria-label", "title", "placeholder"]) {
    kok.querySelectorAll(`[${n}]`).forEach((e) => {
      const en = CEVIRI.nitelik[norm(e.getAttribute(n))];
      if (en) e.setAttribute(n, en);
    });
  }
  // SVG ay bas harfleri sirayla, SVG icindeki ondalik sayilar Ingilizce bicimde
  kok.querySelectorAll("g.g-ay").forEach((g) => [...g.children].forEach((e, i) => { if (i < 12) e.textContent = "JFMAMJJASOND"[i]; }));
  kok.querySelectorAll("svg text").forEach((e) => {
    if (e.children.length === 0 && /^\d+,\d+$/.test(e.textContent.trim())) e.textContent = e.textContent.replace(",", ".");
  });
}

// Kamu binasi adlari veritabaninda Turkce. Ingilizce sitede gosterilirken cevrilir; ozel adlar (kisi/yer) aynen kalir.
// Once tam adlar, sonra genel okul/kurum turleri (uzundan kisaya). Asistan cevabi ve catilarin yorumlari da bu yoldan gecer.
const KURUM_EN = [
  ["ortak kampus:", "shared campus:"], ["Çiğli kamu binaları", "Çiğli public buildings"], ["Atatürk OSB", "Atatürk OIZ"],
  ["Yuvamız İzmir", "Yuvamız İzmir Nursery"], ["80.Yıl", "80th Anniversary"], ["75. Yıl", "75th Anniversary"],
  ["İzmir Kâtip Çelebi Üniversitesi", "İzmir Kâtip Çelebi University"],
  ["Diş Hekimliği Fakültesi Hastanesi", "Faculty of Dentistry Hospital"],
  ["Eğitim ve Araştırma Hastanesi", "Training and Research Hospital"],
  ["Bilim ve Sanat Merkezi", "Science and Art Centre"],
  ["Anaokulu ve Gündüz Bakımevi", "Kindergarten and Day Care Centre"],
  ["Anadolu Lisesi ve Mesleki ve Teknik Anadolu Lisesi", "Anatolian High School and Vocational and Technical Anatolian High School"],
  ["Ticaret Mesleki ve Teknik Anadolu Lisesi", "Commercial Vocational and Technical Anatolian High School"],
  ["Mesleki ve Teknik Anadolu Lisesi", "Vocational and Technical Anatolian High School"],
  ["Anadolu İmam Hatip Lisesi", "Anatolian Imam Hatip High School"],
  ["Anadolu Lisesi", "Anatolian High School"], ["Fen Lisesi", "Science High School"],
  ["İlkokulu ve Ortaokulu", "Primary and Middle School"], ["İlkokulu-Ortaokulu", "Primary and Middle School"],
  ["İlkokulu", "Primary School"], ["Ortaokulu", "Middle School"],
];
function kurumMetni(s) {
  if (!EN || typeof s !== "string") return s;
  for (const [tr, en] of KURUM_EN) if (s.includes(tr)) s = s.split(tr).join(en);
  return s;
}
// API / statik JSON cevabindaki butun metinleri (yerinde) cevirir; Turkce sitede dokunmaz
function kurumlariCevir(o) {
  if (!EN) return o;
  if (typeof o === "string") return kurumMetni(o);
  if (Array.isArray(o)) { for (let i = 0; i < o.length; i++) o[i] = kurumlariCevir(o[i]); }
  else if (o && typeof o === "object") { for (const k of Object.keys(o)) o[k] = kurumlariCevir(o[k]); }
  return o;
}
