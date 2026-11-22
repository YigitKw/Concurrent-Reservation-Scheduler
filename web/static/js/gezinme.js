window.Gezinme = (() => {
  let olayAnlari = [];
  let toplamSure = 0;
  let istekSayaci = 0;

  function hazirla(simSonuc) {
    olayAnlari = simSonuc.olay_anlari || [];
    toplamSure = simSonuc.ozet.toplam_sure_ms || 0;

    const slider = document.getElementById("zaman-slider");
    slider.min = 0;
    slider.max = Math.max(0, toplamSure);
    slider.value = toplamSure;

    const toplamEl = document.getElementById("etiket-toplam-t");
    if (toplamEl) toplamEl.textContent = toplamSure;

    olayIsaretleriniCiz();
    Durum.state.seciliT = toplamSure;
    goruntuyuCiz(simSonuc.ilk_goruntu);
    if (window.Tablo && typeof window.Tablo.aktifOlayGuncelle === "function") {
      window.Tablo.aktifOlayGuncelle(toplamSure);
    }
  }

  function olayIsaretleriniCiz() {
    const kutu = document.getElementById("olay-isaretleri");
    kutu.innerHTML = "";
    if (!toplamSure || !olayAnlari.length) return;
    olayAnlari.forEach((t) => {
      const nokta = document.createElement("span");
      nokta.className = "olay-nokta";
      nokta.style.left = `${(t / toplamSure) * 100}%`;
      nokta.title = `Olay anı: ${t} ms`;
      kutu.appendChild(nokta);
    });
  }

  async function anSec(yeniT) {
    const t = Math.max(0, Math.min(toplamSure, Math.round(Number(yeniT) || 0)));
    Durum.state.seciliT = t;
    document.getElementById("zaman-slider").value = t;
    document.getElementById("etiket-secili-t").textContent = t;
    document.getElementById("an-baslik-t").textContent = t;
    if (window.Tablo && typeof window.Tablo.aktifOlayGuncelle === "function") {
      window.Tablo.aktifOlayGuncelle(t);
    }
    if (window.Cizelge) window.Cizelge.ciz();

    const siraNo = ++istekSayaci;
    try {
      const goruntu = await API.anGoruntusuGetir(
        Durum.state.baslangicMetni,
        Durum.state.taleplerMetni,
        Durum.ustCubuktanParametreleriOku(),
        t
      );
      if (siraNo !== istekSayaci) return;
      goruntuyuCiz(goruntu);
      if (window.Cizelge) window.Cizelge.ciz();
    } catch (err) {
      Durum.bildirimGoster(`HATA: An görüntüsü alınamadı: ${err.message}`, "hata");
    }
  }

  function oncekiOlayaGit() {
    const mevcut = Durum.state.seciliT;
    const oncekiler = olayAnlari.filter((t) => t < mevcut);
    const hedef = oncekiler.length ? oncekiler[oncekiler.length - 1] : 0;
    anSec(hedef);
  }

  function sonrakiOlayaGit() {
    const mevcut = Durum.state.seciliT;
    const sonrakiler = olayAnlari.filter((t) => t > mevcut);
    const hedef = sonrakiler.length ? sonrakiler[0] : toplamSure;
    anSec(hedef);
  }

  function goruntuyuCiz(g) {
    if (!g) return;
    document.getElementById("etiket-secili-t").textContent = g.t;
    document.getElementById("an-baslik-t").textContent = g.t;
    document.getElementById("etiket-olay-t").textContent =
      g.olay_t != null ? `(Olay: ${g.olay_t}ms)` : `(Başlangıç)`;
    document.getElementById("an-ozet-rozet").textContent =
      `Biten: ${g.sonuclanan} / Bekleyen: ${g.gelmemis}`;

    const isciKutu = document.getElementById("an-isciler");
    isciKutu.innerHTML = "";
    (g.isciler || []).forEach((isci) => {
      const kart = document.createElement("div");
      kart.className = `isci-kart ${isci.asama}`;
      if (isci.asama === "bos") {
        const sonBilgi =
          isci.son_talep != null
            ? `Son çalıştırdığı: #${Durum.htmlKacis(isci.son_talep)}`
            : "Henüz talep çalıştırmadı";
        kart.innerHTML = `
          <div class="isci-kart-ust">
            <span>İşçi ${Durum.htmlKacis(isci.isci)}</span>
            <span class="isci-asama-rozet">Boşta</span>
          </div>
          <div class="isci-kart-alt">${sonBilgi}</div>
        `;
      } else if (isci.asama === "baglam") {
        kart.innerHTML = `
          <div class="isci-kart-ust">
            <span>İşçi ${Durum.htmlKacis(isci.isci)}: Talep #${Durum.htmlKacis(isci.no)}</span>
            <span class="isci-asama-rozet">Bağlam değişimi</span>
          </div>
          <div class="isci-kart-alt">
            <strong>${Durum.htmlKacis(isci.baglam_bas)}-${Durum.htmlKacis(isci.bas)} ms</strong> arası bağlam değişimi (${Durum.htmlKacis(isci.kullanici)} - ${Durum.htmlKacis(isci.istek)})
          </div>
        `;
      } else {
        kart.innerHTML = `
          <div class="isci-kart-ust">
            <span>İşçi ${Durum.htmlKacis(isci.isci)} - Talep #${Durum.htmlKacis(isci.no)}</span>
            <span class="isci-asama-rozet">Çalışıyor</span>
          </div>
          <div class="isci-kart-alt">
            <strong>${Durum.htmlKacis(isci.kullanici)}</strong> (${Durum.htmlKacis(isci.istek)}) - parça ${Durum.htmlKacis(isci.bas)}-${Durum.htmlKacis(isci.bit)} ms - kalan iş: <strong>${Durum.htmlKacis(isci.kalan_ms)} ms</strong>
          </div>
        `;
      }
      if (isci.no != null) {
        kart.style.cursor = "pointer";
        kart.addEventListener("click", () => Durum.talepSec(isci.no, true));
      }
      isciKutu.appendChild(kart);
    });

    const kuyrukSayi = document.getElementById("an-kuyruk-sayi");
    const kuyrukListe = document.getElementById("an-kuyruk");
    const kuyrukAciklama = document.getElementById("an-kuyruk-aciklama");
    const pol = Durum.state.parametreler.politika;
    kuyrukSayi.textContent = (g.kuyruk || []).length;
    kuyrukAciklama.textContent =
      pol === "ONCELIK"
        ? "Seçim sırası (rol + yaşlanma = etkin öncelik)"
        : `${pol} politikası seçim sırasıyla`;

    kuyrukListe.innerHTML = "";
    if (!g.kuyruk || g.kuyruk.length === 0) {
      kuyrukListe.innerHTML = `<span class="ipucu-metin">Bu anda hazır kuyrukta bekleyen talep yok.</span>`;
    } else {
      g.kuyruk.forEach((k, idx) => {
        const el = document.createElement("div");
        el.className = "kuyruk-kart";
        const renk = Durum.kullaniciRengi(k.kullanici);
        const oncelikRozet =
          pol === "ONCELIK"
            ? `<span class="oncelik-formul" title="rol önceliği (${Durum.htmlKacis(k.rol_onceligi)}) + yaşlanma payı (${Durum.htmlKacis(k.yas_payi)}) = etkin öncelik (${Durum.htmlKacis(k.etkin_oncelik)})">Öncelik: ${Durum.htmlKacis(k.rol_onceligi)}+${Durum.htmlKacis(k.yas_payi)}=${Durum.htmlKacis(k.etkin_oncelik)}</span>`
            : "";
        el.innerHTML = `
          <span class="kuyruk-sira">${idx + 1}.</span>
          <span class="kullanici-nokta" style="background:${Durum.htmlKacis(renk)}"></span>
          <strong>#${Durum.htmlKacis(k.no)}</strong>
          <span>${Durum.htmlKacis(k.kullanici)} - kalan ${Durum.htmlKacis(k.kalan_ms)} ms</span>
          ${oncelikRozet}
        `;
        el.addEventListener("click", () => Durum.talepSec(k.no, true));
        kuyrukListe.appendChild(el);
      });
    }

    const matris = document.getElementById("an-sahiplik");
    matris.innerHTML = "";
    Object.entries(g.sahiplik || {}).forEach(([kaynak, slotlar]) => {
      const satir = document.createElement("div");
      satir.className = "kaynak-satir";
      const adEl = document.createElement("span");
      adEl.className = "kaynak-ad";
      adEl.textContent = kaynak;
      satir.appendChild(adEl);

      const grup = document.createElement("div");
      grup.className = "slot-grup";
      slotlar.forEach((sahip, idx) => {
        const hucre = document.createElement("div");
        hucre.className = "slot-hucre" + (sahip ? " dolu" : "");
        if (sahip) {
          hucre.style.background = Durum.kullaniciRengi(sahip);
        }
        hucre.innerHTML = `<span>#${idx + 1}</span><strong>${Durum.htmlKacis(sahip || "Boş")}</strong>`;
        grup.appendChild(hucre);
      });
      satir.appendChild(grup);
      matris.appendChild(satir);
    });

    const kotaKutu = document.getElementById("an-kotalar");
    kotaKutu.innerHTML = "";
    Object.entries(g.kullanici_slot || {}).forEach(([u, bilgi]) => {
      const doluMu = bilgi.adet >= bilgi.kota && bilgi.kota > 0;
      const rozet = document.createElement("span");
      rozet.className = "kota-rozet" + (doluMu ? " kota-dolu" : "");
      const renk = Durum.kullaniciRengi(u);
      rozet.innerHTML = `<i class="kullanici-nokta" style="background:${Durum.htmlKacis(renk)}"></i> <strong>${Durum.htmlKacis(u)}</strong> (${Durum.htmlKacis(bilgi.rol || "?")}): ${Durum.htmlKacis(bilgi.adet)}/${Durum.htmlKacis(bilgi.kota)}`;
      kotaKutu.appendChild(rozet);
    });
  }

  function baslat() {
    const slider = document.getElementById("zaman-slider");
    slider.addEventListener("input", () => anSec(slider.value));
    document.getElementById("btn-ilk-an").addEventListener("click", () => anSec(0));
    document.getElementById("btn-son-an").addEventListener("click", () => anSec(toplamSure));
    document.getElementById("btn-onceki-olay").addEventListener("click", oncekiOlayaGit);
    document.getElementById("btn-sonraki-olay").addEventListener("click", sonrakiOlayaGit);
    document.getElementById("btn-adim-geri").addEventListener("click", () => anSec(Durum.state.seciliT - 1));
    document.getElementById("btn-adim-ileri").addEventListener("click", () => anSec(Durum.state.seciliT + 1));

    document.querySelectorAll("#sag-panel-mod .segment-kucuk").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mod = btn.dataset.sagMod;
        document.querySelectorAll("#sag-panel-mod .segment-kucuk").forEach((b) => {
          b.classList.toggle("aktif", b === btn);
        });
        document.getElementById("sag-icerik-anlik").classList.toggle("gizli", mod !== "anlik");
        document.getElementById("sag-icerik-k2").classList.toggle("gizli", mod !== "k2");
        if (window.Cizelge) window.Cizelge.ciz();
      });
    });
  }

  document.addEventListener("DOMContentLoaded", baslat);

  return {
    hazirla,
    anSec,
  };
})();
