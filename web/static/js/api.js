window.API = (() => {
  async function istek(yol, secenekler = {}) {
    const yanit = await fetch(yol, {
      headers: { "Content-Type": "application/json" },
      ...secenekler,
    });
    const veri = await yanit.json().catch(() => ({}));
    if (!yanit.ok) {
      throw new Error(veri.hata || `HTTP ${yanit.status} hatası`);
    }
    return veri;
  }

  return {
    ornekleriGetir: () => istek("/api/ornekler"),
    ornekDetayGetir: (ad) => istek(`/api/ornek/${encodeURIComponent(ad)}`),
    parametreleriDogrula: (baslangic, talepler) =>
      istek("/api/parametreler", {
        method: "POST",
        body: JSON.stringify({ baslangic, talepler }),
      }),
    simuleEt: (baslangic, talepler, ustune_yaz) =>
      istek("/api/simule", {
        method: "POST",
        body: JSON.stringify({ baslangic, talepler, ustune_yaz }),
      }),
    anGoruntusuGetir: (baslangic, talepler, ustune_yaz, t) =>
      istek("/api/an", {
        method: "POST",
        body: JSON.stringify({ baslangic, talepler, ustune_yaz, t }),
      }),
    karsilastir: (baslangic, talepler, ustune_yaz) =>
      istek("/api/karsilastir", {
        method: "POST",
        body: JSON.stringify({ baslangic, talepler, ustune_yaz }),
      }),
    canliBaslat: (baslangic, talepler, ustune_yaz) =>
      istek("/api/canli/baslat", {
        method: "POST",
        body: JSON.stringify({ baslangic, talepler, ustune_yaz }),
      }),
    canliDurum: (id) => istek(`/api/canli/durum?id=${encodeURIComponent(id)}`),
  };
})();
