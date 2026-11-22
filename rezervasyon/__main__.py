from __future__ import annotations

import sys

from . import cikti
from .model import GirdiHatasi, ayarlari_metinden_oku, dosya_oku, talepleri_metinden_oku

KULLANIM = "Kullanım: calistir <baslangic.json> <talepler.jsonl> [--canli]"


def main(argv: list[str] | None = None) -> int:
    argumanlar = list(sys.argv[1:] if argv is None else argv)
    canli_mod = "--canli" in argumanlar
    konumsal_dosyalar = [arguman for arguman in argumanlar if arguman != "--canli"]
    if len(konumsal_dosyalar) != 2 or any(arguman.startswith("--") for arguman in konumsal_dosyalar):
        print(KULLANIM, file=sys.stderr)
        return 2

    try:
        ayarlar = ayarlari_metinden_oku(dosya_oku(konumsal_dosyalar[0]))
        talepler = talepleri_metinden_oku(dosya_oku(konumsal_dosyalar[1]))
    except OSError as exc:
        print(f"Dosya okunamadı: {exc}", file=sys.stderr)
        return 2
    except GirdiHatasi as exc:
        print(f"Girdi hatası: {exc}", file=sys.stderr)
        return 2

    if canli_mod:
        from .canli import canli_calistir

        sonuc = canli_calistir(ayarlar, talepler)
        cikti.yaz(sys.stdout.buffer, sonuc.gunluk)
    else:
        from .simulasyon import simule_et

        cikti.yaz(sys.stdout.buffer, simule_et(ayarlar, talepler).satirlar())
    return 0


if __name__ == "__main__":
    sys.exit(main())
