/* FBE Mevzuat Asistanı — öğrenci arayüzü.
   Akış: POST /api/sor → SSE olayları (sira, durum, kaynaklar, metin, bitti, hata) → ekran.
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

function satirIci(kacisli, gecerliNolar) {
  let s = kacisli.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  s = s.replace(ATIF_RE, (_, grup) => grup.split(/\s*,\s*/).map((n) => (
    gecerliNolar.has(Number(n))
      ? `<a href="#k${n}" class="atif" data-n="${n}" aria-label="Kaynak ${n}">${n}</a>`
      : `<span class="atif">${n}</span>`)).join(""));
  return s;
}

/* Model çıktısını güvenli HTML'e çevirir. akarken=true ise kapanmamış ** geçici olarak gizlenir. */
function mdHtml(metin, gecerliNolar, akarken) {
  let m = String(metin).replace(/\r/g, "");
  if (akarken && (m.match(/\*\*/g) || []).length % 2 === 1) m = m.replace(/\*\*(?!.*\*\*)/s, "");
  let html = "", liste = null, paragraf = [];
  const paragrafBitir = () => {
    if (paragraf.length) { html += `<p>${satirIci(kacis(paragraf.join(" ")), gecerliNolar)}</p>`; paragraf = []; }
  };
  const listeBitir = () => { if (liste) { html += `</${liste}>`; liste = null; } };
  for (const ham of m.split("\n")) {
    const s = ham.trim();
    let x;
    if (!s) { paragrafBitir(); listeBitir(); continue; }
    if ((x = s.match(/^[*\-•]\s+(.*)$/))) {
      paragrafBitir();
      if (liste !== "ul") { listeBitir(); html += "<ul>"; liste = "ul"; }
      html += `<li>${satirIci(kacis(x[1]), gecerliNolar)}</li>`;
      continue;
    }
    if ((x = s.match(/^(\d{1,2})[.)]\s+(.*)$/))) {
      paragrafBitir();
      if (liste !== "ol") { listeBitir(); html += x[1] === "1" ? "<ol>" : `<ol start="${Number(x[1])}">`; liste = "ol"; }
      html += `<li>${satirIci(kacis(x[2]), gecerliNolar)}</li>`;
      continue;
    }
    if ((x = s.match(/^#{1,6}\s+(.*)$/))) {
      paragrafBitir(); listeBitir();
      html += `<p><strong>${satirIci(kacis(x[1]), gecerliNolar)}</strong></p>`;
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
    soruFormu: $("#soru-formu"), soru: $("#soru"), soruHata: $("#soru-hata"),
    yeniFormu: $("#yeni-soru-formu"), yeni: $("#yeni-soru"),
    soruMetni: $("#soru-metni"), meta: $("#cevap-meta"), durumAlani: $("#durum-alani"),
    metin: $("#cevap-metni"), ek: $("#cevap-ek"), alt: $("#cevap-alt"), kopyala: $("#kopyala"),
    kaynaklar: $("#kaynaklar"), kaynakListesi: $("#kaynak-listesi"), kaynakAlt: $("#kaynak-alt"),
    diger: $("#diger-kaynaklar"), digerListesi: $("#diger-listesi"), digerBaslik: $("#diger-baslik"), digerEk: $("#diger-ek"),
    duyuru: $("#duyuru"), tema: $("#tema"), yaziBoyutu: $("#yazi-boyutu"),
    yenidenDene: $("#yeniden-dene"), bakimZaman: $("#bakim-zaman"), marka: $("#marka"),
  };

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
      const acYazi = b.tur === "Duyuru" ? "Duyuruyu aç" : b.tur === "Bilgi sayfası" ? "Sayfayı aç" : "Belgeyi aç";
      const ac = b.url ? `<a class="kaynak-ac" href="${kacis(b.url)}" target="_blank" rel="noopener noreferrer">${acYazi}${IKON.ac}<span class="gorunmez"> (yeni sekmede açılır)</span></a>` : "";
      const satirlar = g.satirlar.map((s) =>
        `<li id="k${s.n}"><span class="no">${s.n}</span><span>${kacis(satirEtiketi(s))}</span></li>`).join("");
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

  function sifirla(soru) {
    if (aktif && aktif.ctrl) aktif.ctrl.abort();
    aktif = { ctrl: new AbortController(), soru, metin: "", kaynaklar: [], nolar: new Set(), atiflar: new Set(), bitti: false };
    el.soruMetni.textContent = soru;
    el.meta.textContent = "";
    el.metin.innerHTML = ""; el.metin.className = "cevap-metni";
    el.ek.innerHTML = ""; el.alt.hidden = true;
    el.kaynaklar.hidden = true; el.diger.open = false;
    el.cevap.setAttribute("aria-busy", "true");
  }

  function bitir() {
    aktif.bitti = true;
    el.cevap.removeAttribute("aria-busy");
  }

  function hataGoster(tur) {
    const yarim = aktif.metin.trim().length > 0;
    if (yarim) { metniCiz(false); el.metin.classList.add("yarim"); }
    const metinler = {
      baglanti: ["Cevap tamamlanamadı", yarim ? "Sunucuyla bağlantı kesildi. Yarım cevaba dayanarak işlem yapmayın." : "Sunucuyla bağlantı kurulamadı."],
      zaman_asimi: ["Cevap zamanında gelmedi", "Sunucu şu an yavaş yanıt veriyor."],
      yogun: ["Şu an çok yoğun", "Çok sayıda soru bekliyor. Birkaç dakika sonra tekrar deneyin."],
      bakimda: ["Sistem şu an bakımda", "Soru-cevap sunucusuna ulaşılamıyor."],
      gecersiz_soru: ["Soru geçersiz", "Soru 3 ile 500 karakter arasında olmalı."],
      ic_hata: ["Beklenmeyen bir hata oluştu", "Sorunuz işlenirken bir hata oluştu."],
    };
    const [baslik, aciklama] = metinler[tur] || metinler.ic_hata;
    const kutu = `<div class="uyari-kutu hata">${IKON.uyari}<div><strong>${kacis(baslik)}</strong><span>${kacis(aciklama)}</span></div></div>
      <div class="durum-dugmeler"><button type="button" class="dugme-ana" data-eylem="tekrar">Yeniden dene</button></div>`;
    if (yarim) { el.durumAlani.innerHTML = ""; el.ek.innerHTML = kutu; } else { durumKarti(kutu); }
    bitir();
    duyur(baslik);
    if (tur === "bakimda") saglikKontrol().then((hazir) => { if (!hazir) bakimaGec(); });
  }

  function bittiIsle(v) {
    aktif.bitti = true;
    const sure = typeof v.sure === "number" ? `${Math.round(v.sure)} sn` : "";
    if (v.kapsam_disi) {
      el.kaynaklar.hidden = true;
      durumKarti(`<h3 class="durum-baslik">Bu soru sistemin kapsamı dışında</h3>
        <p class="sabit-metin">${kacis(v.cevap)}</p>
        <p class="durum-metin ust-bosluk">Bunun yerine şunları sorabilirsiniz:</p>
        <div class="durum-dugmeler">
          <button type="button" class="cip" data-soru="Tez savunma jürisi kaç kişiden oluşur?">Tez savunma jürisi</button>
          <button type="button" class="cip" data-soru="Tezli yüksek lisans programının azami süresi nedir?">Öğrenim süreleri</button>
        </div>`);
      bitir(); duyur("Bu soru sistemin kapsamı dışında."); return;
    }
    if (v.bilgi_yok) {
      el.metin.innerHTML = "";
      aktif.atiflar = new Set();
      kaynaklariCiz();
      durumKarti(`<h3 class="durum-baslik">${IKON.ara}Kaynaklarda bilgi bulunamadı</h3>
        <p class="sabit-metin">${kacis(v.cevap)}</p>
        <p class="durum-metin ust-bosluk">Soruyu farklı sözcüklerle yeniden sormayı deneyebilirsiniz.</p>`);
      el.meta.textContent = sure;
      bitir(); duyur("Kaynaklarda bilgi bulunamadı."); return;
    }
    let metin = String(v.cevap || "");
    if (v.kisaltildi) metin = sonTamCumle(metin);
    aktif.metin = metin;
    aktif.atiflar = new Set((v.atiflar || []).filter((n) => aktif.nolar.has(n)));
    el.durumAlani.innerHTML = "";
    metniCiz(false);
    kaynaklariCiz();
    if (v.kisaltildi) {
      el.ek.innerHTML = `<div class="uyari-kutu notr">${IKON.kisa}<div><strong>Cevap uzun olduğu için kısaltıldı</strong><span>Ayrıntı için aşağıdaki kaynaklara bakın.</span></div></div>`;
    }
    const belgeSayisi = new Set(aktif.kaynaklar.filter((k) => aktif.atiflar.has(k.n)).map((k) => k.doc_id || k.url)).size;
    el.meta.textContent = [belgeSayisi ? `${belgeSayisi} belgeden derlendi` : "", sure].filter(Boolean).join(" · ");
    el.alt.hidden = false;
    bitir(); duyur("Cevap hazır.");
  }

  function olayIsle(tur, v) {
    if (tur === "sira") { siraGoster(v.onunde, v.tahmini_sn); return; }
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
      aktif.metin += v;
      const yeni = atiflariBul(aktif.metin);
      const degisti = [...yeni].some((n) => aktif.nolar.has(n) && !aktif.atiflar.has(n));
      if (degisti) { aktif.atiflar = new Set([...yeni].filter((n) => aktif.nolar.has(n))); kaynaklariCiz(); }
      metniCiz(true);
      return;
    }
    if (tur === "bitti") { bittiIsle(v); return; }
    if (tur === "hata") { hataGoster(v && v.tur); }
  }

  async function sor(soruHam) {
    const soru = soruHam.replace(/\s+/g, " ").trim();
    if (soru.length < 3) return false;
    sifirla(soru);
    goster("cevap");
    window.scrollTo({ top: 0 });
    ilerleme([["simdi", "Sorunuz gönderiliyor…"]]);
    const benim = aktif;
    let yanit;
    try {
      yanit = await fetch("/api/sor", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ soru }), signal: benim.ctrl.signal,
      });
    } catch (e) {
      if (benim === aktif && !benim.ctrl.signal.aborted) hataGoster("baglanti");
      return true;
    }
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
    sor(s);
  });
  el.soru.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); el.soruFormu.requestSubmit(); }
  });
  el.yeniFormu.addEventListener("submit", (e) => {
    e.preventDefault();
    const s = el.yeni.value.trim();
    if (s.length < 3) { el.yeni.focus(); return; }
    el.yeni.value = "";
    sor(s);
  });
  el.marka.addEventListener("click", (e) => {
    e.preventDefault();
    if (aktif && aktif.ctrl) aktif.ctrl.abort();
    aktif = null;
    goster("acilis");
    el.soru.focus();
  });
  el.kopyala.addEventListener("click", async () => {
    if (!aktif) return;
    const kaynakSatirlari = aktif.kaynaklar.filter((k) => aktif.atiflar.has(k.n))
      .map((k) => `[${k.n}] ${k.baslik}${k.madde_no ? " — Madde " + k.madde_no : ""}${k.url ? " — " + k.url : ""}`);
    const metin = `${aktif.metin}\n\nKaynaklar:\n${kaynakSatirlari.join("\n")}\n\n(FBE Mevzuat Asistanı — deneme sürümü; resmi bilgi yerine geçmez.)`;
    try { await navigator.clipboard.writeText(metin); el.kopyala.textContent = "Kopyalandı"; }
    catch { el.kopyala.textContent = "Kopyalanamadı"; }
    setTimeout(() => { el.kopyala.textContent = "Cevabı kopyala"; }, 2000);
  });

  /* Tıklamalar: örnek sorular, öneri çipleri, atıflar, yeniden dene */
  document.addEventListener("click", (e) => {
    const cip = e.target.closest("[data-soru]");
    if (cip) { e.preventDefault(); sor(cip.dataset.soru); return; }
    const tekrar = e.target.closest('[data-eylem="tekrar"]');
    if (tekrar && aktif) { sor(aktif.soru); return; }
    const atif = e.target.closest("a.atif");
    if (atif) {
      e.preventDefault();
      const hedef = document.getElementById("k" + atif.dataset.n);
      if (!hedef) return;
      const kapali = hedef.closest("details");
      if (kapali) kapali.open = true;
      hedef.scrollIntoView({ behavior: "smooth", block: "center" });
      hedef.classList.add("vurgu");
      setTimeout(() => hedef.classList.remove("vurgu"), 1800);
    }
  });

  /* Açılış: sistem hazır mı? */
  saglikKontrol().then((hazir) => { if (!hazir) bakimaGec(); });
});

if (typeof module !== "undefined") module.exports = { kacis, atiflariBul, mdHtml, sonTamCumle, kaynakGruplari, satirEtiketi };
