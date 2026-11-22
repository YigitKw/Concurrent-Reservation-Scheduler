window.Durum = (() => {
  const KULLANICI_RENKLERI_ACIK = [
    "#2563eb",
    "#0d9488",
    "#7c3aed",
    "#ea580c",
    "#db2777",
    "#4f46e5",
    "#0284c7",
    "#65a30d",
  ];

  const KULLANICI_RENKLERI_KOYU = [
    "#2f66d0",
    "#0f7e74",
    "#6f42c1",
    "#c85617",
    "#be3473",
    "#4c51bf",
    "#0b75ad",
    "#4e7d19",
  ];

  const PARAMETRE_SINIRLARI = {
    "param-isci": { alt: 1, ust: 256, varsayilan: 2 },
    "param-kuantum": { alt: 1, ust: 10000000, varsayilan: 20 },
    "param-baglam": { alt: 0, ust: 10000000, varsayilan: 5 },
    "param-yaslanma": { alt: 1, ust: 10000000, varsayilan: 50 },
  };

  const state = {
    tema: "acik",
    aktifSenaryoAdi: "ornek",
    varsayilanBaslangic: "",
    varsayilanTalepler: "",
    baslangicMetni: "",
    taleplerMetni: "",
    parametreler: {
      politika: "RR",
      isci_sayisi: 2,
      kuantum_ms: 20,
      baglam_ms: 5,
      yaslanma_ms: 50,
    },
    simSonuc: null,
    seciliT: 0,
    seciliTalepNo: null,
    uzerindekiTalepNo: null,
    kullaniciRenkHaritasi: {},
    canliGecmis: [],
  };

  function htmlKacis(deger) {
    return String(deger ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function koyuTemaMi() {
    return state.tema === "koyu";
  }

  function aktifKullaniciPaleti() {
    return koyuTemaMi() ? KULLANICI_RENKLERI_KOYU : KULLANICI_RENKLERI_ACIK;
  }

  function kullaniciRenkleriniYenile() {
    const palet = aktifKullaniciPaleti();
    Object.keys(state.kullaniciRenkHaritasi).forEach((u, idx) => {
      state.kullaniciRenkHaritasi[u] = palet[idx % palet.length];
    });
  }

  function kullaniciRengi(kullaniciId) {
    if (!kullaniciId) return koyuTemaMi() ? "#475569" : "#64748b";
    const palet = aktifKullaniciPaleti();
    if (!state.kullaniciRenkHaritasi[kullaniciId]) {
      const indeks = Object.keys(state.kullaniciRenkHaritasi).length % palet.length;
      state.kullaniciRenkHaritasi[kullaniciId] = palet[indeks];
    }
    return state.kullaniciRenkHaritasi[kullaniciId];
  }

  function temaUygula(tema, kaydet = true) {
    state.tema = tema === "koyu" ? "koyu" : "acik";
    document.documentElement.setAttribute("data-tema", state.tema);
    const btn = document.getElementById("btn-tema-degistir");
    if (btn) {
      btn.setAttribute("aria-checked", koyuTemaMi() ? "true" : "false");
    }
    const etiket = document.getElementById("tema-etiket");
    if (etiket) {
      etiket.textContent = koyuTemaMi() ? "Koyu" : "Açık";
    }
    if (kaydet) {
      try {
        localStorage.setItem("kh_tema", state.tema);
      } catch (_) {}
    }
    kullaniciRenkleriniYenile();
    if (window.Cizelge && typeof window.Cizelge.temaGuncelle === "function") {
      window.Cizelge.temaGuncelle();
    }
    if (state.simSonuc) {
      if (window.Tablo) {
        window.Tablo.tabloyuCiz(state.simSonuc.talep_tablosu);
      }
      if (window.Gezinme) {
        window.Gezinme.anSec(state.seciliT);
      }
      if (window.Karsilastir) {
        window.Karsilastir.rozetGuncelle();
      }
    }
  }

  function bildirimGoster(mesaj, tip = "normal") {
    const el = document.getElementById("durum-bildirim");
    if (!el) return;
    el.textContent = mesaj;
    el.title = mesaj;
    const sinif = tip === "hata" ? " hata" : tip === "basari" ? " basari" : "";
    el.className = "durum-bildirim" + sinif;
    if (el.parentElement) {
      el.parentElement.className = "kpi-durum-kutu" + sinif;
    }
  }

  function ustCubuktanParametreleriOku() {
    const aktifBtn = document.querySelector("#politika-grup .segment.aktif");
    const politika = aktifBtn ? aktifBtn.dataset.politika : state.parametreler.politika;
    const tamSayiOku = (id) => {
      const sinir = PARAMETRE_SINIRLARI[id];
      const eleman = document.getElementById(id);
      const okunan = parseInt(eleman.value, 10);
      const temizDeger = Number.isNaN(okunan)
        ? sinir.varsayilan
        : Math.min(sinir.ust, Math.max(sinir.alt, okunan));
      eleman.value = String(temizDeger);
      return temizDeger;
    };
    state.parametreler = {
      politika,
      isci_sayisi: tamSayiOku("param-isci"),
      kuantum_ms: tamSayiOku("param-kuantum"),
      baglam_ms: tamSayiOku("param-baglam"),
      yaslanma_ms: tamSayiOku("param-yaslanma"),
    };
    return { ...state.parametreler };
  }

  function parametreleriUstCubugaYaz(p) {
    state.parametreler = { ...state.parametreler, ...p };
    document.querySelectorAll("#politika-grup .segment").forEach((btn) => {
      btn.classList.toggle("aktif", btn.dataset.politika === state.parametreler.politika);
    });
    document.getElementById("param-isci").value = state.parametreler.isci_sayisi;
    document.getElementById("param-kuantum").value = state.parametreler.kuantum_ms;
    document.getElementById("param-baglam").value = state.parametreler.baglam_ms;
    document.getElementById("param-yaslanma").value = state.parametreler.yaslanma_ms;
    politikaIpuclariniGuncelle();
  }

  function politikaIpuclariniGuncelle() {
    const pol = state.parametreler.politika;
    document.getElementById("kutu-kuantum").classList.toggle("gizli", pol !== "RR");
    document.getElementById("kutu-yaslanma").classList.toggle("gizli", pol !== "ONCELIK");
  }

  function kpiGuncelle(ozet, talepSayisi) {
    document.getElementById("kpi-toplam-sure").textContent = ozet.toplam_sure_ms;
    document.getElementById("kpi-toplam-bekleme").textContent = ozet.toplam_bekleme_ms;
    document.getElementById("kpi-en-uzun-bekleme").textContent = ozet.en_uzun_bekleme_ms;
    document.getElementById("kpi-baglam").textContent = ozet.baglam_degisimi;
    document.getElementById("kpi-tamam").textContent = ozet.tamam;
    document.getElementById("kpi-red").textContent = ozet.red;
    document.getElementById("rozet-talep-sayisi").textContent = talepSayisi;
    document.getElementById("sekme-rozet-talep").textContent = talepSayisi;
    const tabloAdetEl = document.getElementById("tablo-baslik-adet");
    if (tabloAdetEl) {
      tabloAdetEl.textContent = `${talepSayisi} talep`;
    }
  }

  async function simuleCalistir(secenekler = {}) {
    try {
      const p = ustCubuktanParametreleriOku();
      bildirimGoster(`Simülasyon çalıştırılıyor (${p.politika})...`);
      const sonuc = await API.simuleEt(state.baslangicMetni, state.taleplerMetni, p);
      state.simSonuc = sonuc;

      state.kullaniciRenkHaritasi = {};
      Object.keys(sonuc.kullanicilar || {}).forEach((u) => kullaniciRengi(u));

      kpiGuncelle(sonuc.ozet, sonuc.talep_tablosu.length);

      if (window.Gezinme) {
        window.Gezinme.hazirla(sonuc);
      }
      if (window.Cizelge) {
        window.Cizelge.veriYukle(sonuc);
      }
      if (window.Tablo) {
        window.Tablo.tabloyuCiz(sonuc.talep_tablosu);
        window.Tablo.olaylariCiz(sonuc.olaylar);
      }
      if (window.Karsilastir && (secenekler.karsilastirGuncelle || aktifSekmeId() === "gorunum-karsilastir")) {
        await window.Karsilastir.calistir();
      } else if (window.Karsilastir) {
        window.Karsilastir.rozetGuncelle();
      }

      bildirimGoster(
        `${p.politika} simülasyonu tamamlandı (${sonuc.talep_tablosu.length} talep, Toplam bekleme: ${sonuc.ozet.toplam_bekleme_ms} ms)`,
        "basari"
      );
      return true;
    } catch (err) {
      bildirimGoster(`HATA: ${err.message}`, "hata");
      return false;
    }
  }

  function talepSec(no, odakla = false) {
    state.seciliTalepNo = state.seciliTalepNo === no ? null : no;
    const etiket = document.getElementById("secili-talep-etiket");
    const temizleBtn = document.getElementById("btn-vurgulama-temizle");
    if (state.seciliTalepNo != null) {
      etiket.textContent = `Seçili Talep: #${state.seciliTalepNo}`;
      etiket.classList.remove("gizli");
      temizleBtn.classList.remove("gizli");
    } else {
      etiket.classList.add("gizli");
      temizleBtn.classList.add("gizli");
    }
    if (window.Cizelge) {
      if (odakla && state.seciliTalepNo != null) {
        window.Cizelge.talebeOdaklan(state.seciliTalepNo);
      } else {
        window.Cizelge.ciz();
      }
    }
    if (window.Tablo) {
      window.Tablo.secimiGuncelle(state.seciliTalepNo);
    }
  }

  function uzerindekiTalebiAyarla(no) {
    if (state.uzerindekiTalepNo === no) return;
    state.uzerindekiTalepNo = no;
    if (window.Cizelge) window.Cizelge.ciz();
  }

  function aktifSekmeId() {
    const aktif = document.querySelector(".menu-oge.aktif");
    return aktif ? aktif.dataset.gorunum : "gorunum-simulasyon";
  }

  function gorunumAc(gorunumId) {
    document.querySelectorAll(".menu-oge").forEach((btn) => {
      btn.classList.toggle("aktif", btn.dataset.gorunum === gorunumId);
    });
    document.querySelectorAll(".gorunum").forEach((panel) => {
      const eslesme = panel.id === gorunumId;
      panel.classList.toggle("aktif", eslesme);
      panel.classList.toggle("gizli", !eslesme);
    });
    if (gorunumId === "gorunum-simulasyon" && window.Cizelge) {
      requestAnimationFrame(() => window.Cizelge.ciz());
    }
    if (gorunumId === "gorunum-karsilastir" && window.Karsilastir) {
      window.Karsilastir.calistir();
    }
  }

  function kenarCubuguDegistir(darMi) {
    const menu = document.getElementById("sol-menu");
    const tetik = document.getElementById("btn-kenar-cubugu");
    if (!menu) return;
    const yeniDar = typeof darMi === "boolean" ? darMi : !menu.classList.contains("dar");
    menu.classList.toggle("dar", yeniDar);
    if (tetik) {
      tetik.setAttribute("aria-expanded", yeniDar ? "false" : "true");
    }
    try {
      localStorage.setItem("kh_menu_dar", yeniDar ? "1" : "0");
    } catch (_) {}
    setTimeout(() => {
      if (window.Cizelge) window.Cizelge.ciz();
    }, 200);
  }

  async function senaryoYukle(ad) {
    try {
      bildirimGoster(`Senaryo yükleniyor: ${ad}...`);
      const detay = await API.ornekDetayGetir(ad);
      state.aktifSenaryoAdi = detay.ad;
      state.varsayilanBaslangic = detay.baslangic;
      state.varsayilanTalepler = detay.talepler;
      state.baslangicMetni = detay.baslangic;
      state.taleplerMetni = detay.talepler;
      state.seciliTalepNo = null;
      document.getElementById("secili-talep-etiket").classList.add("gizli");
      document.getElementById("btn-vurgulama-temizle").classList.add("gizli");

      document.getElementById("txt-baslangic").value = detay.baslangic;
      document.getElementById("txt-talepler").value = detay.talepler;
      const secici = document.getElementById("senaryo-sec");
      if (secici) secici.value = detay.ad;
      parametreleriUstCubugaYaz(detay.parametreler);
      await simuleCalistir({ karsilastirGuncelle: aktifSekmeId() === "gorunum-karsilastir" });
    } catch (err) {
      bildirimGoster(`HATA: Senaryo yüklenemedi: ${err.message}`, "hata");
    }
  }

  function cekmeceAcKapat(acik) {
    document.getElementById("dosya-arka-plan").classList.toggle("gizli", !acik);
    document.getElementById("dosya-cekmece").classList.toggle("gizli", !acik);
    document.getElementById("editor-hata").classList.add("gizli");
    if (acik) {
      const p = ustCubuktanParametreleriOku();
      let baslangic = state.baslangicMetni;
      try {
        const nesne = JSON.parse(baslangic);
        if (
          nesne &&
          typeof nesne === "object" &&
          !Array.isArray(nesne) &&
          Object.keys(p).some((k) => nesne[k] !== p[k])
        ) {
          Object.assign(nesne, p);
          baslangic = JSON.stringify(nesne, null, 2);
        }
      } catch (_) {}
      document.getElementById("txt-baslangic").value = baslangic;
      document.getElementById("txt-talepler").value = state.taleplerMetni;
    }
  }

  function dosyaIcerigiOku(fileInput, hedefTextareaId, baslangicMi = false) {
    const file = fileInput.files && fileInput.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async () => {
      const metin = String(reader.result || "");
      document.getElementById(hedefTextareaId).value = metin;
      if (baslangicMi) {
        try {
          const dogrulama = await API.parametreleriDogrula(metin);
          parametreleriUstCubugaYaz(dogrulama.parametreler);
          document.getElementById("editor-hata").classList.add("gizli");
        } catch (err) {
          const hataEl = document.getElementById("editor-hata");
          hataEl.textContent = err.message;
          hataEl.classList.remove("gizli");
        }
      }
    };
    reader.readAsText(file, "utf-8");
  }

  function metinIndir(dosyaAdi, icerik) {
    const blob = new Blob([icerik], { type: "application/x-jsonlines;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = dosyaAdi;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  async function baslat() {
    let kayitliTema = null;
    try {
      kayitliTema = localStorage.getItem("kh_tema");
    } catch (_) {}
    const sistemKoyu =
      window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    temaUygula(kayitliTema || (sistemKoyu ? "koyu" : "acik"), false);

    const temaDugme = document.getElementById("btn-tema-degistir");
    if (temaDugme) {
      temaDugme.addEventListener("click", () => {
        temaUygula(koyuTemaMi() ? "acik" : "koyu", true);
      });
    }

    const { ornekler } = await API.ornekleriGetir();
    const secici = document.getElementById("senaryo-sec");
    secici.innerHTML = "";
    ornekler.forEach((s) => {
      const opt = document.createElement("option");
      opt.value = s.ad;
      opt.textContent = s.baslik;
      opt.title = s.aciklama;
      secici.appendChild(opt);
    });
    const ozelOpt = document.createElement("option");
    ozelOpt.value = "ozel";
    ozelOpt.textContent = "Özel Girdi";
    ozelOpt.hidden = true;
    secici.appendChild(ozelOpt);
    secici.addEventListener("change", () => {
      if (secici.value !== "ozel") senaryoYukle(secici.value);
    });

    document.querySelectorAll("#politika-grup .segment").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("#politika-grup .segment").forEach((b) => b.classList.remove("aktif"));
        btn.classList.add("aktif");
        state.parametreler.politika = btn.dataset.politika;
        politikaIpuclariniGuncelle();
        simuleCalistir();
      });
    });

    document.querySelectorAll(".stepper button").forEach((btn) => {
      btn.addEventListener("click", () => {
        const input = document.getElementById(btn.dataset.hedef);
        const adim = parseInt(btn.dataset.adim, 10);
        const min = parseInt(input.min, 10);
        const max = parseInt(input.max, 10);
        const okunan = parseInt(input.value, 10);
        const mevcut = Number.isNaN(okunan) ? min : okunan;
        input.value = Math.min(max, Math.max(min, mevcut + adim));
        simuleCalistir();
      });
    });
    ["param-isci", "param-kuantum", "param-baglam", "param-yaslanma"].forEach((id) => {
      document.getElementById(id).addEventListener("change", () => simuleCalistir());
    });

    document.getElementById("btn-simule").addEventListener("click", () => simuleCalistir());

    let kayitliDar = false;
    try {
      kayitliDar = localStorage.getItem("kh_menu_dar") === "1";
    } catch (_) {}
    if (kayitliDar) {
      const menu = document.getElementById("sol-menu");
      const tetik = document.getElementById("btn-kenar-cubugu");
      if (menu) menu.classList.add("dar");
      if (tetik) tetik.setAttribute("aria-expanded", "false");
    }

    const kenarBtn = document.getElementById("btn-kenar-cubugu");
    if (kenarBtn) {
      kenarBtn.addEventListener("click", () => kenarCubuguDegistir());
    }

    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "b") {
        const tag = e.target && e.target.tagName ? e.target.tagName.toLowerCase() : "";
        if (tag === "textarea" || tag === "input") return;
        e.preventDefault();
        kenarCubuguDegistir();
      }
    });

    document.querySelectorAll(".menu-oge").forEach((btn) => {
      btn.addEventListener("click", () => {
        gorunumAc(btn.dataset.gorunum);
      });
    });

    const tabloDosyaBtn = document.getElementById("btn-tablo-dosya");
    if (tabloDosyaBtn) {
      tabloDosyaBtn.addEventListener("click", () => cekmeceAcKapat(true));
    }

    document.getElementById("btn-vurgulama-temizle").addEventListener("click", () => {
      if (state.seciliTalepNo != null) talepSec(state.seciliTalepNo);
    });
    document.getElementById("btn-jsonl-indir").addEventListener("click", () => {
      if (state.simSonuc) {
        metinIndir(`sonuclar_${state.parametreler.politika.toLowerCase()}.jsonl`, state.simSonuc.jsonl_metni);
      }
    });
    document.getElementById("btn-jsonl-kopyala").addEventListener("click", async () => {
      if (state.simSonuc && navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(state.simSonuc.jsonl_metni);
        bildirimGoster("Sonuçlar (sonuclar.jsonl) panoya kopyalandı.", "basari");
      }
    });

    document.getElementById("btn-dosya-panel").addEventListener("click", () => cekmeceAcKapat(true));
    document.getElementById("btn-dosya-kapat").addEventListener("click", () => cekmeceAcKapat(false));
    document.getElementById("dosya-arka-plan").addEventListener("click", () => cekmeceAcKapat(false));

    document.getElementById("file-baslangic").addEventListener("change", (e) => {
      dosyaIcerigiOku(e.target, "txt-baslangic", true);
    });
    document.getElementById("file-talepler").addEventListener("change", (e) => {
      dosyaIcerigiOku(e.target, "txt-talepler", false);
    });

    document.getElementById("btn-editor-sifirla").addEventListener("click", () => {
      document.getElementById("txt-baslangic").value = state.varsayilanBaslangic;
      document.getElementById("txt-talepler").value = state.varsayilanTalepler;
      document.getElementById("editor-hata").classList.add("gizli");
    });

    document.getElementById("btn-editor-uygula").addEventListener("click", async () => {
      const yeniBaslangic = document.getElementById("txt-baslangic").value;
      const yeniTalepler = document.getElementById("txt-talepler").value;
      const hataEl = document.getElementById("editor-hata");
      try {
        const dogrulama = await API.parametreleriDogrula(yeniBaslangic, yeniTalepler);
        const oncekiBaslangic = state.baslangicMetni;
        const oncekiTalepler = state.taleplerMetni;
        state.baslangicMetni = yeniBaslangic;
        state.taleplerMetni = yeniTalepler;
        parametreleriUstCubugaYaz(dogrulama.parametreler);
        const basarili = await simuleCalistir({ karsilastirGuncelle: true });
        if (basarili) {
          if (yeniBaslangic !== state.varsayilanBaslangic || yeniTalepler !== state.varsayilanTalepler) {
            state.aktifSenaryoAdi = "ozel";
            const secici = document.getElementById("senaryo-sec");
            if (secici) secici.value = "ozel";
          }
          cekmeceAcKapat(false);
        } else {
          state.baslangicMetni = oncekiBaslangic;
          state.taleplerMetni = oncekiTalepler;
          hataEl.textContent = document.getElementById("durum-bildirim").textContent;
          hataEl.classList.remove("gizli");
        }
      } catch (err) {
        hataEl.textContent = err.message;
        hataEl.classList.remove("gizli");
      }
    });

    await senaryoYukle("ornek");
  }

  document.addEventListener("DOMContentLoaded", baslat);

  return {
    state,
    htmlKacis,
    koyuTemaMi,
    temaUygula,
    kullaniciRengi,
    bildirimGoster,
    ustCubuktanParametreleriOku,
    simuleCalistir,
    talepSec,
    uzerindekiTalebiAyarla,
    gorunumAc,
    sekmeAc: gorunumAc,
    kenarCubuguDegistir,
    metinIndir,
  };
})();
