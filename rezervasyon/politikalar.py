from __future__ import annotations

from typing import Callable

from .model import Ayarlar, Talep

KESINTILI = {"RR"}


def etkin_oncelik(ayarlar: Ayarlar, talep: Talep, zaman_ms: int) -> tuple[int, int, int]:
    rol_onceligi = ayarlar.rol_onceligi(talep.kullanici)
    yaslanma_payi = max(0, zaman_ms - talep.varis_ms) // ayarlar.yaslanma_ms
    return rol_onceligi, yaslanma_payi, rol_onceligi + yaslanma_payi


def secim_anahtari(ayarlar: Ayarlar, zaman_ms: int) -> Callable[[Talep], tuple]:
    politika = ayarlar.politika
    if politika == "FCFS":
        return lambda talep: (talep.varis_ms, talep.no)
    if politika == "SJF":
        return lambda talep: (talep.islem_ms, talep.varis_ms, talep.no)
    if politika == "ONCELIK":
        return lambda talep: (-etkin_oncelik(ayarlar, talep, zaman_ms)[2], talep.varis_ms, talep.no)
    raise ValueError(f"Anahtar tanımsız: {politika}")


def secilecek_sira(ayarlar: Ayarlar, kuyruk: list[Talep], zaman_ms: int) -> int:
    if ayarlar.politika == "RR":
        return 0
    anahtar_fonksiyonu = secim_anahtari(ayarlar, zaman_ms)
    return min(range(len(kuyruk)), key=lambda i: anahtar_fonksiyonu(kuyruk[i]))


def secim_sirasina_diz(ayarlar: Ayarlar, kuyruk: list[Talep], zaman_ms: int) -> list[Talep]:
    if ayarlar.politika == "RR":
        return list(kuyruk)
    return sorted(kuyruk, key=secim_anahtari(ayarlar, zaman_ms))
