from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from typing import Any

from . import politikalar
from .kurallar import RED, RezervasyonDurumu
from .model import Ayarlar, Talep


@dataclass
class _Isci:
    no: int
    son_talep: int | None = None
    parca: dict | None = None


@dataclass
class SimulasyonSonucu:
    sonuclar: list[dict]
    ozet: dict
    parcalar: list[dict]
    olaylar: list[dict] = field(default_factory=list)

    def satirlar(self) -> list[dict]:
        return [*self.sonuclar, {"ozet": self.ozet}]


class Simulator:
    def __init__(self, ayarlar: Ayarlar, talepler: list[Talep], olay_kaydi: bool = True):
        self.ayarlar = ayarlar
        self.talepler = talepler
        self._talep_haritasi = {talep.no: talep for talep in talepler}
        self.durum = RezervasyonDurumu(ayarlar)

        self._varislar = sorted(talepler, key=lambda talep: (talep.varis_ms, talep.no))
        self._varis_indeksi = 0
        self._bitis_yigini: list[tuple[int, int]] = []

        self.isciler = [_Isci(isci_no) for isci_no in range(1, ayarlar.isci_sayisi + 1)]
        self.kuyruk: list[Talep] = []
        self.kalan = {talep.no: talep.islem_ms for talep in talepler}
        self.baslama: dict[int, int] = {}
        self.bitis: dict[int, int] = {}
        self.son_isci: dict[int, int] = {}
        self.sonuc: dict[int, tuple[str, str | None]] = {}
        self.baglam_sayisi = 0
        self.parcalar: list[dict] = []
        self.olaylar: list[dict] = []
        self.t: int | None = None
        self._olay_kaydi = olay_kaydi

    def sonraki_olay_ani(self) -> int | None:
        aday_anlar = []
        if self._bitis_yigini:
            aday_anlar.append(self._bitis_yigini[0][0])
        if self._varis_indeksi < len(self._varislar):
            aday_anlar.append(self._varislar[self._varis_indeksi].varis_ms)
        return min(aday_anlar) if aday_anlar else None

    def olay_isle(self) -> None:
        zaman_ms = self.sonraki_olay_ani()
        if zaman_ms is None:
            return
        self.t = zaman_ms
        ayarlar = self.ayarlar

        biten_parcalar: list[dict] = []
        while self._bitis_yigini and self._bitis_yigini[0][0] == zaman_ms:
            _, isci_no = heapq.heappop(self._bitis_yigini)
            isci = self.isciler[isci_no - 1]
            if isci.parca is not None:
                biten_parcalar.append(isci.parca)
                isci.parca = None
        biten_parcalar.sort(key=lambda parca: parca["no"])

        sonuclanan_kayitlar: list[dict] = []
        ayrilan_talepler: list[Talep] = []
        for parca in biten_parcalar:
            talep_no = parca["no"]
            talep = self._talep_haritasi[talep_no]
            if self.kalan[talep_no] == 0:
                durum, kod = self.durum.uygula(talep)
                self.bitis[talep_no] = zaman_ms
                self.son_isci[talep_no] = parca["isci"]
                self.sonuc[talep_no] = (durum, kod)
                parca.update(son=True, durum=durum, kod=kod)
                sonuclanan_kayitlar.append({"no": talep_no, "isci": parca["isci"], "durum": durum, "kod": kod})
            else:
                ayrilan_talepler.append(talep)

        gelen_numaralar: list[int] = []
        while self._varis_indeksi < len(self._varislar) and self._varislar[self._varis_indeksi].varis_ms == zaman_ms:
            yeni_talep = self._varislar[self._varis_indeksi]
            self.kuyruk.append(yeni_talep)
            gelen_numaralar.append(yeni_talep.no)
            self._varis_indeksi += 1

        self.kuyruk.extend(ayrilan_talepler)

        atanan_kayitlar: list[dict] = []
        for isci in self.isciler:
            if isci.parca is not None or not self.kuyruk:
                continue
            secilen_indeks = politikalar.secilecek_sira(ayarlar, self.kuyruk, zaman_ms)
            talep = self.kuyruk.pop(secilen_indeks)
            talep_no = talep.no
            baglam_gerekli = isci.son_talep is not None and isci.son_talep != talep_no
            baglam_suresi = ayarlar.baglam_ms if baglam_gerekli else 0
            if baglam_gerekli:
                self.baglam_sayisi += 1
            calisma_baslangici = zaman_ms + baglam_suresi
            calisma_suresi = (
                min(self.kalan[talep_no], ayarlar.kuantum_ms)
                if ayarlar.politika in politikalar.KESINTILI
                else self.kalan[talep_no]
            )
            self.kalan[talep_no] -= calisma_suresi
            self.baslama.setdefault(talep_no, calisma_baslangici)
            parca = {
                "isci": isci.no,
                "no": talep_no,
                "baglam_bas": zaman_ms,
                "bas": calisma_baslangici,
                "bit": calisma_baslangici + calisma_suresi,
                "son": False,
                "durum": None,
                "kod": None,
            }
            self.parcalar.append(parca)
            isci.parca = parca
            isci.son_talep = talep_no
            heapq.heappush(self._bitis_yigini, (parca["bit"], isci.no))
            atanan_kayitlar.append(
                {
                    "isci": isci.no,
                    "no": talep_no,
                    "baglam_bas": zaman_ms,
                    "bas": calisma_baslangici,
                    "bit": parca["bit"],
                }
            )

        if self._olay_kaydi:
            self.olaylar.append(
                {
                    "t": zaman_ms,
                    "sonuclanan": sonuclanan_kayitlar,
                    "ayrilan": [talep.no for talep in ayrilan_talepler],
                    "gelen": gelen_numaralar,
                    "atanan": atanan_kayitlar,
                    "kuyruk_boyu": len(self.kuyruk),
                }
            )

    def calistir(self) -> SimulasyonSonucu:
        while self.sonraki_olay_ani() is not None:
            self.olay_isle()
        return SimulasyonSonucu(self._sonuc_satirlari(), self._ozet(), self.parcalar, self.olaylar)

    def an_ilerle(self, hedef_zaman_ms: int) -> None:
        while True:
            sonraki = self.sonraki_olay_ani()
            if sonraki is None or sonraki > hedef_zaman_ms:
                return
            self.olay_isle()

    def _sonuc_satirlari(self) -> list[dict]:
        satirlar = []
        for talep in sorted(self.talepler, key=lambda x: x.no):
            talep_no = talep.no
            durum, kod = self.sonuc[talep_no]
            satir: dict[str, Any] = {
                "no": talep_no,
                "isci": self.son_isci[talep_no],
                "baslama_ms": self.baslama[talep_no],
                "bitis_ms": self.bitis[talep_no],
                "bekleme_ms": self.bitis[talep_no] - talep.varis_ms - talep.islem_ms,
                "durum": durum,
            }
            if durum == RED:
                satir["kod"] = kod
            satirlar.append(satir)
        return satirlar

    def _ozet(self) -> dict:
        beklemeler = [self.bitis[t.no] - t.varis_ms - t.islem_ms for t in self.talepler]
        tamam_sayisi = sum(1 for durum, _ in self.sonuc.values() if durum != RED)
        return {
            "toplam_sure_ms": max(self.bitis.values(), default=0),
            "toplam_bekleme_ms": sum(beklemeler),
            "en_uzun_bekleme_ms": max(beklemeler, default=0),
            "baglam_degisimi": self.baglam_sayisi,
            "tamam": tamam_sayisi,
            "red": len(self.sonuc) - tamam_sayisi,
        }

    def goruntu(self, zaman_ms: int) -> dict:
        ayarlar = self.ayarlar
        kuyruk_dokumu = []
        for talep in politikalar.secim_sirasina_diz(ayarlar, self.kuyruk, zaman_ms):
            rol_onceligi, yas_payi, etkin = politikalar.etkin_oncelik(ayarlar, talep, zaman_ms)
            kuyruk_dokumu.append(
                {
                    "no": talep.no,
                    "kullanici": talep.kullanici,
                    "rol": ayarlar.kullanicilar.get(talep.kullanici),
                    "tur": talep.tur,
                    "istek": talep.istek_metni(),
                    "varis_ms": talep.varis_ms,
                    "islem_ms": talep.islem_ms,
                    "kalan_ms": self.kalan[talep.no],
                    "rol_onceligi": rol_onceligi,
                    "yas_payi": yas_payi,
                    "etkin_oncelik": etkin,
                }
            )
        isci_durumlari = []
        for isci in self.isciler:
            parca = isci.parca
            if parca is None:
                isci_durumlari.append(
                    {
                        "isci": isci.no,
                        "asama": "bos",
                        "asama_etiketi": "Boşta",
                        "son_talep": isci.son_talep,
                    }
                )
            else:
                asama = "baglam" if zaman_ms < parca["bas"] else "calisma"
                talep_nesnesi = self._talep_haritasi[parca["no"]]
                isci_durumlari.append(
                    {
                        "isci": isci.no,
                        "asama": asama,
                        "asama_etiketi": "Bağlam değişimi" if asama == "baglam" else "Çalışıyor",
                        "no": parca["no"],
                        "kullanici": talep_nesnesi.kullanici,
                        "istek": talep_nesnesi.istek_metni(),
                        "baglam_bas": parca["baglam_bas"],
                        "bas": parca["bas"],
                        "bit": parca["bit"],
                        "kalan_ms": self.kalan[parca["no"]] + max(0, parca["bit"] - max(zaman_ms, parca["bas"])),
                    }
                )
        return {
            "t": zaman_ms,
            "olay_t": self.t,
            "kuyruk": kuyruk_dokumu,
            "kuyruk_gelis_sirasi": [talep.no for talep in self.kuyruk],
            "isciler": isci_durumlari,
            "sahiplik": self.durum.sahiplik_tablosu(),
            "kullanici_slot": {
                kullanici_id: {
                    "adet": adet,
                    "kota": ayarlar.kota(kullanici_id),
                    "rol": ayarlar.kullanicilar.get(kullanici_id),
                }
                for kullanici_id, adet in self.durum.adet.items()
            },
            "sonuclanan": len(self.sonuc),
            "gelmemis": len(self._varislar) - self._varis_indeksi,
        }


def simule_et(ayarlar: Ayarlar, talepler: list[Talep], olay_kaydi: bool = False) -> SimulasyonSonucu:
    return Simulator(ayarlar, talepler, olay_kaydi=olay_kaydi).calistir()


def an_goruntusu(ayarlar: Ayarlar, talepler: list[Talep], zaman_ms: int) -> dict:
    simulator = Simulator(ayarlar, talepler, olay_kaydi=False)
    simulator.an_ilerle(zaman_ms)
    return simulator.goruntu(zaman_ms)
