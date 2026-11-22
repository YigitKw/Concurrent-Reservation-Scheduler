window.Tablo = (() => {
  let mevcutSatirlar = [];
  let mevcutOlaylar = [];
  let siralamaSutunu = "no";
  let siralamaArtan = true;

  const SUTUN_ETIKETLERI = {
    no: "No",
    kullanici: "Kullanıcı (Rol)",
    tur: "Tür",
    istek: "İstek (Kaynak / Slot)",
    varis_ms: "Varış (ms)",
    islem_ms: "İşlem (ms)",
    baslama_ms: "Başlama (ms)",
    bitis_ms: "Bitiş (ms)",
    bekleme_ms: "Bekleme (ms)",
    isci: "Son İşçi",
    durum: "Sonuç / Hata Kodu",
  };

  function degerAl(satir, sutun) {
    if (sutun === "durum") {
      return satir.durum === "TAMAM" ? "0_TAMAM" : `1_${satir.kod || "RED"}`;
    }
    return satir[sutun];
  }

  function siralamaIkonuHtml(artanMi) {
    const ok = artanMi
      ? '<line x1="7.5" y1="16.5" x2="7.5" y2="7.5"></line><polyline points="5 10 7.5 7.5 10 10"></polyline>'
      : '<line x1="7.5" y1="7.5" x2="7.5" y2="16.5"></line><polyline points="5 14 7.5 16.5 10 14"></polyline>';
    return `<svg class="siralama-ikon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"></circle>${ok}<line x1="12" y1="8.5" x2="15" y2="8.5"></line><line x1="12" y1="12" x2="17" y2="12"></line><line x1="12" y1="15.5" x2="19" y2="15.5"></line></svg>`;
  }

  function basliklariGuncelle() {
    document.querySelectorAll("#talep-tablosu thead th.siralanabilir").forEach((th) => {
      const sutun = th.dataset.sutun;
      const etiket = SUTUN_ETIKETLERI[sutun] || sutun;
      if (sutun === siralamaSutunu) {
        th.classList.add("aktif-sirala");
        th.innerHTML = `${Durum.htmlKacis(etiket)}${siralamaIkonuHtml(siralamaArtan)}`;
        th.title = siralamaArtan ? "Artan sıralı (azalan için tıklayın)" : "Azalan sıralı (artan için tıklayın)";
      } else {
        th.classList.remove("aktif-sirala");
        th.textContent = etiket;
        th.title = `${etiket} sütununa göre sırala`;
      }
    });
  }

  function tabloyuCiz(satirlar) {
    if (satirlar) {
      mevcutSatirlar = [...satirlar];
    }
    const sirali = [...mevcutSatirlar].sort((a, b) => {
      const va = degerAl(a, siralamaSutunu);
      const vb = degerAl(b, siralamaSutunu);
      let cmp = 0;
      if (typeof va === "number" && typeof vb === "number") {
        cmp = va - vb;
      } else {
        cmp = String(va ?? "").localeCompare(String(vb ?? ""), "tr", { numeric: true, sensitivity: "base" });
      }
      if (cmp === 0) cmp = a.no - b.no;
      return siralamaArtan ? cmp : -cmp;
    });

    basliklariGuncelle();
    const govde = document.getElementById("talep-tablosu-govde");
    govde.innerHTML = "";

    if (!sirali.length) {
      govde.innerHTML = `<tr><td colspan="11" class="bos-mesaj">Talep dosyasında hiç talep bulunmuyor (0 talep).</td></tr>`;
      return;
    }

    sirali.forEach((s) => {
      const tr = document.createElement("tr");
      tr.dataset.no = s.no;
      if (Durum.state.seciliTalepNo === s.no) {
        tr.classList.add("secili-satir");
      }
      const renk = Durum.kullaniciRengi(s.kullanici);
      const durumHtml =
        s.durum === "TAMAM"
          ? `<span class="durum-rozet tamam">✓</span>`
          : `<span class="durum-rozet red">✗ ${Durum.htmlKacis(s.kod || "")}</span>`;

      tr.innerHTML = `
        <td class="sayi"><strong>#${Durum.htmlKacis(s.no)}</strong></td>
        <td>
          <span class="kullanici-cip">
            <i class="kullanici-nokta" style="background:${Durum.htmlKacis(renk)}"></i>
            ${Durum.htmlKacis(s.kullanici)} <small style="color:var(--metin-soluk);font-weight:500">(${Durum.htmlKacis(s.rol || "Tanımsız")})</small>
          </span>
        </td>
        <td><span class="tur-rozet ${Durum.htmlKacis(s.tur)}">${Durum.htmlKacis(s.tur)}</span></td>
        <td style="font-family:var(--mono);font-weight:600">${Durum.htmlKacis(s.istek)}</td>
        <td class="sayi">${Durum.htmlKacis(s.varis_ms)}</td>
        <td class="sayi">${Durum.htmlKacis(s.islem_ms)}</td>
        <td class="sayi">${Durum.htmlKacis(s.baslama_ms)}</td>
        <td class="sayi">${Durum.htmlKacis(s.bitis_ms)}</td>
        <td class="sayi"><strong>${Durum.htmlKacis(s.bekleme_ms)}</strong></td>
        <td class="sayi">İşçi ${Durum.htmlKacis(s.isci)}</td>
        <td>${durumHtml}</td>
      `;

      tr.addEventListener("click", () => Durum.talepSec(s.no, true));
      tr.addEventListener("mouseenter", () => Durum.uzerindekiTalebiAyarla(s.no));
      tr.addEventListener("mouseleave", () => Durum.uzerindekiTalebiAyarla(null));
      govde.appendChild(tr);
    });
  }

  function secimiGuncelle(seciliNo) {
    document.querySelectorAll("#talep-tablosu-govde tr").forEach((tr) => {
      tr.classList.toggle("secili-satir", Number(tr.dataset.no) === seciliNo);
    });
  }

  function olayAdimlariMetin(o) {
    const sonuclananMetin = (o.sonuclanan || [])
      .map((s) =>
        s.durum === "TAMAM"
          ? `<span class="durum-rozet tamam">✓ #${Durum.htmlKacis(s.no)} (İ${Durum.htmlKacis(s.isci)})</span>`
          : `<span class="durum-rozet red">✗ #${Durum.htmlKacis(s.no)} (İ${Durum.htmlKacis(s.isci)}) ${Durum.htmlKacis(s.kod || "")}</span>`
      )
      .join(" ");
    const ayrilanMetin = (o.ayrilan || []).length
      ? `Ayrılan: ${o.ayrilan.map((n) => `#${Durum.htmlKacis(n)}`).join(", ")}`
      : "";
    const adim1 = [sonuclananMetin, ayrilanMetin].filter(Boolean).join(" / ") || "-";
    const adim2 = (o.gelen || []).length
      ? o.gelen.map((n) => `<strong>#${Durum.htmlKacis(n)}</strong>`).join(", ")
      : "-";
    const adim3 = (o.ayrilan || []).length
      ? o.ayrilan.map((n) => `<strong>#${Durum.htmlKacis(n)}</strong>`).join(", ")
      : "-";
    const adim4 = (o.atanan || []).length
      ? o.atanan
          .map((a) => {
            const bgl =
              a.bas > a.baglam_bas
                ? ` (bağlam ${Durum.htmlKacis(a.baglam_bas)}-${Durum.htmlKacis(a.bas)})`
                : "";
            return `İ${Durum.htmlKacis(a.isci)}: <strong>#${Durum.htmlKacis(a.no)}</strong> [${Durum.htmlKacis(a.bas)}-${Durum.htmlKacis(a.bit)} ms]${bgl}`;
          })
          .join("<br/>")
      : "-";
    return { adim1, adim2, adim3, adim4 };
  }

  function aktifOlayGuncelle(t) {
    const ozetKutu = document.getElementById("k2-secili-ozet");
    if (!ozetKutu) return;
    const gecerliOlaylar = mevcutOlaylar.filter((o) => o.t <= t);
    const aktif = gecerliOlaylar.length ? gecerliOlaylar[gecerliOlaylar.length - 1] : null;
    document.querySelectorAll("#olaylar-tablo-govde tr").forEach((tr) => {
      tr.classList.toggle("secili-satir", aktif != null && Number(tr.dataset.olayT) === aktif.t);
    });
    if (!aktif) {
      ozetKutu.innerHTML = `<div class="k2-ozet-baslik"><span>K2 Olay Akışı (t = ${Durum.htmlKacis(t)} ms)</span><small>Henüz olay gerçekleşmedi</small></div>`;
      return;
    }
    const adimlar = olayAdimlariMetin(aktif);
    const durumNotu =
      aktif.t === t
        ? `Olay anı: t = ${aktif.t} ms (kuyruk: ${aktif.kuyruk_boyu})`
        : `Son olay: t = ${aktif.t} ms (kuyruk: ${aktif.kuyruk_boyu})`;
    ozetKutu.innerHTML = `
      <div class="k2-ozet-baslik">
        <span>K2 Olay Akışı (Adım 1-4)</span>
        <small>${Durum.htmlKacis(durumNotu)}</small>
      </div>
      <div class="k2-adim-izgara">
        <div class="k2-adim-kart"><strong>1. Biten / Ayrılan</strong>${adimlar.adim1}</div>
        <div class="k2-adim-kart"><strong>2. Yeni Gelen</strong>${adimlar.adim2}</div>
        <div class="k2-adim-kart"><strong>3. Kuyruğa Dönen RR</strong>${adimlar.adim3}</div>
        <div class="k2-adim-kart"><strong>4. İşçilere Atanan</strong>${adimlar.adim4}</div>
      </div>
    `;
  }

  function olaylariCiz(olaylar) {
    mevcutOlaylar = [...(olaylar || [])];
    const rozet = document.getElementById("sekme-rozet-olay");
    if (rozet) rozet.textContent = mevcutOlaylar.length;
    const govde = document.getElementById("olaylar-tablo-govde");
    govde.innerHTML = "";

    if (!mevcutOlaylar.length) {
      govde.innerHTML = `<tr><td colspan="6" class="bos-mesaj">Olay kaydı bulunmuyor.</td></tr>`;
      aktifOlayGuncelle(Durum.state.seciliT);
      return;
    }

    mevcutOlaylar.forEach((o) => {
      const tr = document.createElement("tr");
      tr.dataset.olayT = o.t;
      const adimlar = olayAdimlariMetin(o);

      tr.innerHTML = `
        <td class="sayi"><strong>${Durum.htmlKacis(o.t)} ms</strong></td>
        <td>${adimlar.adim1}</td>
        <td>${adimlar.adim2}</td>
        <td>${adimlar.adim3}</td>
        <td>${adimlar.adim4}</td>
        <td class="sayi">${Durum.htmlKacis(o.kuyruk_boyu)}</td>
      `;
      tr.title = `t = ${o.t} ms anına gitmek için tıklayın`;
      tr.addEventListener("click", () => {
        if (window.Gezinme) window.Gezinme.anSec(o.t);
      });
      govde.appendChild(tr);
    });
    aktifOlayGuncelle(Durum.state.seciliT);
  }

  function baslat() {
    document.querySelectorAll("#talep-tablosu thead th.siralanabilir").forEach((th) => {
      th.addEventListener("click", () => {
        const sutun = th.dataset.sutun;
        if (siralamaSutunu === sutun) {
          siralamaArtan = !siralamaArtan;
        } else {
          siralamaSutunu = sutun;
          siralamaArtan = true;
        }
        tabloyuCiz();
      });
    });
  }

  document.addEventListener("DOMContentLoaded", baslat);

  return {
    tabloyuCiz,
    secimiGuncelle,
    olaylariCiz,
    aktifOlayGuncelle,
  };
})();
