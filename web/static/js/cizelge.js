window.Cizelge = (() => {
  const SOL_ETIKET_GENISLIK = 72;
  const SAG_BOSLUK = 20;
  const UST_CETVEL_YUKSEKLIK = 28;
  const ALT_MINIMAP_YUKSEKLIK = 0;

  let canvas = null;
  let ctx = null;
  let sarmal = null;
  let tooltip = null;
  let taramaDeseni = null;

  let veri = null;
  let toplamSure = 100;
  let gorunenBas = 0;
  let gorunenBit = 100;

  let kutular = [];
  let surukleniyor = false;
  let suruklemeBasX = 0;
  let suruklemeBasGorunen = 0;
  let suruklemeHareketEtti = false;

  function temaPaleti() {
    if (window.Durum && typeof Durum.koyuTemaMi === "function" && Durum.koyuTemaMi()) {
      return {
        solSutun: "#1a2234",
        satirKenar: "#1f2937",
        satirCift: "#111827",
        satirTek: "#162032",
        isciMetin: "#e2e8f0",
        cetvelBg: "#162032",
        cetvelAltKenar: "#334155",
        izgaraCizgi: "#1e293b",
        tickCizgi: "#64748b",
        cetvelMetin: "#cbd5e1",
        msMetin: "#94a3b8",
        desenBg: "#1e293b",
        desenCizgi: "#64748b",
        baglamKenar: "#475569",
        baglamMetin: "#cbd5e1",
        kutuRedKenar: "#f87171",
        kutuTamamKenar: "#4ade80",
        kutuNormalKenar: "rgba(255, 255, 255, 0.22)",
        vurguluKenar: "#f8fafc",
        rozetRedBg: "#dc2626",
        rozetTamamBg: "#16a34a",
        minimapBg: "#162032",
        minimapKenar: "#60a5fa",
        imlec: "#fb7185",
      };
    }
    return {
      solSutun: "#f8fafc",
      satirKenar: "#e2e8f0",
      satirCift: "#ffffff",
      satirTek: "#f8fafc",
      isciMetin: "#334155",
      cetvelBg: "#f1f5f9",
      cetvelAltKenar: "#cbd5e1",
      izgaraCizgi: "#f1f5f9",
      tickCizgi: "#94a3b8",
      cetvelMetin: "#475569",
      msMetin: "#64748b",
      desenBg: "#f1f5f9",
      desenCizgi: "#94a3b8",
      baglamKenar: "#94a3b8",
      baglamMetin: "#475569",
      kutuRedKenar: "#dc2626",
      kutuTamamKenar: "#16a34a",
      kutuNormalKenar: "rgba(15, 23, 42, 0.25)",
      vurguluKenar: "#0f172a",
      rozetRedBg: "#dc2626",
      rozetTamamBg: "#16a34a",
      minimapBg: "#f1f5f9",
      minimapKenar: "#2563eb",
      imlec: "#e11d48",
    };
  }

  function desenOlustur(c, palet) {
    const pCanvas = document.createElement("canvas");
    pCanvas.width = 10;
    pCanvas.height = 10;
    const pCtx = pCanvas.getContext("2d");
    pCtx.fillStyle = palet.desenBg;
    pCtx.fillRect(0, 0, 10, 10);
    pCtx.strokeStyle = palet.desenCizgi;
    pCtx.lineWidth = 1.6;
    pCtx.beginPath();
    pCtx.moveTo(-2, 10);
    pCtx.lineTo(10, -2);
    pCtx.moveTo(2, 12);
    pCtx.lineTo(12, 2);
    pCtx.stroke();
    return c.createPattern(pCanvas, "repeat");
  }

  function temaGuncelle() {
    taramaDeseni = null;
    ciz();
  }

  function yuvarlakKutu(c, x, y, w, h, r) {
    const yaricap = Math.min(r, w / 2, h / 2);
    c.beginPath();
    c.moveTo(x + yaricap, y);
    c.lineTo(x + w - yaricap, y);
    c.quadraticCurveTo(x + w, y, x + w, y + yaricap);
    c.lineTo(x + w, y + h - yaricap);
    c.quadraticCurveTo(x + w, y + h, x + w - yaricap, y + h);
    c.lineTo(x + yaricap, y + h);
    c.quadraticCurveTo(x, y + h, x, y + h - yaricap);
    c.lineTo(x, y + yaricap);
    c.quadraticCurveTo(x, y, x + yaricap, y);
    c.closePath();
  }

  function zamanX(ms, cizimGenisligi) {
    const aralik = Math.max(1, gorunenBit - gorunenBas);
    return SOL_ETIKET_GENISLIK + ((ms - gorunenBas) / aralik) * cizimGenisligi;
  }

  function xZaman(x, cizimGenisligi) {
    const aralik = Math.max(1, gorunenBit - gorunenBas);
    const oran = (x - SOL_ETIKET_GENISLIK) / Math.max(1, cizimGenisligi);
    return gorunenBas + oran * aralik;
  }

  function cetvelAdimiHesapla(aralik) {
    const ham = aralik / 10;
    const basamaklar = [1, 2, 5, 10, 20, 25, 50, 100, 200, 500, 1000, 2000, 5000];
    return basamaklar.find((b) => b >= ham) || Math.ceil(ham / 1000) * 1000;
  }

  function veriYukle(simSonuc) {
    veri = simSonuc;
    toplamSure = Math.max(1, simSonuc.ozet.toplam_sure_ms || 1);
    gorunenBas = 0;
    gorunenBit = toplamSure;
    ciz();
  }

  function zoomYap(katsayi, merkezOran = 0.5) {
    const mevcutAralik = gorunenBit - gorunenBas;
    const enKucukAralik = Math.min(10, toplamSure);
    const yeniAralik = Math.min(toplamSure, Math.max(enKucukAralik, mevcutAralik * katsayi));
    const merkezZaman = gorunenBas + mevcutAralik * merkezOran;
    gorunenBas = Math.max(0, merkezZaman - yeniAralik * merkezOran);
    gorunenBit = gorunenBas + yeniAralik;
    if (gorunenBit > toplamSure) {
      gorunenBit = toplamSure;
      gorunenBas = Math.max(0, gorunenBit - yeniAralik);
    }
    ciz();
  }

  function sigdir() {
    gorunenBas = 0;
    gorunenBit = toplamSure;
    ciz();
  }

  function talebeOdaklan(talepNo) {
    if (!veri) return;
    const ilgili = veri.parcalar.filter((p) => p.no === talepNo);
    if (!ilgili.length) {
      ciz();
      return;
    }
    const minT = Math.min(...ilgili.map((p) => p.baglam_bas));
    const maxT = Math.max(...ilgili.map((p) => p.bit));
    const mevcutAralik = gorunenBit - gorunenBas;
    if (minT < gorunenBas || maxT > gorunenBit) {
      const hedefAralik = Math.max(mevcutAralik, (maxT - minT) * 1.6, 20);
      const orta = (minT + maxT) / 2;
      gorunenBas = Math.max(0, orta - hedefAralik / 2);
      gorunenBit = Math.min(toplamSure, gorunenBas + hedefAralik);
      gorunenBas = Math.max(0, gorunenBit - Math.min(toplamSure, hedefAralik));
    }
    ciz();
  }

  function ciz() {
    if (!canvas || !ctx || !sarmal) return;
    const dpr = window.devicePixelRatio || 1;
    const isciSayisi = veri ? veri.parametreler.isci_sayisi : 2;
    const talepSayisi = veri && veri.talep_tablosu ? veri.talep_tablosu.length : 0;
    const yogunMod = isciSayisi > 4 || talepSayisi > 20;
    const satirBazYukseklik = yogunMod ? 38 : 50;
    const minYukseklik = UST_CETVEL_YUKSEKLIK + isciSayisi * satirBazYukseklik + 6;
    canvas.style.height = `${minYukseklik}px`;
    const rect = sarmal.getBoundingClientRect();
    const genislik = Math.max(320, Math.floor(rect.width));
    const yukseklik = Math.max(minYukseklik, Math.floor(rect.height));

    if (canvas.width !== genislik * dpr || canvas.height !== yukseklik * dpr) {
      canvas.width = genislik * dpr;
      canvas.height = yukseklik * dpr;
    }
    canvas.style.height = `${yukseklik}px`;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, genislik, yukseklik);

    const palet = temaPaleti();
    if (!taramaDeseni) {
      taramaDeseni = desenOlustur(ctx, palet);
    }

    const cizimGenisligi = Math.max(80, genislik - SOL_ETIKET_GENISLIK - SAG_BOSLUK);
    const satirAlaniYukseklik = yukseklik - UST_CETVEL_YUKSEKLIK - ALT_MINIMAP_YUKSEKLIK - 6;
    const satirYukseklik = satirAlaniYukseklik / Math.max(1, isciSayisi);

    ctx.fillStyle = palet.solSutun;
    ctx.fillRect(0, 0, SOL_ETIKET_GENISLIK, yukseklik);
    ctx.strokeStyle = palet.satirKenar;
    ctx.lineWidth = 1;

    for (let i = 0; i < isciSayisi; i++) {
      const y = UST_CETVEL_YUKSEKLIK + i * satirYukseklik;
      ctx.fillStyle = i % 2 === 0 ? palet.satirCift : palet.satirTek;
      ctx.fillRect(SOL_ETIKET_GENISLIK, y, genislik - SOL_ETIKET_GENISLIK, satirYukseklik);
      ctx.beginPath();
      ctx.moveTo(0, y + satirYukseklik);
      ctx.lineTo(genislik, y + satirYukseklik);
      ctx.stroke();

      ctx.fillStyle = palet.isciMetin;
      ctx.font = "700 12px system-ui, sans-serif";
      ctx.textAlign = "left";
      ctx.textBaseline = "middle";
      ctx.fillText(`İşçi ${i + 1}`, 12, y + satirYukseklik / 2);
    }

    ctx.fillStyle = palet.cetvelBg;
    ctx.fillRect(0, 0, genislik, UST_CETVEL_YUKSEKLIK);
    ctx.strokeStyle = palet.cetvelAltKenar;
    ctx.beginPath();
    ctx.moveTo(0, UST_CETVEL_YUKSEKLIK);
    ctx.lineTo(genislik, UST_CETVEL_YUKSEKLIK);
    ctx.stroke();

    const adim = cetvelAdimiHesapla(gorunenBit - gorunenBas);
    const ilkTick = Math.ceil(gorunenBas / adim) * adim;
    ctx.font = "600 11px ui-monospace, monospace";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";

    for (let t = ilkTick; t <= gorunenBit + 0.001; t += adim) {
      const x = zamanX(t, cizimGenisligi);
      ctx.strokeStyle = palet.izgaraCizgi;
      ctx.beginPath();
      ctx.moveTo(x, UST_CETVEL_YUKSEKLIK);
      ctx.lineTo(x, yukseklik - ALT_MINIMAP_YUKSEKLIK);
      ctx.stroke();

      ctx.strokeStyle = palet.tickCizgi;
      ctx.beginPath();
      ctx.moveTo(x, UST_CETVEL_YUKSEKLIK - 5);
      ctx.lineTo(x, UST_CETVEL_YUKSEKLIK);
      ctx.stroke();

      ctx.fillStyle = palet.cetvelMetin;
      ctx.fillText(`${Math.round(t)}`, x, UST_CETVEL_YUKSEKLIK / 2);
    }

    ctx.fillStyle = palet.msMetin;
    ctx.textAlign = "left";
    ctx.fillText("ms", 12, UST_CETVEL_YUKSEKLIK / 2);

    kutular = [];
    if (veri && veri.parcalar) {
      const vurguluNo =
        Durum.state.uzerindekiTalepNo != null
          ? Durum.state.uzerindekiTalepNo
          : Durum.state.seciliTalepNo;

      veri.parcalar.forEach((p) => {
        if (p.bit < gorunenBas || p.baglam_bas > gorunenBit) return;
        const satirY = UST_CETVEL_YUKSEKLIK + (p.isci - 1) * satirYukseklik;
        const kutuY = satirY + Math.max(5, satirYukseklik * 0.14);
        const kutuH = Math.max(20, satirYukseklik * 0.72);
        const soluk = vurguluNo != null && vurguluNo !== p.no;
        const vurgulu = vurguluNo === p.no;

        ctx.save();
        ctx.globalAlpha = soluk ? 0.3 : 1.0;

        if (p.bas > p.baglam_bas) {
          const bx1 = Math.max(SOL_ETIKET_GENISLIK, zamanX(p.baglam_bas, cizimGenisligi));
          const bx2 = Math.min(SOL_ETIKET_GENISLIK + cizimGenisligi, zamanX(p.bas, cizimGenisligi));
          const bw = Math.max(0, bx2 - bx1);
          if (bw > 0.5) {
            ctx.fillStyle = taramaDeseni;
            yuvarlakKutu(ctx, bx1, kutuY + 2, bw, kutuH - 4, 4);
            ctx.fill();
            ctx.strokeStyle = palet.baglamKenar;
            ctx.lineWidth = 1;
            ctx.stroke();
            if (bw >= 24) {
              ctx.fillStyle = palet.baglamMetin;
              ctx.font = "700 9.5px ui-monospace, monospace";
              ctx.textAlign = "center";
              ctx.fillText("BĞL", bx1 + bw / 2, kutuY + kutuH / 2);
            }
            kutular.push({
              x: bx1,
              y: kutuY + 2,
              w: bw,
              h: kutuH - 4,
              tip: "baglam",
              parca: p,
            });
          }
        }

        const x1 = Math.max(SOL_ETIKET_GENISLIK, zamanX(p.bas, cizimGenisligi));
        const x2 = Math.min(SOL_ETIKET_GENISLIK + cizimGenisligi, zamanX(p.bit, cizimGenisligi));
        const w = Math.max(2, x2 - x1);
        const renk = Durum.kullaniciRengi(p.kullanici);

        yuvarlakKutu(ctx, x1, kutuY, w, kutuH, 5);
        ctx.fillStyle = renk;
        ctx.fill();

        if (p.son && p.durum === "RED") {
          ctx.save();
          ctx.strokeStyle = palet.kutuRedKenar;
          ctx.lineWidth = 2.6;
          ctx.setLineDash([5, 3]);
          yuvarlakKutu(ctx, x1 + 0.5, kutuY + 0.5, Math.max(1, w - 1), kutuH - 1, 5);
          ctx.stroke();
          ctx.restore();
        } else if (p.son && p.durum === "TAMAM") {
          ctx.strokeStyle = palet.kutuTamamKenar;
          ctx.lineWidth = 2;
          ctx.stroke();
        } else {
          ctx.strokeStyle = palet.kutuNormalKenar;
          ctx.lineWidth = 1;
          ctx.stroke();
        }

        if (vurgulu) {
          ctx.save();
          ctx.strokeStyle = palet.vurguluKenar;
          ctx.lineWidth = 2.5;
          yuvarlakKutu(ctx, x1 - 1, kutuY - 1, w + 2, kutuH + 2, 6);
          ctx.stroke();
          ctx.restore();
        }

        let rozetBilgi = null;
        if (p.son && w >= 35) {
          const rozetMetin =
            p.durum === "RED" && w >= 135 && kutuH >= 28 && p.kod ? `✗ ${p.kod}` : p.durum === "RED" ? "✗" : "✓";
          ctx.font = "700 9.5px ui-monospace, monospace";
          const rGenislik = rozetMetin.length > 1 ? Math.max(16, ctx.measureText(rozetMetin).width + 8) : 15;
          rozetBilgi = {
            metin: rozetMetin,
            genislik: rGenislik,
            rx: x1 + w - rGenislik - 2,
            ry: kutuY + 2,
          };
        }

        if (w >= 16) {
          const etiketAlanGenislik = rozetBilgi ? Math.max(0, rozetBilgi.rx - x1 - 2) : w;
          if (etiketAlanGenislik >= 16) {
            ctx.save();
            yuvarlakKutu(ctx, x1, kutuY, w, kutuH, 5);
            ctx.clip();
            ctx.fillStyle = "#ffffff";
            ctx.font = "700 11.5px system-ui, sans-serif";
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            const etiketMetin = etiketAlanGenislik >= 56 ? `#${p.no} (${p.kullanici})` : `#${p.no}`;
            const etiketX = rozetBilgi ? x1 + (rozetBilgi.rx - x1) / 2 : x1 + w / 2;
            ctx.fillText(etiketMetin, etiketX, kutuY + kutuH / 2);
            ctx.restore();
          }
        }

        if (rozetBilgi) {
          ctx.fillStyle = p.durum === "RED" ? palet.rozetRedBg : palet.rozetTamamBg;
          yuvarlakKutu(ctx, rozetBilgi.rx, rozetBilgi.ry, rozetBilgi.genislik, 13, 3);
          ctx.fill();
          ctx.fillStyle = "#ffffff";
          ctx.font = "700 9.5px ui-monospace, monospace";
          ctx.textAlign = "center";
          ctx.textBaseline = "middle";
          ctx.fillText(rozetBilgi.metin, rozetBilgi.rx + rozetBilgi.genislik / 2, rozetBilgi.ry + 6.5);
        }

        ctx.restore();

        kutular.push({
          x: x1,
          y: kutuY,
          w,
          h: kutuH,
          tip: "calisma",
          parca: p,
        });
      });
    }

    const seciliT = Durum.state.seciliT;
    if (seciliT >= gorunenBas && seciliT <= gorunenBit) {
      const px = zamanX(seciliT, cizimGenisligi);
      ctx.save();
      ctx.strokeStyle = palet.imlec;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(px, UST_CETVEL_YUKSEKLIK);
      ctx.lineTo(px, yukseklik - ALT_MINIMAP_YUKSEKLIK);
      ctx.stroke();

      ctx.fillStyle = palet.imlec;
      ctx.beginPath();
      ctx.moveTo(px - 6, UST_CETVEL_YUKSEKLIK);
      ctx.lineTo(px + 6, UST_CETVEL_YUKSEKLIK);
      ctx.lineTo(px, UST_CETVEL_YUKSEKLIK + 7);
      ctx.closePath();
      ctx.fill();
      ctx.restore();
    }
  }

  function kutuBul(x, y) {
    for (let i = kutular.length - 1; i >= 0; i--) {
      const k = kutular[i];
      if (x >= k.x && x <= k.x + k.w && y >= k.y && y <= k.y + k.h) {
        return k;
      }
    }
    return null;
  }

  function tooltipGoster(kutu, clientX, clientY) {
    if (!kutu) {
      tooltip.classList.add("gizli");
      return;
    }
    const p = kutu.parca;
    const baglamMetin =
      p.bas > p.baglam_bas ? `${p.baglam_bas}-${p.bas} ms (${p.bas - p.baglam_bas} ms)` : "Yok (0 ms)";
    const sonucMetin = p.son
      ? p.durum === "RED"
        ? `<span class="durum-rozet red">✗ ${Durum.htmlKacis(p.kod || "RED")}</span>`
        : `<span class="durum-rozet tamam">✓</span>`
      : "Kuantum sonunda kuyruğa döndü";

    tooltip.innerHTML = `
      <div class="tt-baslik">
        <span>Talep #${Durum.htmlKacis(p.no)} - ${Durum.htmlKacis(p.kullanici)} (${Durum.htmlKacis(p.rol || "Tanımsız")})</span>
        <span>İşçi ${Durum.htmlKacis(p.isci)}</span>
      </div>
      <div class="tt-satir"><span>Tür / İstek:</span><strong>${Durum.htmlKacis(p.tur)} - ${Durum.htmlKacis(p.istek)}</strong></div>
      <div class="tt-satir"><span>Bağlam değişimi:</span><strong>${Durum.htmlKacis(baglamMetin)}</strong></div>
      <div class="tt-satir"><span>Çalışma aralığı:</span><strong>${Durum.htmlKacis(p.bas)}-${Durum.htmlKacis(p.bit)} ms (${Durum.htmlKacis(p.bit - p.bas)} ms)</strong></div>
      <div class="tt-satir"><span>Varış / Toplam iş:</span><strong>${Durum.htmlKacis(p.varis_ms)} ms / ${Durum.htmlKacis(p.islem_ms)} ms</strong></div>
      <div class="tt-satir"><span>Parça sonucu:</span><strong>${sonucMetin}</strong></div>
    `;
    tooltip.classList.remove("gizli");
    const tx = Math.min(window.innerWidth - 310, clientX + 14);
    const ty = Math.min(window.innerHeight - 170, clientY + 14);
    tooltip.style.left = `${Math.max(8, tx)}px`;
    tooltip.style.top = `${Math.max(8, ty)}px`;
  }

  function baslat() {
    canvas = document.getElementById("zaman-cizelgesi");
    sarmal = document.getElementById("cizelge-sarmal");
    tooltip = document.getElementById("cizelge-tooltip");
    if (!canvas || !sarmal) return;
    ctx = canvas.getContext("2d");

    window.addEventListener("resize", () => ciz());
    document.getElementById("btn-zoom-in").addEventListener("click", () => zoomYap(0.7));
    document.getElementById("btn-zoom-out").addEventListener("click", () => zoomYap(1.4));
    document.getElementById("btn-zoom-reset").addEventListener("click", () => sigdir());

    sarmal.addEventListener(
      "wheel",
      (e) => {
        e.preventDefault();
        const rect = canvas.getBoundingClientRect();
        const cizimGenisligi = Math.max(80, rect.width - SOL_ETIKET_GENISLIK - SAG_BOSLUK);
        const oran = Math.min(1, Math.max(0, (e.clientX - rect.left - SOL_ETIKET_GENISLIK) / cizimGenisligi));
        zoomYap(e.deltaY < 0 ? 0.8 : 1.25, oran);
      },
      { passive: false }
    );

    sarmal.addEventListener("mousedown", (e) => {
      surukleniyor = true;
      suruklemeHareketEtti = false;
      suruklemeBasX = e.clientX;
      suruklemeBasGorunen = gorunenBas;
    });

    window.addEventListener("mousemove", (e) => {
      if (!canvas) return;
      const rect = canvas.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;

      if (surukleniyor) {
        const dx = e.clientX - suruklemeBasX;
        if (Math.abs(dx) > 3) suruklemeHareketEtti = true;
        const cizimGenisligi = Math.max(80, rect.width - SOL_ETIKET_GENISLIK - SAG_BOSLUK);
        const aralik = gorunenBit - gorunenBas;
        const dt = -(dx / cizimGenisligi) * aralik;
        gorunenBas = Math.max(0, Math.min(toplamSure - aralik, suruklemeBasGorunen + dt));
        gorunenBit = gorunenBas + aralik;
        ciz();
        return;
      }

      if (x >= 0 && x <= rect.width && y >= 0 && y <= rect.height) {
        const k = kutuBul(x, y);
        tooltipGoster(k, e.clientX, e.clientY);
        Durum.uzerindekiTalebiAyarla(k ? k.parca.no : null);
      } else {
        tooltip.classList.add("gizli");
        Durum.uzerindekiTalebiAyarla(null);
      }
    });

    window.addEventListener("mouseup", (e) => {
      if (!surukleniyor) return;
      surukleniyor = false;
      if (suruklemeHareketEtti) return;

      const rect = canvas.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;
      if (x < 0 || x > rect.width || y < 0 || y > rect.height) return;

      const k = kutuBul(x, y);
      if (k) {
        Durum.talepSec(k.parca.no, false);
      } else if (x >= SOL_ETIKET_GENISLIK) {
        const cizimGenisligi = Math.max(80, rect.width - SOL_ETIKET_GENISLIK - SAG_BOSLUK);
        const hedefT = Math.round(Math.max(0, Math.min(toplamSure, xZaman(x, cizimGenisligi))));
        if (window.Gezinme) window.Gezinme.anSec(hedefT);
      }
    });

    sarmal.addEventListener("mouseleave", () => {
      tooltip.classList.add("gizli");
      Durum.uzerindekiTalebiAyarla(null);
    });
  }

  document.addEventListener("DOMContentLoaded", baslat);

  return {
    veriYukle,
    ciz,
    temaGuncelle,
    talebeOdaklan,
    sigdir,
  };
})();
