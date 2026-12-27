/* FBE Mevzuat Asistanı — arayüz.
   Ana sayfa: tanıtım mesajı (kelime kelime), solda örnek sorular, en altta soru kutusu.
   Cevap: ortada tek cevap alanı (sohbet geçmişi yok); uzman modunda sağda değerlendirme paneli.
   Akış: POST /api/sor → SSE olayları (sira, durum, kaynaklar, metin, bitti, hata) → ekran.
   Cevap bitince [n]'e basmak "atıf önizleme kartını" açar: parça metni, kapının işaretlediği dayanak cümlesiyle.
   Cevap metni HTML'e çevrilmeden önce her zaman kaçışlanır (escape); yalnızca **kalın**, madde listeleri
   ve [n] atıfları biçimlendirilir. Soru metni adres çubuğuna (URL) asla yazılmaz. */
"use strict";

/* ---------- Saf yardımcılar (DOM'a dokunmaz; Node ile de denenebilir) ---------- */
const ATIF_RE = /\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\]/g;

function kacis(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function atiflariBul(metin) {
  const bulunan = new Set();
  for (const m of String(metin).matchAll(ATIF_RE)) {
    for (const n of m[1].split(/\s*,\s*/)) bulunan.add(Number(n));
  }
  return bulunan;
}

/* sayac: cevaptaki atıfların görünme sırası (data-i). Kapının 'vurgular' listesi aynı sırayla gelir
   ([1, 4] grubu iki atıf sayılır; geçersiz numara da sırayı ilerletir). */
function satirIci(kacisli, gecerliNolar, sayac = { i: 0 }) {
  let s = kacisli.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  s = s.replace(ATIF_RE, (_, grup) => grup.split(/\s*,\s*/).map((n) => {
    const i = sayac.i++;
    return gecerliNolar.has(Number(n))
      ? `<a href="#k${n}" class="atif" data-n="${n}" data-i="${i}" aria-controls="atif-kart" aria-label="Kaynak ${n}">${n}</a>`
      : `<span class="atif">${n}</span>`;
  }).join(""));
  return s;
}

/* Model çıktısını güvenli HTML'e çevirir. akarken=true ise kapanmamış ** geçici olarak gizlenir. */
function mdHtml(metin, gecerliNolar, akarken) {
  let m = String(metin).replace(/\r/g, "");
  if (akarken && (m.match(/\*\*/g) || []).length % 2 === 1) m = m.replace(/\*\*(?!.*\*\*)/s, "");
  let html = "", liste = null, paragraf = [];
  const sayac = { i: 0 };
  const paragrafBitir = () => {
    if (paragraf.length) { html += `<p>${satirIci(kacis(paragraf.join(" ")), gecerliNolar, sayac)}</p>`; paragraf = []; }
  };
  const listeBitir = () => { if (liste) { html += `</${liste}>`; liste = null; } };
  for (const ham of m.split("\n")) {
    const s = ham.trim();
    let x;
    if (!s) { paragrafBitir(); listeBitir(); continue; }
    if ((x = s.match(/^[*\-•]\s+(.*)$/))) {
      paragrafBitir();
      if (liste !== "ul") { listeBitir(); html += "<ul>"; liste = "ul"; }
      html += `<li>${satirIci(kacis(x[1]), gecerliNolar, sayac)}</li>`;
      continue;
    }
    if ((x = s.match(/^(\d{1,2})[.)]\s+(.*)$/))) {
      paragrafBitir();
      if (liste !== "ol") { listeBitir(); html += x[1] === "1" ? "<ol>" : `<ol start="${Number(x[1])}">`; liste = "ol"; }
      html += `<li>${satirIci(kacis(x[2]), gecerliNolar, sayac)}</li>`;
      continue;
    }
    if ((x = s.match(/^#{1,6}\s+(.*)$/))) {
      paragrafBitir(); listeBitir();
      html += `<p><strong>${satirIci(kacis(x[1]), gecerliNolar, sayac)}</strong></p>`;
      continue;
    }
    listeBitir();
    paragraf.push(s);
  }
  paragrafBitir(); listeBitir();
  return html;
}

/* Kısaltılmış cevabı son tam cümlede bitirir ("… yarıyıldır [4]." gibi atıflı sonlar dahil). */
function sonTamCumle(metin) {
  const re = /[.!?…](?:\s*\[[\d,\s]+\])?(?=\s|$)|\[[\d,\s]+\][.!?](?=\s|$)/g;
  let son = -1, x;
  while ((x = re.exec(metin))) son = x.index + x[0].length;
  return son > 20 ? metin.slice(0, son) : metin;
}

/* Kaynakları atıf durumuna göre ayırır ve belgeye göre gruplar (ilk görünme sırasıyla). */
function kaynakGruplari(kaynaklar, atiflar) {
  const grupla = (liste) => {
    const gruplar = [], indeks = new Map();
    for (const k of liste) {
      const anahtar = k.doc_id || k.url || k.baslik;
      if (!indeks.has(anahtar)) { indeks.set(anahtar, gruplar.length); gruplar.push({ belge: k, satirlar: [] }); }
      gruplar[indeks.get(anahtar)].satirlar.push(k);
    }
    return gruplar;
  };
  return {
    atifli: grupla(kaynaklar.filter((k) => atiflar.has(k.n))),
    diger: grupla(kaynaklar.filter((k) => !atiflar.has(k.n))),
  };
}

function satirEtiketi(k) {
  if (k.madde_no) return `Madde ${k.madde_no}${k.madde_basligi ? " — " + k.madde_basligi : ""}`;
  return k.bolum || "İlgili bölüm";
}

/* ---------- Arayüz ---------- */
if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", () => {
  const $ = (s) => document.querySelector(s);
  const el = {
    acilis: $("#acilis"), cevap: $("#cevap-gorunumu"), bakimda: $("#bakimda"),
    soruFormu: $("#soru-formu"), soru: $("#soru"), soruHata: $("#soru-hata"), yazmaNot: $("#yazma-not"),
    yazmaKutu: $("#yazma-kutu"), kaydir: $("#kaydir"), uygulama: $("#uygulama"),
    yan: $("#yan"), yanAc: $("#yan-ac"), yanKapat: $("#yan-kapat"), perde: $("#perde"),
    ornekAc: $("#ornek-ac"), kategoriler: $("#ornek-kategoriler"),
    tanitim: $("#tanitim"), ipucuAc: $("#ipucu-ac"), ipucuSohbet: $("#ipucu-sohbet"), ipucuBalon: $("#ipucu-balon"),
    yanDaralt: $("#yan-daralt"), yanGenislet: $("#yan-genislet"),
    model: $("#model"), modelDugme: $("#model-dugme"), modelAd: $("#model-ad"), modelListe: $("#model-liste"),
    soruMetni: $("#soru-metni"), meta: $("#cevap-meta"), durumAlani: $("#durum-alani"),
    metin: $("#cevap-metni"), ek: $("#cevap-ek"), alt: $("#cevap-alt"), kopyala: $("#kopyala"),
    kaynaklar: $("#kaynaklar"), kaynakListesi: $("#kaynak-listesi"), kaynakAlt: $("#kaynak-alt"),
    diger: $("#diger-kaynaklar"), digerListesi: $("#diger-listesi"), digerBaslik: $("#diger-baslik"), digerEk: $("#diger-ek"),
    duyuru: $("#duyuru"), tema: $("#tema"), yaziBoyutu: $("#yazi-boyutu"),
    yenidenDene: $("#yeniden-dene"), bakimZaman: $("#bakim-zaman"),
    gb: $("#geri-bildirim"), gbDurum: $("#gb-durum"), gbFormu: $("#gb-yorum-formu"), gbYorum: $("#gb-yorum"),
    rozetUzman: $("#rozet-uzman"), testKarti: $("#test-karti"), testIlerleme: $("#test-ilerleme"),
    testBasla: $("#test-basla"), soruEtiketi: $("#soru-etiketi"), uzmanMeta: $("#uzman-meta"),
    deg: $("#deg-paneli"), degAciklama: $("#deg-aciklama"), degFormu: $("#deg-formu"), degKaynakGrup: $("#deg-kaynak-grup"),
    degKaynaklar: $("#deg-kaynaklar"), dogruParcaGrup: $("#dogru-parca-grup"), degDogruParca: $("#deg-dogru-parca"),
    kucukEksik: $("#kucuk-eksik"), dogrusu: $("#dogrusu"), dogrusuIpucu: $("#dogrusu-ipucu"), degNot: $("#deg-not"),
    degKaydet: $("#deg-kaydet"), degSonraki: $("#deg-sonraki"), degAtla: $("#deg-atla"), degDurum: $("#deg-durum"),
    atifKart: $("#atif-kart"), akNo: $("#atif-kart-no"), akAd: $("#atif-kart-ad"), akTur: $("#atif-kart-tur"),
    akSatir: $("#atif-kart-satir"), akMetin: $("#atif-kart-metin"), akNot: $("#atif-kart-not"),
    akAc: $("#atif-kart-ac"), akListede: $("#atif-kart-listede"), akKapat: $("#atif-kart-kapat"),
    sahne: $("#sahne"), sahneSure: $("#sahne-sure"), sahneSorgu: $("#sahne-sorgu"), sahneKarar: $("#sahne-karar"),
    sahneAdaylar: $("#sahne-adaylar"), sahneIpucu: $("#sahne-ipucu"),
  };
  let uzman = false;
  const atlananTestler = [];
  function oturumIsle(d) {
    uzman = Boolean(d && (d.rol === "uzman" || d.rol === "yonetici"));
    document.body.classList.toggle("uzman", uzman);
    el.rozetUzman.hidden = !uzman;
    el.testKarti.hidden = !uzman;
    $("#aydinlatma-baglanti").hidden = !(d && d.aydinlatma);    // metin tamamlanıp onaylanınca görünür
    if (uzman) { ilerlemeYukle(); modelleriKur(d.modeller || []); } else modelleriKur([]);
  }
  fetch("/api/oturum", { cache: "no-store" }).then((r) => (r.ok ? r.json() : null)).then(oturumIsle).catch(() => {});

  const sayi = (x, h = 2) => (typeof x === "number" ? x.toFixed(h).replace(".", ",") : "—");
  const isaretli = (x, h = 1) => (typeof x === "number" ? (x >= 0 ? "+" : "−") + Math.abs(x).toFixed(h).replace(".", ",") : "—");
  function kisaAd(k) {
    if (k.madde_no) return `Md. ${k.madde_no}`;
    const t = k.bolum || k.baslik || "Belge";
    return t.length > 38 ? t.slice(0, 36) + "…" : t;
  }

  /* Tercihler: tarayıcı saklamazsa (gizli mod vb.) sessizce varsayılana döner */
  const tercih = {
    oku(ad, vars) { try { return localStorage.getItem(ad) ?? vars; } catch { return vars; } },
    yaz(ad, d) { try { localStorage.setItem(ad, d); } catch { /* yok say */ } },
  };
  const BOYUTLAR = [["100%", "normal"], ["112.5%", "büyük"], ["125%", "çok büyük"]];
  function temaUygula(t) {
    document.documentElement.dataset.tema = t;
    el.tema.setAttribute("aria-label", t === "koyu" ? "Açık temaya geç" : "Koyu temaya geç");
  }
  function boyutUygula(i) {
    document.documentElement.style.fontSize = BOYUTLAR[i][0];
    const sonraki = BOYUTLAR[(i + 1) % BOYUTLAR.length][1];
    el.yaziBoyutu.setAttribute("aria-label", `Yazı boyutu: ${BOYUTLAR[i][1]}. ${sonraki} yapmak için basın`);
  }
  let tema = tercih.oku("tema", window.matchMedia("(prefers-color-scheme: dark)").matches ? "koyu" : "acik");
  let boyut = Number(tercih.oku("yazi_boyutu", "0")) || 0;
  temaUygula(tema); boyutUygula(boyut);
  el.tema.addEventListener("click", () => { tema = tema === "koyu" ? "acik" : "koyu"; temaUygula(tema); tercih.yaz("tema", tema); });
  el.yaziBoyutu.addEventListener("click", () => { boyut = (boyut + 1) % BOYUTLAR.length; boyutUygula(boyut); tercih.yaz("yazi_boyutu", String(boyut)); });

  /* Görünümler */
  function goster(ad) {
    for (const g of ["acilis", "cevap", "bakimda"]) el[g].hidden = g !== ad;
    document.body.dataset.gorunum = ad;            // sol menü ve soru kutusu buna göre görünür (stil.css)
    el.deg.hidden = !(uzman && ad === "cevap");
    menuKapat(false);
    el.kaydir.scrollTop = 0;
  }
  function duyur(metin) { el.duyuru.textContent = ""; setTimeout(() => { el.duyuru.textContent = metin; }, 50); }

  /* Sağlık ve bakım */
  let bakimZamanlayici = null;
  async function saglikKontrol() {
    try {
      const r = await fetch("/api/saglik", { cache: "no-store" });
      const d = await r.json();
      return Boolean(d.hazir);
    } catch { return false; }
  }
  function bakimaGec() {
    goster("bakimda");
    if (bakimZamanlayici) return;
    const dene = async () => {
      const saat = new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
      el.bakimZaman.textContent = `Son kontrol ${saat} · Sayfa her dakika yeniden dener`;
      if (await saglikKontrol()) { clearInterval(bakimZamanlayici); bakimZamanlayici = null; goster("acilis"); duyur("Sistem yeniden kullanılabilir."); }
    };
    dene();
    bakimZamanlayici = setInterval(dene, 60000);
  }
  el.yenidenDene.addEventListener("click", async () => {
    el.yenidenDene.disabled = true;
    if (await saglikKontrol()) { clearInterval(bakimZamanlayici); bakimZamanlayici = null; goster("acilis"); }
    el.yenidenDene.disabled = false;
  });

  /* ---------- Karşılama ve "daha etkili soru" mesajları: cevap gibi kelime kelime yazılır ----------
     Yazı, "Hareketi azalt" ayarı açıkken de kelime kelime gelir (cevaplar da öyle akıyor; kayma ya da zıplama yok). */
  const KELIME_MS = 50, CUMLE_MS = 260;
  function kelimeKelime(balon, { gecikme = 900, her = null, bitince = null } = {}) {
    const bekle_ = balon.querySelector(".yaziyor"), kok = balon.querySelector(".tanitim-metni");
    if (!kok.dataset.hazir) {                       // her kelimeyi bir <span>'a al (bir kez)
      const gez = document.createTreeWalker(kok, NodeFilter.SHOW_TEXT), metinler = [];
      while (gez.nextNode()) if (gez.currentNode.data.trim()) metinler.push(gez.currentNode);
      for (const t of metinler) {
        const parca = document.createDocumentFragment();
        for (const k of t.data.match(/\s*\S+\s*/g)) { const s = document.createElement("span"); s.className = "k"; s.textContent = k; parca.append(s); }
        t.replaceWith(parca);
      }
      kok.dataset.hazir = "1";
    }
    const kelimeler = [...kok.querySelectorAll(".k")], bloklar = kok.querySelectorAll("p, h2, .not, .notlar");
    for (const x of [...kelimeler, ...bloklar]) x.hidden = true;
    kok.hidden = true; bekle_.hidden = false;
    balon.setAttribute("aria-busy", "true");
    let i = 0, zaman = null, bitti = false;
    const birKelime = () => {
      const s = kelimeler[i++];
      s.hidden = false;
      for (let b = s.parentElement; b && b !== kok; b = b.parentElement) b.hidden = false;
      const onceki = kok.querySelector(".imlec"); if (onceki) onceki.classList.remove("imlec");
      s.classList.add("imlec");
      return s.textContent;
    };
    const bitir = () => {
      if (bitti) return;
      bitti = true; clearTimeout(zaman);
      bekle_.hidden = true; kok.hidden = false;
      while (i < kelimeler.length) birKelime();
      const son = kok.querySelector(".imlec"); if (son) son.classList.remove("imlec");
      balon.removeAttribute("aria-busy");
      if (bitince) bitince();
    };
    const adim = () => {
      if (i >= kelimeler.length) { bitir(); return; }
      const k = birKelime();
      if (her) her();
      zaman = setTimeout(adim, /[.?!][”"]?\s*$/.test(k) ? CUMLE_MS : KELIME_MS);
    };
    const basla = () => { if (bitti) return; zaman = setTimeout(() => { bekle_.hidden = true; kok.hidden = false; adim(); }, gecikme); };
    if (document.hidden) document.addEventListener("visibilitychange", basla, { once: true });   // arka sekmede açıldıysa görününce başlar
    else basla();
    return bitir;
  }
  let tanitimBitir = () => {}, ipucuBitir = () => {};
  function tanitimYaz() {
    tanitimBitir = kelimeKelime(el.tanitim, { gecikme: 1100, bitince: () => { el.ipucuAc.hidden = false; } });
  }
  function ipucuSifirla() {                         // ana sayfaya dönünce düğme geri gelir, sayfa kısa kalır
    ipucuBitir();
    el.ipucuSohbet.hidden = true; el.ipucuAc.hidden = false;
  }
  el.ipucuAc.addEventListener("click", () => {
    el.ipucuAc.hidden = true; el.ipucuSohbet.hidden = false;
    // Yazı uzadıkça alan aşağı kayar; soru balonu üstten kaybolmaz, kullanıcı kendisi kaydırırsa bırakılır
    let takip = true;
    const birak = () => { takip = false; };
    for (const o of ["wheel", "touchmove", "keydown"]) el.kaydir.addEventListener(o, birak, { once: true, passive: true });
    const izle = () => {
      if (!takip) return;
      const enCok = el.ipucuSohbet.offsetTop - 16;
      el.kaydir.scrollTop = Math.max(el.kaydir.scrollTop, Math.min(enCok, el.kaydir.scrollHeight - el.kaydir.clientHeight));
    };
    izle();
    ipucuBitir = kelimeKelime(el.ipucuBalon, { gecikme: 1000, her: izle, bitince: izle });
    el.kaydir.focus({ preventScroll: true });
    duyur("Cevap yazılıyor.");
  });

  /* ---------- Sol menü: örnek sorular (kutu → kategoriler → sorular) ---------- */
  function menuAc() {
    document.body.classList.add("yan-acik"); el.perde.hidden = false;
    if (el.ornekAc.getAttribute("aria-expanded") !== "true") ornekleriAcKapat(true);
    el.yanKapat.focus();
  }
  function menuKapat(odakGeri) {
    if (!document.body.classList.contains("yan-acik")) return;
    document.body.classList.remove("yan-acik"); el.perde.hidden = true;
    if (odakGeri) el.yanAc.focus();
  }
  function ornekleriAcKapat(ac) {
    el.ornekAc.setAttribute("aria-expanded", String(ac));
    el.kategoriler.hidden = !ac;
  }
  const OK = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>';
  el.kategoriler.innerHTML = ORNEK_SORULAR.map((k, i) =>
    `<div class="kategori"><button type="button" class="kategori-dugme" aria-expanded="false" aria-controls="kat-${i}"><span>${kacis(k.ad)}</span><span class="ok">${OK}</span></button>`
    + `<ul id="kat-${i}" class="ornek-liste" hidden>${k.sorular.map((q) => `<li><button type="button" data-ornek="${kacis(q)}">${kacis(q)}</button></li>`).join("")}</ul></div>`).join("");
  el.ornekAc.addEventListener("click", () => ornekleriAcKapat(el.ornekAc.getAttribute("aria-expanded") !== "true"));
  el.kategoriler.addEventListener("click", (e) => {
    const kat = e.target.closest(".kategori-dugme");
    if (kat) {
      const ac = kat.getAttribute("aria-expanded") !== "true";
      for (const b of el.kategoriler.querySelectorAll(".kategori-dugme")) {      // aynı anda tek kategori açık
        const a = b === kat && ac;
        b.setAttribute("aria-expanded", String(a));
        document.getElementById(b.getAttribute("aria-controls")).hidden = !a;
      }
      return;
    }
    const ornek = e.target.closest("[data-ornek]");
    if (!ornek) return;
    menuKapat(false);
    el.soru.value = ornek.dataset.ornek;            // kutuya yazılır; kullanıcı isterse değiştirip gönderir
    boyuAyarla();
    el.soru.focus();
    el.soru.setSelectionRange(el.soru.value.length, el.soru.value.length);
    el.yazmaKutu.classList.remove("parla"); void el.yazmaKutu.offsetWidth; el.yazmaKutu.classList.add("parla");
  });
  /* Geniş ekranda menü gizlenip gösterilebilir; seçim bu tarayıcıda hatırlanır */
  function menuGizle(gizli, odak) {
    document.body.classList.toggle("yan-gizli", gizli);
    tercih.yaz("fbe_menu", gizli ? "gizli" : "acik");
    if (odak) (gizli ? el.yanGenislet : el.yanDaralt).focus();
  }
  document.body.classList.toggle("yan-gizli", tercih.oku("fbe_menu", "acik") === "gizli");
  setTimeout(() => document.body.classList.add("yan-gecisli"), 60);      // ilk açılışta kayma animasyonu olmasın
  el.yanDaralt.addEventListener("click", () => menuGizle(true, true));
  el.yanGenislet.addEventListener("click", () => menuGizle(false, true));
  el.yanAc.addEventListener("click", menuAc);
  el.yanKapat.addEventListener("click", () => menuKapat(true));
  el.perde.addEventListener("click", () => menuKapat(true));

  /* ---------- Soru kutusu ---------- */
  function boyuAyarla() {
    el.soru.style.height = "auto";
    el.soru.style.height = `${Math.min(el.soru.scrollHeight, 168)}px`;
  }
  const NOT = el.yazmaNot.textContent;
  function notGuncelle() {
    const n = el.soru.value.length, m = seciliModel();
    el.yazmaNot.textContent = n > 420 ? `${n} / 500 karakter`
      : m && m.dis ? `${m.ad} seçili: sorunuz ve bulunan kaynak metinleri Google’a gönderilir. Kişisel bilgi yazmayın.` : NOT;
    el.yazmaNot.classList.toggle("dikkat", Boolean(m && m.dis));
  }
  el.soru.addEventListener("input", () => { boyuAyarla(); notGuncelle(); el.soruHata.hidden = true; });

  /* ---------- Model seçimi (yalnızca uzman/yönetici; öğrenciden gelen seçimi kapı da reddeder) ---------- */
  let modeller = [], modelNo = 0;
  const seciliModel = () => modeller[modelNo] || null;
  function modelleriKur(liste) {
    modeller = liste;
    el.model.hidden = modeller.length < 2;
    el.modelListe.innerHTML = modeller.map((m, i) =>
      `<li role="option" id="model-${i}" data-i="${i}"><span class="model-ust"><strong>${kacis(m.ad)}</strong><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7"/></svg></span><span class="model-aciklama">${kacis(m.aciklama)}</span></li>`).join("");
    modelSec(0);
  }
  function modelSec(i) {
    modelNo = i;
    if (!modeller[i]) return;
    el.modelAd.textContent = modeller[i].ad;
    [...el.modelListe.children].forEach((li, k) => li.setAttribute("aria-selected", String(k === i)));
    notGuncelle();
  }
  let imlecModel = 0;
  function modelImlec(i) {
    imlecModel = (i + modeller.length) % modeller.length;
    [...el.modelListe.children].forEach((li, k) => li.classList.toggle("imlecli", k === imlecModel));
    el.modelListe.setAttribute("aria-activedescendant", `model-${imlecModel}`);
  }
  function modelListesi(ac, odak) {
    el.modelListe.hidden = !ac;
    el.modelDugme.setAttribute("aria-expanded", String(ac));
    if (ac) { modelImlec(modelNo); el.modelListe.focus(); } else if (odak) el.modelDugme.focus();
  }
  el.modelDugme.addEventListener("click", () => modelListesi(el.modelListe.hidden, true));
  el.modelListe.addEventListener("click", (e) => {
    const li = e.target.closest("[data-i]");
    if (li) { modelSec(Number(li.dataset.i)); modelListesi(false, false); el.soru.focus(); }
  });
  el.modelListe.addEventListener("pointermove", (e) => { const li = e.target.closest("[data-i]"); if (li) modelImlec(Number(li.dataset.i)); });
  el.modelListe.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") modelImlec(imlecModel + 1);
    else if (e.key === "ArrowUp") modelImlec(imlecModel - 1);
    else if (e.key === "Enter" || e.key === " ") { modelSec(imlecModel); modelListesi(false, true); }
    else if (e.key === "Escape" || e.key === "Tab") modelListesi(false, true);
    else return;
    e.preventDefault();
  });
  document.addEventListener("click", (e) => { if (!el.modelListe.hidden && !e.target.closest("#model")) modelListesi(false, false); });

  /* Bir sorunun durumu */
  let aktif = null;   // { ctrl, soru, metin, kaynaklar, nolar, atiflar, bitti }

  const IKON = {
    tamam: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7"/></svg>',
    uyari: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7.5v5.5M12 16.5v.01"/></svg>',
    kisa: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h9"/></svg>',
    ara: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2M8.5 11h5"/></svg>',
    ac: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7M8 7h9v9"/></svg>',
  };

  function ilerleme(adimlar) {
    el.durumAlani.innerHTML = `<ol class="ilerleme" aria-label="İlerleme">${adimlar.map(([durum, metin]) =>
      durum === "tamam" ? `<li>${IKON.tamam}${kacis(metin)}</li>`
        : `<li class="simdi"><span class="nokta-canli" aria-hidden="true"></span>${kacis(metin)}</li>`).join("")}</ol>`;
  }

  function siraGoster(onunde, tahmini) {
    const sure = tahmini <= 2 ? "sıranız birkaç saniye içinde gelecek" : `tahmini bekleme yaklaşık <strong>${tahmini} saniye</strong>`;
    el.durumAlani.innerHTML = `<h3 class="durum-baslik">Sorunuz sırada</h3>
      <p class="durum-metin">Şu an başka sorular yanıtlanıyor. Önünüzde <strong>${onunde} soru</strong> var; ${sure}.</p>
      <div class="cubuk" aria-hidden="true"><span></span></div>
      <p class="ipucu ust-bosluk">Bu sayfayı kapatmayın; sıranız gelince cevap kendiliğinden başlar.</p>`;
  }

  function metniCiz(akarken) {
    el.metin.classList.toggle("yaziliyor", akarken);
    el.metin.innerHTML = mdHtml(aktif.metin, aktif.nolar, akarken);
  }

  const acYazisi = (b) => (b.tur === "Duyuru" ? "Duyuruyu aç" : b.tur === "Bilgi sayfası" ? "Sayfayı aç" : "Belgeyi aç");

  function kaynaklariCiz() {
    const k = aktif.kaynaklar;
    el.kaynaklar.hidden = k.length === 0;
    if (!k.length) return;
    let { atifli, diger } = kaynakGruplari(k, aktif.atiflar);
    const akisSuruyor = !aktif.bitti && atifli.length === 0;
    if (akisSuruyor) { atifli = kaynakGruplari(k, new Set(k.map((x) => x.n))).atifli; diger = []; }
    const kart = (g, anaListe) => {
      const b = g.belge;
      const tur = [b.tur, b.tarih].filter(Boolean).join(" · ");
      const acYazi = acYazisi(b);
      const ac = b.url ? `<a class="kaynak-ac" href="${kacis(b.url)}" target="_blank" rel="noopener noreferrer">${acYazi}${IKON.ac}<span class="gorunmez"> (yeni sekmede açılır)</span></a>` : "";
      const satirlar = g.satirlar.map((s) => {
        if (!uzman) return `<li id="k${s.n}"><span class="no">${s.n}</span><span>${kacis(satirEtiketi(s))}</span></li>`;
        const puan = typeof s.rerank_puani === "number" ? `${sayi(s.uygunluk)} (ham ${isaretli(s.rerank_puani)})` : (s.komsu ? "komşu parça" : "—");
        return `<li id="k${s.n}" class="satir-uzman"><span class="no">${s.n}</span><span>${kacis(satirEtiketi(s))}${s.komsu ? ' <span class="soluk">(komşu)</span>' : ""}</span><span class="puan">${puan}</span>`
          + `<details class="parca-ac"><summary>Parçayı gör</summary><div class="parca-baglam">${kacis(s.baglam_basligi || "")}</div><div class="parca-metin">${kacis(s.metin || "")}</div></details></li>`;
      }).join("");
      const pdf = anaListe && b.pdf && g.satirlar.some((s) => s.madde_no)
        ? `<p class="pdf-not">PDF’de sayfa numarası yok; belgeyi açınca madde numarasıyla arayın (örn. “Madde ${kacis(g.satirlar[0].madde_no)}”).</p>` : "";
      return `<div class="kart kaynak"><div class="kaynak-ust"><div class="kaynak-ad"><div class="ad">${kacis(b.baslik || "Belge")}</div><div class="tur">${kacis(tur)}</div></div>${ac}</div><ul class="kaynak-satirlar">${satirlar}</ul>${pdf}</div>`;
    };
    el.kaynakListesi.innerHTML = atifli.map((g) => kart(g, true)).join("");
    el.kaynakAlt.textContent = akisSuruyor ? "· bakılan belgeler" : atifli.length ? "· cevapta atıf yapılanlar" : "";
    const digerSayisi = diger.reduce((t, g) => t + g.satirlar.length, 0);
    el.diger.hidden = digerSayisi === 0;
    el.digerBaslik.textContent = atifli.length ? `Ayrıca bakılan kaynaklar (${digerSayisi})` : `Bakılan kaynaklar (${digerSayisi})`;
    el.digerEk.hidden = !(aktif.bitti && atifli.length);
    el.digerListesi.innerHTML = diger.map((g) => kart(g, false)).join("");
  }

  function durumKarti(html) { el.durumAlani.innerHTML = html; }

  /* ---------- Sahne arkası (uzman/yönetici): süre çubuğu, sorgu, aday tablosu ---------- */
  const SURE_PARCALARI = [   // renk varlığı izler (sabit sıra): arama 1, reranker 2, okuma 3, yazma 4, yeniden yazma 5
    ["arama", "Arama (embedding + kelime)", "seri-1", (z) => (z.embedding || 0) + (z.arama || 0)],
    ["reranker", "Reranker", "seri-2", (z) => z.reranker || 0],
    ["yeniden_yazma", "Sorguyu yeniden yazma", "seri-5", (z) => z.yeniden_yazma || 0],
    ["okuma", "Girdiyi okuma", "seri-3", (z) => z.okuma || 0],
    ["yazma", "Yazma", "seri-4", (z) => z.yazma || 0],
    ["diger", "Diğer", "seri-notr", (z) => z.diger || 0],
  ];
  const DURUMLAR = {
    modele_gitti: ["Modele gitti", "seri-1"], komsu_olarak_gitti: ["Komşu olarak gitti", "seri-3"],
    dinamik_kesildi: ["Dinamik kesmeyle atıldı", "seri-2"], ilk_k_disinda: ["İlk 5'in dışında", ""],
    esik_alti: ["Eşik altı", ""], kullanilmadi: ["Kullanılmadı", ""],
  };
  el.sahne.addEventListener("toggle", () => tercih.yaz("fbe_sahne_acik", el.sahne.open ? "1" : "0"));
  function sahneCiz() {
    const v = aktif.sahne;
    if (!uzman || !v) return;
    if (el.sahne.hidden) { el.sahne.open = tercih.oku("fbe_sahne_acik", "0") === "1"; el.sahne.hidden = false; }
    // Süre
    const z = v.zaman;
    if (z && typeof z.toplam === "number") {
      const parcalar = SURE_PARCALARI.map(([a, ad, renk, f]) => [a, ad, renk, f(z)]).filter((p) => p[3] >= 0.01);
      const top = parcalar.reduce((t, p) => t + p[3], 0) || 1;
      el.sahneSure.innerHTML = `<div class="sure-cubuk" role="img" aria-label="${kacis(parcalar.map((p) => `${p[1]} ${sayi(p[3])} sn`).join(", "))}">`
        + parcalar.map((p) => `<span class="sure-parca ${p[2]}" data-oran="${p[3] / top}" data-ipucu="${kacis(`${p[1]}: ${sayi(p[3])} sn (%${Math.round(100 * p[3] / top)})`)}"></span>`).join("")
        + `</div><ul class="lejant">${parcalar.map((p) => `<li><span class="kutu ${p[2]}"></span>${kacis(p[1])} <span class="deger">${sayi(p[3])} sn</span></li>`).join("")}</ul>`
        + `<p class="sure-ozet">Toplam ${sayi(z.toplam, 1)} sn`
        + (typeof z.yazma_hizi === "number" ? ` · yazma hızı ${sayi(z.yazma_hizi, 0)} token/sn` : "")
        + (typeof aktif.kuyrukBekleme === "number" ? ` · bundan önce kuyrukta bekleme ${sayi(aktif.kuyrukBekleme, 1)} sn` : "") + "</p>";
      el.sahneSure.querySelectorAll(".sure-parca").forEach((p) => { p.style.flex = `${Number(p.dataset.oran)} 0 0`; });
    } else {
      el.sahneSure.innerHTML = `<p class="sahne-not">Süreler cevap bitince görünür.</p>`;
    }
    // Sorgu
    const g = v.genisletme || {};
    const ek = (g.eklenen || []).map((e) => `<span class="sozluk-cip">${kacis(e.ifade)} → ${kacis(e.karsilik)}</span>`).join("");
    const aa = v.arama_ayari || {};
    const yontem = String(aa.yontem || "").startsWith("agirlik:") ? `hibrit arama (kelime ağırlığı ${String(aa.yontem).split(":")[1].replace(".", ",")})` : (aa.yontem || "arama");
    const yeni = (v.aramalar || []).find((a) => a.tur === "yeniden_yazilmis");
    el.sahneSorgu.innerHTML = (ek ? `<div class="sozluk-cipler">${ek}</div>` : `<p class="sahne-not">Sözlükte eşleşen günlük ifade yok.</p>`)
      + (yeni ? `<p class="sahne-not">Soru mevzuat diline çevrilip yeniden arandı: “${kacis(yeni.ek_metin || "")}” — ${yeni.secildi ? "yeni arama kullanıldı" : "ilk arama daha iyiydi, o kullanıldı"}.</p>` : "")
      + `<p class="sahne-not">${kacis(yontem)} → ilk ${aa.reranker_aday || "?"} aday reranker ile yeniden sıralandı`
      + (aa.eski_ceza ? ` (eski dönem duyurularına −${sayi(aa.eski_ceza, 0)})` : "") + ` → ilk ${aa.getirilecek_parca || 5} içinden dinamik kesme.</p>`;
    // Karar: adım adım
    const e = v.esik || {}, d = v.dinamik || {};
    const secili = (v.aramalar || []).find((a) => a.secildi) || (v.aramalar || [])[0];
    const giden = secili ? secili.adaylar.filter((x) => x.durum === "modele_gitti").length : 0;
    const komsu = (v.komsu || []).length;
    const fark = typeof d.sinir_puan === "number" && typeof e.en_iyi_rr === "number" ? e.en_iyi_rr - d.sinir_puan : null;
    const adaySayisi = secili ? secili.adaylar.length : 0;
    const adimlar = [`<strong>Arama:</strong> ${adaySayisi} aday parça bulundu ve reranker modeli soruyla ne kadar ilgili olduklarına göre puanladı (yüksek puan = daha ilgili).`];
    if (!e.gecti) {
      adimlar.push(`<strong>Kapsam kontrolü:</strong> en iyi adayın puanı ${isaretli(e.en_iyi_rr, 2)}, kapsam eşiği ${isaretli(e.esik, 1)}. En iyi aday bile eşiğin altında kaldığı için soru <strong>kapsam dışı</strong> sayıldı.`);
      adimlar.push("Model hiç çağrılmadı; kullanıcıya kapsam dışı mesajı gösterildi.");
    } else {
      adimlar.push(`<strong>Kapsam kontrolü:</strong> en iyi adayın puanı ${isaretli(e.en_iyi_rr, 2)}, kapsam eşiği ${isaretli(e.esik, 1)} → eşiğin üstünde, soru cevaplanabilir.`);
      adimlar.push(`<strong>Seçim:</strong> en yüksek puanlı ${aa.getirilecek_parca || 5} aday alındı`
        + (fark !== null ? `; bunlardan en iyiden ${sayi(fark, 0)} puandan fazla geride kalanlar atıldı (kesme sınırı ${isaretli(d.sinir_puan, 2)}, en az ${d.en_az} parça kalır).` : "."));
      adimlar.push(`<strong>Cevap:</strong> modele ${giden} parça gitti${komsu ? ` (+${komsu} komşu parça)` : ""}; model yalnızca bunları okuyarak yazdı.`);
    }
    el.sahneKarar.innerHTML = adimlar.map((a) => `<li>${a}</li>`).join("");

    // Puan şeridi (tek grafik) + aday listesi
    const neden = (a, ar) => {
      if (a.durum === "kullanilmadi") return "Bu arama kullanılmadı.";
      if (a.durum === "esik_alti") return a.rr_sirasi === 1 ? `En iyi aday bu; puanı kapsam eşiğinin (${isaretli(e.esik, 1)}) altında → soru kapsam dışı sayıldı.` : "Soru kapsam dışı sayıldığı için kullanılmadı.";
      if (a.durum === "komsu_olarak_gitti") return "Puanı düşüktü ama modele giden bir maddenin devamı olduğu için eklendi.";
      if (a.durum === "ilk_k_disinda") return `Sırası ${a.rr_sirasi}; yalnızca ilk ${aa.getirilecek_parca || 5} adaya bakılır.`;
      const geri = typeof e.en_iyi_rr === "number" && typeof a.rr === "number" ? e.en_iyi_rr - a.rr : null;
      if (a.durum === "dinamik_kesildi") return `En iyiden ${sayi(geri, 1)} puan geride (izin verilen ${sayi(fark, 0)}) → atıldı.`;
      if (a.rr_sirasi === 1) return "En yüksek puanlı aday.";
      return geri !== null && fark !== null ? `En iyiden ${sayi(geri, 1)} puan geride (izin verilen ${sayi(fark, 0)}) → tutuldu.` : `İlk ${aa.getirilecek_parca || 5} içinde.`;
    };
    const blok = (ar) => {
      const ad = ar.adaylar.filter((x) => typeof x.rr === "number");
      if (!ad.length) return `<p class="sahne-not">Reranker puanı yok.</p>`;
      const kd = !e.gecti;
      const cizgiler = [];
      if (typeof e.esik === "number") cizgiler.push(["esik", e.esik, `kapsam eşiği ${isaretli(e.esik, 1)}`]);
      if (ar.secildi && !kd && typeof d.sinir_puan === "number") cizgiler.push(["sinir", d.sinir_puan, `kesme sınırı ${isaretli(d.sinir_puan, 1)}`]);
      const degerler = [...ad.map((x) => x.rr), ...cizgiler.map((c) => c[1])];
      let alt = Math.min(...degerler), ust = Math.max(...degerler);
      const pay = Math.max(0.6, (ust - alt) * 0.06); alt -= pay; ust += pay;
      const x = (p) => ((p - alt) / (ust - alt)).toFixed(4);
      const adim = ust - alt <= 7 ? 1 : ust - alt <= 16 ? 2 : 5;
      const isaretler = [];
      for (let t = Math.ceil(alt / adim) * adim; t <= ust; t += adim) isaretler.push(t);
      // Bölge: cevaplanan soruda kesme sınırının sağı ("modele gidebilir"), kapsam dışında eşiğin solu
      const bolge = kd && typeof e.esik === "number" ? [0, x(e.esik), "eşik altı", "kirmizi"]
        : cizgiler.find((c) => c[0] === "sinir") ? [x(d.sinir_puan), 1, "modele gidebilir", "mavi"] : null;
      const durumlar = [...new Set(ad.map((a) => a.durum))];
      return `<div class="serit" aria-hidden="true">`
        + `<div class="serit-etiketler">${cizgiler.map((c) => `<span class="serit-etiket ${c[0]}" data-x="${x(c[1])}"><i></i>${kacis(c[2])}</span>`).join("")}</div>`
        + `<div class="serit-alan">`
        + (bolge ? `<div class="serit-bolge ${bolge[3]}" data-x0="${bolge[0]}" data-x1="${bolge[1]}"><span>${bolge[2]}</span></div>` : "")
        + cizgiler.map((c) => `<span class="serit-cizgi ${c[0]}" data-x="${x(c[1])}"></span>`).join("")
        + ad.map((a) => { const r = (DURUMLAR[a.durum] || ["", ""])[1]; return `<span class="serit-nokta ${r || "bos"}" data-x="${x(a.rr)}" data-ipucu="${kacis(`${a.rr_sirasi}. ${a.baslik || ""} · ${isaretli(a.rr, 2)} · ${(DURUMLAR[a.durum] || [a.durum])[0]}`)}">${a.rr_sirasi}</span>`; }).join("")
        + `</div><div class="serit-eksen">${isaretler.map((t) => `<span data-x="${x(t)}">${isaretli(t, 0)}</span>`).join("")}</div>`
        + `<p class="serit-aciklama">← daha az ilgili · reranker puanı · daha ilgili →</p></div>`
        + `<ul class="lejant">${durumlar.map((s) => { const [ad_, r] = DURUMLAR[s] || [s, ""]; return `<li><span class="kutu yuvarlak ${r || "bos"}"></span>${kacis(ad_)}</li>`; }).join("")}</ul>`
        + `<ol class="aday-liste" aria-label="Aday parçalar, reranker sırasıyla">${ar.adaylar.map((a) => {
          const [durumAd, renk] = DURUMLAR[a.durum] || [a.durum, ""];
          const deg = a.arama_sirasi - a.rr_sirasi;
          const sira = `arama sırası ${a.arama_sirasi}${deg ? ` → ${a.rr_sirasi} (${deg > 0 ? "↑" : "↓"}${Math.abs(deg)})` : ""}`;
          const eski = a.eski ? ` · eski dönem duyurusu: ham puandan ${sayi(aa.eski_ceza, 0)} düşüldü (${isaretli(a.rr_ham, 2)} → ${isaretli(a.rr, 2)})` : "";
          return `<li class="aday"><span class="aday-no ${renk || "bos"}">${a.rr_sirasi}</span><div class="aday-govde">`
            + `<div class="aday-ust"><span class="aday-ad">${kacis(a.baslik || "Belge")}</span><span class="aday-puan">${isaretli(a.rr, 2)}</span></div>`
            + `<div class="aday-alt">${kacis(satirEtiketi(a))} · ${sira}${kacis(eski)}</div>`
            + `<div class="aday-durum"><strong>${kacis(durumAd)}${a.n ? ` [${a.n}]` : ""}</strong> — ${kacis(neden(a, ar))}</div>`
            + (a.metin ? `<details class="parca-ac"><summary>Metni gör</summary><div class="parca-metin">${kacis(a.metin)}</div></details>` : "")
            + `</div></li>`;
        }).join("")}</ol>`;
    };
    const diger = (v.aramalar || []).filter((a) => a !== secili);
    el.sahneAdaylar.innerHTML = (secili ? blok(secili) : `<p class="sahne-not">Arama kaydı yok.</p>`)
      + diger.map((a) => `<details class="parca-ac"><summary>${a.tur === "yeniden_yazilmis" ? "Yeniden yazılmış sorguyla yapılan arama" : "İlk arama"} (kullanılmadı)</summary>${blok(a)}</details>`).join("");
    seritleriYerlestir();
  }
  /* Şerit: konumlar CSS ile değil burada verilir (CSP satır içi stile izin vermez; CSSOM'a verir).
     Yakın puanlı noktalar üst üste binmesin diye satırlara (şeritlere) dağıtılır. */
  function seritleriYerlestir() {
    el.sahneAdaylar.querySelectorAll(".serit").forEach((s) => {
      const alan = s.querySelector(".serit-alan");
      const W = alan.clientWidth;
      if (!W) return;
      s.querySelectorAll("[data-x]").forEach((n) => {
        n.style.left = `${(100 * Number(n.dataset.x)).toFixed(2)}%`;
        n.classList.toggle("sag", Number(n.dataset.x) > 0.62);
      });
      // Alt satırdaki etiket (kesme sınırı), üst satırdan inen eşik çizgisini kesiyorsa diğer yöne açılır
      const esikX = s.querySelector(".serit-cizgi.esik"), sinirE = s.querySelector(".serit-etiket.sinir");
      if (esikX && sinirE) {
        const ex = Number(esikX.dataset.x) * W, sx = Number(sinirE.dataset.x) * W, g = sinirE.offsetWidth;
        const saga = !sinirE.classList.contains("sag");
        if ((saga && ex > sx && ex < sx + g + 6) || (!saga && ex < sx && ex > sx - g - 6)) sinirE.classList.toggle("sag");
      }
      s.querySelectorAll(".serit-bolge").forEach((b) => {
        const x0 = Number(b.dataset.x0), x1 = Number(b.dataset.x1);
        b.style.left = `${(100 * x0).toFixed(2)}%`; b.style.width = `${(100 * (x1 - x0)).toFixed(2)}%`;
      });
      const noktalar = [...s.querySelectorAll(".serit-nokta")].sort((a, b) => Number(a.dataset.x) - Number(b.dataset.x));
      const sonlar = [];
      for (const n of noktalar) {
        const px = Number(n.dataset.x) * W;
        let serit = sonlar.findIndex((son) => px - son >= 26);
        if (serit === -1) { serit = sonlar.length; sonlar.push(px); } else sonlar[serit] = px;
        n.style.top = `${30 + serit * 28}px`;
      }
      alan.style.height = `${30 + Math.max(1, sonlar.length) * 28 + 8}px`;
    });
  }
  window.addEventListener("resize", () => { if (aktif && aktif.sahne && !el.sahne.hidden) seritleriYerlestir(); });
  el.sahne.addEventListener("toggle", () => { if (el.sahne.open) seritleriYerlestir(); });
  // Basit ipucu (fareyle üzerine gelince / klavyeyle odaklanınca)
  function ipucuGoster(hedef, x, y) {
    el.sahneIpucu.textContent = hedef.dataset.ipucu;
    el.sahneIpucu.hidden = false;
    const g = el.sahneIpucu.offsetWidth;
    el.sahneIpucu.style.left = `${Math.min(x + 12, window.scrollX + document.documentElement.clientWidth - g - 8)}px`;
    el.sahneIpucu.style.top = `${y + 14}px`;
  }
  el.sahne.addEventListener("pointermove", (e) => {
    const h = e.target.closest("[data-ipucu]");
    if (h) ipucuGoster(h, e.pageX, e.pageY); else el.sahneIpucu.hidden = true;
  });
  el.sahne.addEventListener("pointerleave", () => { el.sahneIpucu.hidden = true; });

  /* ---------- Atıf önizleme kartı (position: fixed; ortadaki alan kayınca atıfla birlikte taşınır) ---------- */
  let kartAtif = null;
  el.kaydir.addEventListener("scroll", () => {
    if (el.atifKart.hidden || !kartAtif) return;
    const r = kartAtif.getBoundingClientRect(), k = el.kaydir.getBoundingClientRect();
    if (r.bottom < k.top || r.top > k.bottom) kartKapat(false); else konumla(kartAtif);
  }, { passive: true });
  function listedeGoster(n) {
    const hedef = document.getElementById("k" + n);
    if (!hedef) return;
    const kapali = hedef.closest("details");
    if (kapali) kapali.open = true;
    hedef.scrollIntoView({ behavior: "smooth", block: "center" });
    hedef.classList.add("vurgu");
    setTimeout(() => hedef.classList.remove("vurgu"), 1800);
  }
  function kartKapat(odakGeri) {
    if (el.atifKart.hidden) return;
    el.atifKart.hidden = true;
    if (kartAtif) { kartAtif.setAttribute("aria-expanded", "false"); if (odakGeri) kartAtif.focus(); }
    kartAtif = null;
  }
  function konumla(a) {
    const kart = el.atifKart;
    if (window.matchMedia("(max-width: 640px)").matches) { kart.style.left = ""; kart.style.top = ""; return; }   // alttan açılan sayfa
    const r = a.getBoundingClientRect();
    const genislik = kart.offsetWidth, yukseklik = kart.offsetHeight;
    const sol = Math.max(12, Math.min(r.left - 24, document.documentElement.clientWidth - genislik - 12));
    let ust = r.bottom + 8;
    if (ust + yukseklik > window.innerHeight - 8)
      ust = r.top - 8 - yukseklik > 8 ? r.top - 8 - yukseklik : Math.max(8, window.innerHeight - yukseklik - 8);
    kart.style.left = `${Math.round(sol)}px`;
    kart.style.top = `${Math.round(ust)}px`;
  }
  function kartAc(a) {
    const n = Number(a.dataset.n), v = aktif.vurgular[Number(a.dataset.i)];
    const k = aktif.kaynaklar.find((x) => x.n === n);
    if (!k || typeof k.metin !== "string" || !k.metin) return false;
    if (kartAtif === a && !el.atifKart.hidden) { kartKapat(true); return true; }
    kartKapat(false);
    el.akNo.textContent = String(n);
    el.akAd.textContent = k.baslik || "Belge";
    el.akTur.textContent = [k.tur, k.tarih].filter(Boolean).join(" · ");
    el.akSatir.textContent = satirEtiketi(k);
    // Parça metni: yalnızca metin düğümleri ve <mark> (HTML olarak yorumlanmaz)
    const metin = k.metin, araliklar = v && v.n === n && v.guclu ? v.araliklar : [];
    el.akMetin.textContent = "";
    let onceki = 0, ilk = null;
    for (const [bas, son] of araliklar) {
      if (bas < onceki || son > metin.length) continue;
      el.akMetin.append(document.createTextNode(metin.slice(onceki, bas)));
      const m = document.createElement("mark");
      m.textContent = metin.slice(bas, son);
      el.akMetin.append(m);
      ilk = ilk || m;
      onceki = son;
    }
    el.akMetin.append(document.createTextNode(metin.slice(onceki)));
    const notlar = [ilk ? "İşaretli kısım, cevaptaki cümleye en çok benzeyen yerdir."
                        : "Bu cümlenin kaynakta birebir karşılığı işaretlenemedi; parçanın tamamını okuyun."];
    if (k.pdf && k.madde_no) notlar.push(`PDF’de sayfa numarası yok; belgeyi açınca “Madde ${k.madde_no}” diye arayın.`);
    if (uzman && v) notlar.push(`(Eşleşme puanı ${sayi(v.skor)})`);
    el.akNot.textContent = notlar.join(" ");
    if (k.url) {
      el.akAc.href = k.url;
      el.akAc.innerHTML = `${kacis(acYazisi(k))}${IKON.ac}<span class="gorunmez"> (yeni sekmede açılır)</span>`;
      el.akAc.hidden = false;
    } else el.akAc.hidden = true;
    el.atifKart.dataset.n = String(n);
    el.atifKart.hidden = false;
    konumla(a);
    el.akMetin.scrollTop = ilk ? Math.max(0, ilk.offsetTop - 16) : 0;
    a.setAttribute("aria-expanded", "true");
    kartAtif = a;
    el.atifKart.focus({ preventScroll: true });
    return true;
  }

  function sifirla(soru) {
    if (aktif && aktif.ctrl) aktif.ctrl.abort();
    kartKapat(false);
    el.sahne.hidden = true;
    aktif = { ctrl: new AbortController(), soru, metin: "", kaynaklar: [], nolar: new Set(), atiflar: new Set(), bitti: false };
    el.soruMetni.textContent = soru;
    el.meta.textContent = "";
    el.metin.innerHTML = ""; el.metin.className = "cevap-metni";
    el.ek.innerHTML = ""; el.alt.hidden = true;
    el.kaynaklar.hidden = true; el.diger.open = false;
    el.gb.hidden = true; el.gbDurum.textContent = ""; el.gbFormu.hidden = true; el.gbYorum.value = "";
    el.uzmanMeta.hidden = true; el.uzmanMeta.innerHTML = "";
    el.degFormu.hidden = true; el.degAciklama.textContent = "Cevap tamamlanınca buradan değerlendirebilirsiniz.";
    for (const b of el.gb.querySelectorAll("[data-puan]")) b.setAttribute("aria-pressed", "false");
    el.cevap.setAttribute("aria-busy", "true");
  }

  function bitir() {
    aktif.bitti = true;
    el.cevap.removeAttribute("aria-busy");
  }

  function hataGoster(tur, mesaj) {
    if (uzman) el.degAciklama.textContent = "Bu soru cevaplanamadığı için değerlendirme yok.";
    const yarim = aktif.metin.trim().length > 0;
    if (yarim) { metniCiz(false); el.metin.classList.add("yarim"); }
    const metinler = {
      baglanti: ["Cevap tamamlanamadı", yarim ? "Sunucuyla bağlantı kesildi. Yarım cevaba dayanarak işlem yapmayın." : "Sunucuyla bağlantı kurulamadı."],
      zaman_asimi: ["Cevap zamanında gelmedi", "Sunucu şu an yavaş yanıt veriyor."],
      yogun: ["Şu an çok yoğun", "Çok sayıda soru bekliyor. Birkaç dakika sonra tekrar deneyin."],
      bakimda: ["Sistem şu an bakımda", "Soru-cevap sunucusuna ulaşılamıyor."],
      gecersiz_soru: ["Soru geçersiz", "Soru 3 ile 500 karakter arasında olmalı."],
      sinir: ["Çok sık soru soruldu", "Lütfen biraz bekleyip tekrar deneyin."],
      ic_hata: ["Beklenmeyen bir hata oluştu", "Sorunuz işlenirken bir hata oluştu."],
    };
    // İkinci model hataları (yalnızca uzman görür): sebebi sunucu yazar, başka modele kendiliğinden geçilmez
    const [baslik, aciklama] = metinler[tur] || (String(tur).startsWith("dis_") && mesaj
      ? [`${aktif.modelAd || "Seçilen model"} cevap veremedi`, mesaj] : metinler.ic_hata);
    const kutu = `<div class="uyari-kutu hata">${IKON.uyari}<div><strong>${kacis(baslik)}</strong><span>${kacis(aciklama)}</span></div></div>
      <div class="durum-dugmeler"><button type="button" class="dugme-ana" data-eylem="tekrar">Yeniden dene</button>${
      String(tur).startsWith("dis_") && modeller[0] ? `<button type="button" class="dugme-ikinci" data-eylem="yerel">${kacis(modeller[0].ad)} ile cevapla</button>` : ""}</div>`;
    if (yarim) { el.durumAlani.innerHTML = ""; el.ek.innerHTML = kutu; } else { durumKarti(kutu); }
    bitir();
    duyur(baslik);
    if (tur === "bakimda") saglikKontrol().then((hazir) => { if (!hazir) bakimaGec(); });
  }

  function bittiIsle(v) {
    aktif.bitti = true;
    aktif.kayitId = v.kayit_id || null;
    el.gb.hidden = !aktif.kayitId;
    const sure = typeof v.sure === "number" ? `${Math.round(v.sure)} sn` : "";
    if (v.suzgec) {                       // talimat süzgeci (src/web/suzgec.py): cevap yerine sabit mesaj
      el.metin.innerHTML = "";
      el.kaynaklar.hidden = true;
      durumKarti(`<h3 class="durum-baslik">Bu isteği yanıtlayamıyorum</h3><p class="sabit-metin">${kacis(v.cevap)}</p>`);
      bitir(); uzmanBolumu(v); duyur("Bu istek yanıtlanamadı."); return;
    }
    if (v.kapsam_disi) {
      el.kaynaklar.hidden = true;
      durumKarti(`<h3 class="durum-baslik">Bu soru sistemin kapsamı dışında</h3>
        <p class="sabit-metin">${kacis(v.cevap)}</p>
        <p class="durum-metin ust-bosluk">Bunun yerine şunları sorabilirsiniz:</p>
        <div class="durum-dugmeler">
          <button type="button" class="cip" data-soru="Tez savunma jürisi kaç kişiden oluşur?">Tez savunma jürisi</button>
          <button type="button" class="cip" data-soru="Tezli yüksek lisans programının azami süresi nedir?">Öğrenim süreleri</button>
        </div>`);
      bitir(); uzmanBolumu(v); duyur("Bu soru sistemin kapsamı dışında."); return;
    }
    if (v.bilgi_yok) {
      el.metin.innerHTML = "";
      aktif.atiflar = new Set();
      kaynaklariCiz();
      durumKarti(`<h3 class="durum-baslik">${IKON.ara}Kaynaklarda bilgi bulunamadı</h3>
        <p class="sabit-metin">${kacis(v.cevap)}</p>
        <p class="durum-metin ust-bosluk">Soruyu farklı sözcüklerle yeniden sormayı deneyebilirsiniz.</p>`);
      el.meta.textContent = sure;
      bitir(); uzmanBolumu(v); duyur("Kaynaklarda bilgi bulunamadı."); return;
    }
    let metin = String(v.cevap || "");
    if (v.kisaltildi) metin = sonTamCumle(metin);
    aktif.metin = metin;
    aktif.atiflar = new Set((v.atiflar || []).filter((n) => aktif.nolar.has(n)));
    aktif.vurgular = Array.isArray(v.vurgular) ? v.vurgular : null;
    el.durumAlani.innerHTML = "";
    metniCiz(false);
    kaynaklariCiz();
    if (v.kisaltildi) {
      el.ek.innerHTML = `<div class="uyari-kutu notr">${IKON.kisa}<div><strong>Cevap uzun olduğu için kısaltıldı</strong><span>Ayrıntı için aşağıdaki kaynaklara bakın.</span></div></div>`;
    }
    const belgeSayisi = new Set(aktif.kaynaklar.filter((k) => aktif.atiflar.has(k.n)).map((k) => k.doc_id || k.url)).size;
    el.meta.textContent = [uzman ? v.model_adi : "", belgeSayisi ? `${belgeSayisi} belgeden derlendi` : "", sure].filter(Boolean).join(" · ");
    el.alt.hidden = false;
    bitir(); uzmanBolumu(v); duyur("Cevap hazır.");
  }

  /* ---------- Uzman (memur) modu ---------- */
  function uzmanBolumu(v) {
    if (!uzman || v.model === undefined) return;
    const parca = aktif.kaynaklar.length;
    const satirlar = [
      ["Model", v.model_adi && v.model ? `${v.model_adi} (${v.model})` : v.model || "—"], ["Süre", `${sayi(v.sure, 1)} sn`],
      ["Kuyrukta bekleme", typeof v.kuyruk_bekleme === "number" ? `${sayi(v.kuyruk_bekleme, 1)} sn` : "—"],
      ["İlk kelime", typeof v.ilk_metin === "number" ? `${sayi(v.ilk_metin, 1)} sn` : "—"], ["Parça", String(parca)],
      ["En iyi uygunluk", typeof v.en_iyi_rr === "number" ? `${sayi(v.en_iyi_uygunluk)} (ham ${isaretli(v.en_iyi_rr)} · eşik ${isaretli(v.esik)})` : "—"],
      ["Eşik reddi", v.kapsam_disi ? "evet" : "hayır"], ["Bitiş", v.kisaltildi ? `kısaltıldı (${v.en_fazla_token || 800} token)` : "tamam"],
    ];
    if (v.dusunme_token) satirlar.push(["Düşünme", `${v.dusunme_token} token`]);
    el.uzmanMeta.innerHTML = satirlar.map(([a, b]) => `<div><dt>${kacis(a)}</dt><dd>${kacis(b)}</dd></div>`).join("");
    el.uzmanMeta.hidden = false;
    aktif.kuyrukBekleme = v.kuyruk_bekleme;
    if (aktif.sahne) sahneCiz();
    if (aktif.kayitId) degPaneliHazirla();
  }

  function degPaneliHazirla() {
    el.degFormu.reset();
    el.kucukEksik.disabled = true;
    el.dogruParcaGrup.hidden = true; el.dogrusuIpucu.hidden = true;
    el.degKaydet.disabled = true; el.degKaydet.textContent = "Kaydet";
    el.degDurum.textContent = ""; el.degDurum.classList.remove("basarili");
    el.degSonraki.hidden = true; el.degAtla.hidden = !aktif.test;
    const k = aktif.kaynaklar;
    el.degKaynakGrup.hidden = k.length === 0;
    el.degKaynaklar.innerHTML = k.map((x) => `<div class="deg-kaynak"><span class="ad">${x.n} · ${kacis(kisaAd(x))}</span>
      <span class="segment" role="radiogroup" aria-label="Kaynak ${x.n} doğru mu">
        <label><input type="radio" name="kd_${x.n}" value="evet">Evet</label>
        <label><input type="radio" name="kd_${x.n}" value="hayir">Hayır</label>
        <label><input type="radio" name="kd_${x.n}" value="emin_degil">Emin değil</label></span></div>`).join("");
    el.degDogruParca.innerHTML = k.map((x) => `<label class="onay"><input type="radio" name="dogru_parca" value="${x.n}"> ${x.n} · ${kacis(kisaAd(x))}</label>`).join("");
    el.degAciklama.textContent = "Kaynağı açıp kontrol ettikten sonra işaretleyin.";
    el.degFormu.hidden = false;
    el.deg.scrollTop = 0;
  }

  el.degFormu.addEventListener("change", () => {
    const kod = (el.degFormu.querySelector('input[name="kod"]:checked') || {}).value;
    el.kucukEksik.disabled = kod !== "D";
    if (kod !== "D") el.kucukEksik.checked = false;
    el.dogruParcaGrup.hidden = !(kod && kod !== "D" && aktif && aktif.kaynaklar.length);
    el.dogrusuIpucu.hidden = !kod || kod === "D";
    el.degKaydet.disabled = !kod;
  });

  el.degFormu.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!aktif || !aktif.kayitId) return;
    const f = el.degFormu;
    const kod = (f.querySelector('input[name="kod"]:checked') || {}).value;
    if (!kod) return;
    const kaynakDogru = {};
    for (const x of aktif.kaynaklar) {
      const sec = f.querySelector(`input[name="kd_${x.n}"]:checked`);
      if (sec) kaynakDogru[x.n] = sec.value;
    }
    const dp = f.querySelector('input[name="dogru_parca"]:checked');
    el.degKaydet.disabled = true;
    try {
      const r = await fetch("/api/degerlendirme", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ soru_id: aktif.kayitId, kod, kucuk_eksik: el.kucukEksik.checked, kaynak_dogru: kaynakDogru,
          dogru_parca: el.dogruParcaGrup.hidden || !dp ? null : dp.value, dogrusu: el.dogrusu.value, notlar: el.degNot.value }) });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.hata || "Kaydedilemedi.");
      el.degDurum.textContent = `Kaydedildi. Bu kodla toplam ${d.degerlendirme} değerlendirme.`;
      el.degDurum.classList.add("basarili");
      el.degKaydet.textContent = "Güncelle";
      if (aktif.test) { el.degSonraki.hidden = false; el.degAtla.hidden = true; el.degSonraki.focus(); }
      ilerlemeYukle();
    } catch (err) {
      el.degDurum.textContent = err.message || "Kaydedilemedi; tekrar deneyin.";
      el.degDurum.classList.remove("basarili");
    }
    el.degKaydet.disabled = false;
  });

  async function ilerlemeYukle() {
    try {
      const r = await fetch("/api/ilerleme", { cache: "no-store" });
      if (!r.ok) return;
      const d = await r.json();
      el.testIlerleme.textContent = d.test_toplam
        ? `${d.test_toplam} sorudan ${d.test_yapilan} tanesini değerlendirdiniz.`
        : "Test soruları henüz yüklenmedi.";
    } catch { /* yok say */ }
  }

  async function testSiradaki() {
    let d;
    try {
      const r = await fetch("/api/test_sorusu?atla=" + encodeURIComponent(atlananTestler.join(",")), { cache: "no-store" });
      d = await r.json();
    } catch { d = { durum: "hata" }; }
    if (d.durum === "var") {
      sor(d.soru, { test: { id: d.test_id, sira: d.test_yapilan + 1, toplam: d.test_toplam, tur: d.tur } });
      return;
    }
    const mesaj = d.durum === "bitti" ? "Tüm test soruları değerlendirildi. Teşekkürler!"
      : d.durum === "liste_yok" ? "Test soruları henüz yüklenmedi." : "Test sorusu alınamadı; tekrar deneyin.";
    if (!el.cevap.hidden && !el.degFormu.hidden) { el.degDurum.textContent = mesaj; el.degSonraki.hidden = true; }
    else { el.testIlerleme.textContent = mesaj; }
  }
  el.testBasla.addEventListener("click", testSiradaki);
  el.degSonraki.addEventListener("click", testSiradaki);
  el.degAtla.addEventListener("click", () => { if (aktif && aktif.test) atlananTestler.push(aktif.test.id); testSiradaki(); });

  function olayIsle(tur, v) {
    if (tur === "sira") { siraGoster(v.onunde, v.tahmini_sn); return; }
    if (tur === "durum" && v && v.tekrar) {
      aktif.tekrar = true;
      ilerleme([["tamam", "Enstitü kaynaklarında arandı"],
        ["simdi", `${aktif.modelAd || "Model"}: Google’ın sunucusu yoğun, yeniden deneniyor (${v.tekrar}/${v.toplam})…`]]);
      return;
    }
    if (tur === "durum") { ilerleme([["simdi", "Enstitü kaynaklarında aranıyor…"]]); return; }
    if (tur === "kaynaklar") {
      aktif.kaynaklar = Array.isArray(v) ? v : [];
      aktif.nolar = new Set(aktif.kaynaklar.map((k) => k.n));
      const belge = new Set(aktif.kaynaklar.map((k) => k.doc_id || k.url)).size;
      ilerleme([["tamam", `Enstitü kaynaklarında arandı — ${belge} ilgili belge bulundu`], ["simdi", "Cevap yazılıyor…"]]);
      kaynaklariCiz();
      return;
    }
    if (tur === "metin") {
      if (aktif.tekrar) { aktif.tekrar = false; ilerleme([["tamam", "Enstitü kaynaklarında arandı"], ["simdi", "Cevap yazılıyor…"]]); }
      aktif.metin += v;
      const yeni = atiflariBul(aktif.metin);
      const degisti = [...yeni].some((n) => aktif.nolar.has(n) && !aktif.atiflar.has(n));
      if (degisti) { aktif.atiflar = new Set([...yeni].filter((n) => aktif.nolar.has(n))); kaynaklariCiz(); }
      metniCiz(true);
      return;
    }
    if (tur === "sahne") { if (uzman && v && !v.hata) { aktif.sahne = v; sahneCiz(); } return; }
    if (tur === "bitti") { bittiIsle(v); return; }
    if (tur === "hata") { hataGoster(v && v.tur, v && v.mesaj); return; }
    if (tur === "kayit") {                 // yalnızca uzman: veritabanına yazılamadıysa
      el.ek.insertAdjacentHTML("beforeend", `<div class="uyari-kutu hata">${IKON.uyari}<div><strong>Bu soru veritabanına yazılamadı</strong><span>${
        v && v.durum === "yedek" ? "Kaybolmadı, yedek dosyaya alındı." : "Kayıt alınamadı."} Lütfen proje ekibine haber verin.</span></div></div>`);
    }
  }

  async function sor(soruHam, secenek = {}) {
    const soru = soruHam.replace(/\s+/g, " ").trim();
    if (soru.length < 3) return false;
    sifirla(soru);
    aktif.test = secenek.test || null;
    const model = uzman ? seciliModel() : null;
    aktif.modelAd = model ? model.ad : null;
    el.soruEtiketi.hidden = !aktif.test;
    el.soruEtiketi.textContent = aktif.test
      ? `Test sorusu ${aktif.test.sira} / ${aktif.test.toplam} · ${aktif.test.id}${aktif.test.tur === "kapsam_disi" ? " · kapsam dışı" : ""}` : "";
    tanitimBitir(); ipucuSifirla();
    goster("cevap");
    ilerleme([["simdi", "Sorunuz gönderiliyor…"]]);
    const benim = aktif;
    let yanit;
    try {
      yanit = await fetch("/api/sor", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ soru, test_id: aktif.test ? aktif.test.id : undefined, model: model ? model.id : undefined }),
        signal: benim.ctrl.signal,
      });
    } catch (e) {
      if (benim === aktif && !benim.ctrl.signal.aborted) hataGoster("baglanti");
      return true;
    }
    if (yanit.status === 401) { window.location.replace("/giris"); return true; }
    if (!yanit.ok || !yanit.body) { if (benim === aktif) hataGoster("baglanti"); return true; }
    const okuyucu = yanit.body.getReader();
    const coz = new TextDecoder();
    let tampon = "";
    try {
      for (;;) {
        const { value, done } = await okuyucu.read();
        if (done) break;
        tampon += coz.decode(value, { stream: true });
        let i;
        while ((i = tampon.indexOf("\n\n")) >= 0) {
          const blok = tampon.slice(0, i); tampon = tampon.slice(i + 2);
          let tur = "message"; const veri = [];
          for (const satir of blok.split("\n")) {
            if (satir.startsWith("event:")) tur = satir.slice(6).trim();
            else if (satir.startsWith("data:")) veri.push(satir.slice(5).replace(/^ /, ""));
          }
          if (benim !== aktif) return true;           // bu arada yeni soru soruldu
          try { olayIsle(tur, JSON.parse(veri.join("\n"))); } catch { /* bozuk olay: atla */ }
        }
      }
    } catch (e) {
      if (benim !== aktif || benim.ctrl.signal.aborted) return true;
    }
    if (benim === aktif && !aktif.bitti) hataGoster("baglanti");
    return true;
  }

  /* Formlar ve düğmeler */
  el.soruFormu.addEventListener("submit", (e) => {
    e.preventDefault();
    const s = el.soru.value.trim();
    if (s.length < 3) { el.soruHata.textContent = "Lütfen sorunuzu yazın (en az 3 karakter)."; el.soruHata.hidden = false; el.soru.focus(); return; }
    el.soruHata.hidden = true;
    el.soru.value = ""; boyuAyarla(); notGuncelle();
    if (window.matchMedia("(pointer: coarse)").matches) el.soru.blur();       // telefonda klavye cevabı kapatmasın
    sor(s);
  });
  el.soru.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); el.soruFormu.requestSubmit(); }
  });
  function anaSayfa() {
    if (aktif && aktif.ctrl) aktif.ctrl.abort();
    kartKapat(false);
    aktif = null;
    goster("acilis");
    if (uzman) ilerlemeYukle();
    el.soru.focus({ preventScroll: true });
  }
  el.kopyala.addEventListener("click", async () => {
    if (!aktif) return;
    const kaynakSatirlari = aktif.kaynaklar.filter((k) => aktif.atiflar.has(k.n))
      .map((k) => `[${k.n}] ${k.baslik}${k.madde_no ? " — Madde " + k.madde_no : ""}${k.url ? " — " + k.url : ""}`);
    const metin = `${aktif.metin}\n\nKaynaklar:\n${kaynakSatirlari.join("\n")}\n\n(FBE Mevzuat Asistanı; resmî bilgi yerine geçmez.)`;
    try { await navigator.clipboard.writeText(metin); el.kopyala.textContent = "Kopyalandı"; }
    catch { el.kopyala.textContent = "Kopyalanamadı"; }
    setTimeout(() => { el.kopyala.textContent = "Cevabı kopyala"; }, 2000);
  });

  /* Geri bildirim (👍/👎); uzman ve yönetici kodlarında isteğe bağlı kısa not */
  async function geriBildirimGonder(puan, yorum) {
    if (!aktif || !aktif.kayitId) return false;
    try {
      const r = await fetch("/api/geri_bildirim", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ soru_id: aktif.kayitId, puan, yorum: yorum || undefined }) });
      return r.ok ? await r.json() : false;
    } catch { return false; }
  }
  el.gb.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-puan]");
    if (!b) return;
    const puan = Number(b.dataset.puan);
    for (const x of el.gb.querySelectorAll("[data-puan]")) x.setAttribute("aria-pressed", String(x === b));
    aktif.puan = puan;
    const d = await geriBildirimGonder(puan);
    el.gbDurum.textContent = d ? "Teşekkürler, kaydedildi." : "Gönderilemedi; tekrar deneyin.";
    el.gbFormu.hidden = !(d && d.yorum_kaydedilir);
    if (!el.gbFormu.hidden && puan === -1) el.gbYorum.focus();
  });
  el.gbFormu.addEventListener("submit", async (e) => {
    e.preventDefault();
    const yorum = el.gbYorum.value.trim();
    if (!yorum || !aktif || !aktif.puan) return;
    const d = await geriBildirimGonder(aktif.puan, yorum);
    el.gbDurum.textContent = d ? "Notunuz kaydedildi." : "Not gönderilemedi.";
    if (d) { el.gbFormu.hidden = true; }
  });

  /* Tıklamalar: örnek sorular, öneri çipleri, atıflar, yeniden dene */
  document.addEventListener("click", (e) => {
    const ana = e.target.closest('[data-eylem="ana-sayfa"]');
    if (ana) { e.preventDefault(); if (!el.bakimda.hidden) return; anaSayfa(); return; }
    const cip = e.target.closest("[data-soru]");
    if (cip) { e.preventDefault(); sor(cip.dataset.soru); return; }
    const tekrar = e.target.closest('[data-eylem="tekrar"]');
    if (tekrar && aktif) { sor(aktif.soru, { test: aktif.test }); return; }
    if (e.target.closest('[data-eylem="yerel"]') && aktif) { modelSec(0); sor(aktif.soru, { test: aktif.test }); return; }   // kullanıcı kendisi seçer
    const atif = e.target.closest("a.atif");
    if (atif) {
      e.preventDefault();
      if (aktif && aktif.bitti && aktif.vurgular && kartAc(atif)) return;   // cevap bitince: önizleme kartı
      listedeGoster(atif.dataset.n);                                          // akış sürerken: listeye git
      return;
    }
    if (!el.atifKart.hidden && !e.target.closest("#atif-kart")) kartKapat(false);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (!el.atifKart.hidden) kartKapat(true); else menuKapat(true);
  });
  window.addEventListener("resize", () => { if (!el.atifKart.hidden && kartAtif) konumla(kartAtif); });
  el.akKapat.addEventListener("click", () => kartKapat(true));
  el.akListede.addEventListener("click", () => { const n = el.atifKart.dataset.n; kartKapat(false); listedeGoster(n); });

  /* Değerlendirme paneli geniş ekranda sağda durur; dar ekranda cevabın altına taşınır */
  const dar = window.matchMedia("(max-width: 1080px)");
  const paneliYerlestir = () => { (dar.matches ? el.cevap : el.uygulama).append(el.deg); };
  dar.addEventListener("change", paneliYerlestir); paneliYerlestir();

  /* Açılış: tanıtım yazılır; sistem hazır mı? */
  tanitimYaz();
  boyuAyarla();
  saglikKontrol().then((hazir) => { if (!hazir) bakimaGec(); });
});

if (typeof module !== "undefined") module.exports = { kacis, atiflariBul, mdHtml, sonTamCumle, kaynakGruplari, satirEtiketi };
