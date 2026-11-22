window.Canli = (() => {
  let calisiyor = false;
  let sonGunlukMetni = "";
  let gecmisSayaci = 0;

  function dugmeleriAyarla(aktifMi) {
    document.getElementById("btn-canli-baslat").disabled = !aktifMi;
    document.getElementById("btn-canli-coklu").disabled = !aktifMi;
  }

  function ilerlemeGuncelle(durum) {
    const toplam = durum.toplam || 0;
    const islenen = durum.islenen || 0;
    const oran = toplam > 0 ? Math.min(100, Math.round((islenen / toplam) * 100)) : 100;

    document.getElementById("canli-islenen").textContent = islenen;
    document.getElementById("canli-toplam").textContent = toplam;
    document.getElementById("canli-gecen-sure").textContent = Number(durum.gecen_ms || 0).toFixed(1);
    document.getElementById("canli-ilerleme-ic").style.width = `${oran}%`;
  }

  function gunlukTablosunuCiz(gunluk) {
    const govde = document.getElementById("canli-gunluk-govde");
    govde.innerHTML = "";
    if (!gunluk || !gunluk.length) {
      govde.innerHTML = `<tr><td colspan="7" class="bos-mesaj">Günlükte satır bulunmuyor (0 talep).</td></tr>`;
      return;
    }

    gunluk.forEach((s) => {
      const tr = document.createElement("tr");
      const renk = Durum.kullaniciRengi(s.kullanici);
      const durumHtml =
        s.durum === "TAMAM"
          ? `<span class="durum-rozet tamam">✓</span>`
          : `<span class="durum-rozet red">✗ ${Durum.htmlKacis(s.kod || "")}</span>`;

      tr.innerHTML = `
        <td class="sayi"><strong>${Durum.htmlKacis(s.sira)}</strong></td>
        <td class="sayi">#${Durum.htmlKacis(s.no)}</td>
        <td class="sayi">İşçi ${Durum.htmlKacis(s.isci)}</td>
        <td>
          <span class="kullanici-cip">
            <i class="kullanici-nokta" style="background:${Durum.htmlKacis(renk)}"></i>
            ${Durum.htmlKacis(s.kullanici || "?")}
          </span>
        </td>
        <td><span class="tur-rozet ${Durum.htmlKacis(s.tur || "")}">${Durum.htmlKacis(s.tur || "")}</span> <span style="font-family:var(--mono)">${Durum.htmlKacis(s.istek || "")}</span></td>
        <td class="sayi">${Durum.htmlKacis(s.islem_ms)} ms</td>
        <td>${durumHtml}</td>
      `;
      govde.appendChild(tr);
    });
  }

  function gecmisTablosunuCiz() {
    const govde = document.getElementById("canli-gecmis-govde");
    const gecmis = Durum.state.canliGecmis;
    govde.innerHTML = "";
    if (!gecmis.length) {
      govde.innerHTML = `<tr><td colspan="7" class="bos-mesaj">Art arda çalıştırmaların kabul/red sayıları ve replay sonuçları burada listelenir.</td></tr>`;
      return;
    }

    gecmis.forEach((kayit) => {
      const tr = document.createElement("tr");
      if (kayit.kabulDegisti) {
        tr.classList.add("degisen-satir");
      }
      const degisimEtiketi = kayit.kabulDegisti
        ? ` <span class="rozet-mini vurgu" title="Önceki çalıştırmaya göre kabul edilen talep sayısı değişti.">Değişti</span>`
        : "";
      const replayHtml = kayit.gecti
        ? `<span class="durum-rozet tamam">✓ %100 Tutarlı (${Durum.htmlKacis(kayit.eslesen)}/${Durum.htmlKacis(kayit.toplam)})</span>`
        : `<span class="durum-rozet red">✗ Tutarsız</span>`;

      tr.innerHTML = `
        <td class="sayi"><strong>${Durum.htmlKacis(kayit.turNo)}</strong></td>
        <td>${Durum.htmlKacis(kayit.senaryo)}</td>
        <td class="sayi">${Durum.htmlKacis(kayit.isci_sayisi)}</td>
        <td class="sayi">${kayit.sure_ms.toFixed(1)}</td>
        <td class="sayi"><strong style="color:var(--yesil)">${Durum.htmlKacis(kayit.tamam)}</strong>${degisimEtiketi}</td>
        <td class="sayi"><strong style="color:var(--kirmizi)">${Durum.htmlKacis(kayit.red)}</strong></td>
        <td>${replayHtml}</td>
      `;
      govde.appendChild(tr);
    });
  }

  async function tekCalistirmaYap() {
    const p = Durum.ustCubuktanParametreleriOku();
    document.getElementById("canli-durum-metni").textContent =
      `Canlı mod çalışıyor (${p.isci_sayisi} işçi)...`;
    document.getElementById("sekme-rozet-canli").textContent = "Çalışıyor...";

    const baslatYanit = await API.canliBaslat(
      Durum.state.baslangicMetni,
      Durum.state.taleplerMetni,
      { isci_sayisi: p.isci_sayisi }
    );
    ilerlemeGuncelle(baslatYanit);

    let sonDurum = baslatYanit;
    while (!sonDurum.bitti) {
      await new Promise((r) => setTimeout(r, 30));
      sonDurum = await API.canliDurum(baslatYanit.id);
      ilerlemeGuncelle(sonDurum);
    }
    if (sonDurum.hata) {
      document.getElementById("canli-durum-metni").textContent = `Hata: ${sonDurum.hata}`;
      document.getElementById("sekme-rozet-canli").textContent = "✗ Hata";
      throw new Error(sonDurum.hata);
    }

    sonGunlukMetni = sonDurum.jsonl_metni || "";
    document.getElementById("btn-canli-gunluk-indir").disabled = !sonGunlukMetni;

    const dogrulama = sonDurum.dogrulama || { gecti: false, eslesen: 0, toplam: 0, hatalar: [] };
    const replayKutu = document.getElementById("canli-replay-kutu");
    const replaySonuc = document.getElementById("canli-replay-sonuc");

    if (dogrulama.gecti) {
      replayKutu.className = "canli-replay-kutu gecti";
      replaySonuc.textContent = `✓ Geçti (${dogrulama.eslesen}/${dogrulama.toplam})`;
      document.getElementById("sekme-rozet-canli").textContent = `✓ ${sonDurum.tamam} Kabul`;
    } else {
      replayKutu.className = "canli-replay-kutu kaldi";
      replaySonuc.textContent = `✗ Kaldı (${(dogrulama.hatalar || [])[0] || "Hata"})`;
      document.getElementById("sekme-rozet-canli").textContent = "✗ Hata";
    }

    document.getElementById("canli-durum-metni").textContent =
      `Tamamlandı: ${sonDurum.tamam} TAMAM, ${sonDurum.red} RED (${sonDurum.isci_sayisi} işçi, ${Number(sonDurum.gecen_ms).toFixed(1)} ms).`;

    gunlukTablosunuCiz(sonDurum.gunluk);

    const onceki = Durum.state.canliGecmis.find((k) => k.senaryo === Durum.state.aktifSenaryoAdi);
    const kabulDegisti = onceki != null && onceki.tamam !== sonDurum.tamam;

    Durum.state.canliGecmis.unshift({
      turNo: ++gecmisSayaci,
      senaryo: Durum.state.aktifSenaryoAdi,
      isci_sayisi: sonDurum.isci_sayisi,
      sure_ms: Number(sonDurum.gecen_ms || 0),
      tamam: sonDurum.tamam,
      red: sonDurum.red,
      gecti: dogrulama.gecti,
      eslesen: dogrulama.eslesen,
      toplam: dogrulama.toplam,
      kabulDegisti,
    });
    gecmisTablosunuCiz();
    return sonDurum;
  }

  async function calistirTek() {
    if (calisiyor) return;
    calisiyor = true;
    dugmeleriAyarla(false);
    try {
      const sonuc = await tekCalistirmaYap();
      const d = sonuc.dogrulama || { eslesen: 0, toplam: 0 };
      Durum.bildirimGoster(
        `Canlı mod tamamlandı (Tamam: ${sonuc.tamam}, Red: ${sonuc.red}, ${d.eslesen}/${d.toplam} doğrulamadan geçti.)`,
        "basari"
      );
    } catch (err) {
      Durum.bildirimGoster(`HATA: Canlı mod hatası: ${err.message}`, "hata");
    } finally {
      calisiyor = false;
      dugmeleriAyarla(true);
    }
  }

  async function calistirCoklu(adet = 5) {
    if (calisiyor) return;
    calisiyor = true;
    dugmeleriAyarla(false);
    try {
      const kabuller = [];
      let eslesen = Infinity;
      let toplam = 0;
      for (let i = 1; i <= adet; i++) {
        Durum.bildirimGoster(`Canlı mod ${i}/${adet} çalıştırılıyor...`);
        const s = await tekCalistirmaYap();
        kabuller.push(s.tamam);
        const d = s.dogrulama || { eslesen: 0, toplam: 0 };
        eslesen = Math.min(eslesen, Number(d.eslesen || 0));
        toplam = Number(d.toplam || toplam);
      }
      if (!Number.isFinite(eslesen)) eslesen = 0;
      const farkli = new Set(kabuller).size > 1;
      Durum.bildirimGoster(
        `${adet} Kez çalıştırıldı - Kabul sayıları: [${kabuller.join(", ")}] ${
          farkli
            ? `(Yarış nedeniyle kabul sayısı değişti, ${eslesen}/${toplam} doğrulamadan geçti.)`
            : `(${eslesen}/${toplam} doğrulamadan geçti.)`
        }`,
        "basari"
      );
    } catch (err) {
      Durum.bildirimGoster(`HATA: Canlı mod hatası: ${err.message}`, "hata");
    } finally {
      calisiyor = false;
      dugmeleriAyarla(true);
    }
  }

  function baslat() {
    document.getElementById("btn-canli-baslat").addEventListener("click", () => calistirTek());
    document.getElementById("btn-canli-coklu").addEventListener("click", () => calistirCoklu(5));
    document.getElementById("btn-canli-gunluk-indir").addEventListener("click", () => {
      if (sonGunlukMetni) {
        Durum.metinIndir("gunluk.jsonl", sonGunlukMetni);
      }
    });
    document.getElementById("btn-canli-gecmis-temizle").addEventListener("click", () => {
      Durum.state.canliGecmis = [];
      gecmisSayaci = 0;
      gecmisTablosunuCiz();
    });
  }

  document.addEventListener("DOMContentLoaded", baslat);

  return {
    calistirTek,
    calistirCoklu,
  };
})();
