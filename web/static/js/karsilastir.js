window.Karsilastir = (() => {
  const POLITIKALAR = ["FCFS", "SJF", "ONCELIK", "RR"];
  let sonVeri = null;

  function degisenRozetiniAyarla(degisenSayisi) {
    const rozet = document.getElementById("sekme-rozet-degisen");
    if (!rozet) return;
    rozet.textContent = String(degisenSayisi);
    rozet.title = `${degisenSayisi} talebin sonucu politikaya göre değişiyor`;
  }

  async function rozetGuncelle() {
    try {
      const veri = await API.karsilastir(
        Durum.state.baslangicMetni,
        Durum.state.taleplerMetni,
        Durum.ustCubuktanParametreleriOku()
      );
      sonVeri = veri;
      degisenRozetiniAyarla(veri.degisen_sayisi);
      ciz();
    } catch (_) {
    }
  }

  async function calistir() {
    try {
      const veri = await API.karsilastir(
        Durum.state.baslangicMetni,
        Durum.state.taleplerMetni,
        Durum.ustCubuktanParametreleriOku()
      );
      sonVeri = veri;
      degisenRozetiniAyarla(veri.degisen_sayisi);
      ciz();
    } catch (err) {
      Durum.bildirimGoster(`HATA: Politika karşılaştırması başarısız: ${err.message}`, "hata");
    }
  }

  function ciz() {
    if (!sonVeri) return;
    const izgara = document.getElementById("karsilastir-ozet-izgara");
    izgara.innerHTML = "";

    const beklemeler = POLITIKALAR.map((p) => sonVeri.politikalar[p].ozet.toplam_bekleme_ms);
    const enDusukBekleme = Math.min(...beklemeler);

    POLITIKALAR.forEach((pol) => {
      const oz = sonVeri.politikalar[pol].ozet;
      const enIyi = oz.toplam_bekleme_ms === enDusukBekleme;
      const kart = document.createElement("div");
      kart.className = "pol-ozet-kart" + (enIyi ? " en-iyi" : "");
      kart.innerHTML = `
        <div class="pol-ozet-ust">
          <span>${Durum.htmlKacis(pol)} ${enIyi ? "(En Düşük Bekleme)" : ""}</span>
          <span>
            <span class="durum-rozet tamam">✓ ${Durum.htmlKacis(oz.tamam)}</span>
            <span class="durum-rozet red">✗ ${Durum.htmlKacis(oz.red)}</span>
          </span>
        </div>
        <div class="pol-metrikler">
          <div>Süre: <strong>${Durum.htmlKacis(oz.toplam_sure_ms)} ms</strong></div>
          <div>Top. Bekleme: <strong>${Durum.htmlKacis(oz.toplam_bekleme_ms)} ms</strong></div>
          <div>Maks. Bekleme: <strong>${Durum.htmlKacis(oz.en_uzun_bekleme_ms)} ms</strong></div>
          <div>Bağlam: <strong>${Durum.htmlKacis(oz.baglam_degisimi)}</strong></div>
          <div>Kabul: <strong>${Durum.htmlKacis(oz.tamam)}</strong></div>
          <div>Red: <strong>${Durum.htmlKacis(oz.red)}</strong></div>
        </div>
      `;
      kart.style.cursor = "pointer";
      kart.title = `${pol} politikasına geçmek için tıklayın`;
      kart.addEventListener("click", () => {
        const seg = document.querySelector(`#politika-grup .segment[data-politika="${pol}"]`);
        if (seg) seg.click();
        Durum.sekmeAc("gorunum-simulasyon");
      });
      izgara.appendChild(kart);
    });

    const yalnizDegisen = document.getElementById("chk-yalniz-degisen").checked;
    const govde = document.getElementById("karsilastir-tablosu-govde");
    govde.innerHTML = "";

    const satirlar = (sonVeri.talepler || []).filter((t) => !yalnizDegisen || t.degisti);
    if (!satirlar.length) {
      govde.innerHTML = `<tr><td colspan="9" class="bos-mesaj">Gösterilecek talep bulunamadı.</td></tr>`;
      return;
    }

    satirlar.forEach((t) => {
      const tr = document.createElement("tr");
      if (t.degisti) tr.classList.add("degisen-satir");
      const renk = Durum.kullaniciRengi(t.kullanici);

      const hucreHtml = (pol) => {
        const d = t.politikalar[pol];
        const rozet =
          d.durum === "TAMAM"
            ? `<span class="durum-rozet tamam">✓</span>`
            : `<span class="durum-rozet red">✗ ${Durum.htmlKacis(d.kod || "")}</span>`;
        return `${rozet} <small style="color:var(--metin-soluk);font-family:var(--mono)">(${Durum.htmlKacis(d.bekleme_ms)}ms, ${Durum.htmlKacis(d.bitis_ms)}ms)</small>`;
      };

      tr.innerHTML = `
        <td class="sayi"><strong>#${Durum.htmlKacis(t.no)}</strong></td>
        <td>
          <span class="kullanici-cip">
            <i class="kullanici-nokta" style="background:${Durum.htmlKacis(renk)}"></i>
            ${Durum.htmlKacis(t.kullanici)} <small style="color:var(--metin-soluk)">(${Durum.htmlKacis(t.rol || "Tanımsız")})</small>
          </span>
        </td>
        <td><span class="tur-rozet ${Durum.htmlKacis(t.tur)}">${Durum.htmlKacis(t.tur)}</span> <strong style="font-family:var(--mono)">${Durum.htmlKacis(t.istek)}</strong></td>
        <td class="sayi">${Durum.htmlKacis(t.varis_ms)} ms / ${Durum.htmlKacis(t.islem_ms)} ms</td>
        <td>${hucreHtml("FCFS")}</td>
        <td>${hucreHtml("SJF")}</td>
        <td>${hucreHtml("ONCELIK")}</td>
        <td>${hucreHtml("RR")}</td>
        <td>${
          t.degisti
            ? `<span class="rozet-mini vurgu">Politikaya Göre Değişiyor</span>`
            : `<span class="rozet-mini">4 Politikada Aynı</span>`
        }</td>
      `;
      tr.addEventListener("click", () => {
        Durum.sekmeAc("gorunum-simulasyon");
        Durum.talepSec(t.no, true);
      });
      govde.appendChild(tr);
    });
  }

  function baslat() {
    document.getElementById("chk-yalniz-degisen").addEventListener("change", () => ciz());
    document.getElementById("btn-karsilastir-yenile").addEventListener("click", () => calistir());
  }

  document.addEventListener("DOMContentLoaded", baslat);

  return {
    calistir,
    rozetGuncelle,
  };
})();
