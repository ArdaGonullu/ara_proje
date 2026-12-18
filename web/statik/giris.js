/* Giriş sayfası: erişim kodunu /api/giris'e gönderir; başarılıysa ana sayfaya geçer. */
"use strict";
document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("giris-formu");
  const kod = document.getElementById("kod");
  const hata = document.getElementById("giris-hata");
  const dugme = document.getElementById("giris-dugme");
  try { if (localStorage.getItem("tema") === "koyu") document.documentElement.dataset.tema = "koyu"; } catch { /* yok say */ }
  kod.focus();
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    hata.hidden = true;
    const deger = kod.value.trim();
    if (deger.replace(/[^0-9a-z]/gi, "").length < 6) { hata.textContent = "Lütfen erişim kodunu girin."; hata.hidden = false; kod.focus(); return; }
    dugme.disabled = true;
    try {
      const r = await fetch("/api/giris", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ kod: deger }) });
      if (r.ok) { window.location.replace("/"); return; }
      const d = await r.json().catch(() => ({}));
      hata.textContent = d.hata || "Giriş yapılamadı.";
    } catch {
      hata.textContent = "Sunucuya ulaşılamadı. Biraz sonra tekrar deneyin.";
    }
    hata.hidden = false;
    dugme.disabled = false;
    kod.select();
  });
});
