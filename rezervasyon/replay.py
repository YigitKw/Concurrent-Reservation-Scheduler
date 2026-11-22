from __future__ import annotations

from collections import Counter
from typing import Any

from .kurallar import RED, RezervasyonDurumu
from .model import Ayarlar, Talep


def _tamsayi(deger: Any) -> bool:
    return isinstance(deger, int) and not isinstance(deger, bool)


def gunlugu_dogrula(ayarlar: Ayarlar, talepler: list[Talep], gunluk: list[dict]) -> dict:
    hatalar: list[str] = []
    talep_haritasi = {talep.no: talep for talep in talepler}

    gecerli_satirlar: list[dict] = []
    for indeks, satir in enumerate(gunluk, start=1):
        if not isinstance(satir, dict):
            hatalar.append(f"günlük {indeks}. satırı bir JSON nesnesi değil")
        else:
            gecerli_satirlar.append(satir)

    siralar = [satir.get("sira") for satir in gecerli_satirlar]
    if not all(_tamsayi(x) for x in siralar) or sorted(siralar) != list(range(1, len(gunluk) + 1)):
        hatalar.append("sira alanları 1'den başlayıp boşluksuz ve tekrarsız artmıyor")

    gecersiz_numaralar = [satir.get("no") for satir in gecerli_satirlar if not _tamsayi(satir.get("no"))]
    if gecersiz_numaralar:
        hatalar.append(f"geçersiz talep numarası: {gecersiz_numaralar[:20]!r}")

    numara_sayaci = Counter(satir.get("no") for satir in gecerli_satirlar if _tamsayi(satir.get("no")))
    for no, adet in sorted((k, v) for k, v in numara_sayaci.items() if v > 1):
        hatalar.append(f"talep {no} günlükte {adet} kez var")
    eksik_numaralar = sorted(set(talep_haritasi) - set(numara_sayaci))
    if eksik_numaralar:
        hatalar.append(
            f"günlükte olmayan talepler: {eksik_numaralar[:20]}{' ...' if len(eksik_numaralar) > 20 else ''}"
        )
    bilinmeyen_numaralar = [no for no in numara_sayaci if no not in talep_haritasi]
    if bilinmeyen_numaralar:
        hatalar.append(f"talep dosyasında olmayan numaralar: {bilinmeyen_numaralar[:20]}")

    durum = RezervasyonDurumu(ayarlar)
    eslesen_sayisi = 0
    sirali_gunluk = sorted(
        gecerli_satirlar,
        key=lambda satir: satir.get("sira") if _tamsayi(satir.get("sira")) else 0,
    )
    for satir in sirali_gunluk:
        no = satir.get("no")
        talep = talep_haritasi.get(no) if _tamsayi(no) else None
        if talep is None:
            continue
        isci_no = satir.get("isci")
        if not _tamsayi(isci_no) or not 1 <= isci_no <= ayarlar.isci_sayisi:
            hatalar.append(
                f"sira {satir.get('sira')}: isci {isci_no!r} 1..{ayarlar.isci_sayisi} aralığında değil"
            )
        beklenen_durum, beklenen_kod = durum.uygula(talep)
        if beklenen_durum == RED:
            ayni = satir.get("durum") == RED and satir.get("kod") == beklenen_kod
        else:
            ayni = satir.get("durum") == beklenen_durum and "kod" not in satir
        if ayni:
            eslesen_sayisi += 1
        else:
            hatalar.append(
                f"sira {satir.get('sira')} (talep {talep.no}): günlükte "
                f"{satir.get('durum')}/{satir.get('kod')}, replay {beklenen_durum}/{beklenen_kod}"
            )

    tamam_sayisi = sum(1 for satir in gecerli_satirlar if satir.get("durum") != RED)
    return {
        "gecti": not hatalar,
        "hatalar": hatalar,
        "toplam": len(gunluk),
        "talep_sayisi": len(talepler),
        "eslesen": eslesen_sayisi,
        "tamam": tamam_sayisi,
        "red": len(gecerli_satirlar) - tamam_sayisi,
    }
