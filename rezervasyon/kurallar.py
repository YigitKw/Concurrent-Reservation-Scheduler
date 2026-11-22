from __future__ import annotations

from typing import Any

from .model import Ayarlar, Talep

TAMAM = "TAMAM"
RED = "RED"

BULUNAMADI = "BULUNAMADI"
GECERSIZ_PAKET = "GECERSIZ_PAKET"
SLOT_DOLU = "SLOT_DOLU"
KOTA_DOLU = "KOTA_DOLU"
SAHIP_DEGIL = "SAHIP_DEGIL"

SlotAnahtari = tuple[str, int]


def _kalem_cifti(kalem: Any) -> tuple[Any, Any]:
    if isinstance(kalem, dict):
        return kalem.get("kaynak"), kalem.get("slot")
    return None, None


def istenen_slotlar(talep: Talep) -> list[tuple[Any, Any]]:
    if talep.tur == "paket":
        if not isinstance(talep.kalemler, list):
            return []
        return [_kalem_cifti(kalem) for kalem in talep.kalemler]
    return [(talep.kaynak, talep.slot)]


def _hashlenebilir(deger: Any) -> Any:
    try:
        hash(deger)
        return deger
    except TypeError:
        return repr(deger)


def statik_denetim(ayarlar: Ayarlar, talep: Talep) -> str | None:
    if talep.tur == "paket":
        kalemler = talep.kalemler
        if not isinstance(kalemler, list) or len(kalemler) not in (2, 3):
            return GECERSIZ_PAKET
        if any(
            not isinstance(kalem, dict) or "kaynak" not in kalem or "slot" not in kalem
            for kalem in kalemler
        ):
            return GECERSIZ_PAKET
        tekrarsiz_ciftler = {
            (
                (type(kalem["kaynak"]), _hashlenebilir(kalem["kaynak"])),
                (type(kalem["slot"]), _hashlenebilir(kalem["slot"])),
            )
            for kalem in kalemler
        }
        if len(tekrarsiz_ciftler) != len(kalemler):
            return GECERSIZ_PAKET
    elif talep.tur not in ("rezervasyon", "iptal"):
        return BULUNAMADI

    if not isinstance(talep.kullanici, str) or talep.kullanici not in ayarlar.kullanicilar:
        return BULUNAMADI
    for kaynak, slot in istenen_slotlar(talep):
        if not ayarlar.slot_gecerli(kaynak, slot):
            return BULUNAMADI
    return None


class RezervasyonDurumu:
    def __init__(self, ayarlar: Ayarlar):
        self.ayarlar = ayarlar
        self.sahip: dict[SlotAnahtari, str | None] = {
            (kaynak, slot_no): None
            for kaynak, adet in ayarlar.kaynaklar.items()
            for slot_no in range(1, adet + 1)
        }
        self.adet: dict[str, int] = {kullanici_id: 0 for kullanici_id in ayarlar.kullanicilar}

    def uygula(self, talep: Talep) -> tuple[str, str | None]:
        statik_hata_kodu = statik_denetim(self.ayarlar, talep)
        if statik_hata_kodu is not None:
            return RED, statik_hata_kodu

        kullanici = talep.kullanici
        slotlar = istenen_slotlar(talep)

        if talep.tur == "iptal":
            hedef_slot = slotlar[0]
            if self.sahip[hedef_slot] != kullanici:
                return RED, SAHIP_DEGIL
            self.sahip[hedef_slot] = None
            self.adet[kullanici] -= 1
            return TAMAM, None

        if any(self.sahip[slot_cifti] is not None for slot_cifti in slotlar):
            return RED, SLOT_DOLU
        if self.adet[kullanici] + len(slotlar) > self.ayarlar.kota(kullanici):
            return RED, KOTA_DOLU
        for slot_cifti in slotlar:
            self.sahip[slot_cifti] = kullanici
        self.adet[kullanici] += len(slotlar)
        return TAMAM, None

    def sahiplik_tablosu(self) -> dict[str, list[str | None]]:
        return {
            kaynak: [self.sahip[(kaynak, slot_no)] for slot_no in range(1, adet + 1)]
            for kaynak, adet in self.ayarlar.kaynaklar.items()
        }
