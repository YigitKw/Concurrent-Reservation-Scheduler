from __future__ import annotations

import json
import os
import sys
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

KULLANIM = (
    "Kullanım:\n"
    "  python dogrula.py beklenen.jsonl uretilen.jsonl\n"
    "  python dogrula.py --canli baslangic.json talepler.jsonl gunluk.jsonl"
)


def _ayni(beklenen: Any, uretilen: Any, yol: str, hatalar: list[str]) -> None:
    if isinstance(beklenen, dict):
        if not isinstance(uretilen, dict):
            hatalar.append(f"{yol}: nesne bekleniyordu, {type(uretilen).__name__} bulundu")
            return
        for anahtar, deger in beklenen.items():
            if anahtar not in uretilen:
                hatalar.append(f"{yol}.{anahtar}: eksik alan (beklenen {deger!r})")
            else:
                _ayni(deger, uretilen[anahtar], f"{yol}.{anahtar}", hatalar)
        if beklenen.get("durum") == "TAMAM" and "kod" not in beklenen and "kod" in uretilen:
            hatalar.append(f"{yol}.kod: TAMAM satırında bulunmamalı (bulunan {uretilen['kod']!r})")
        return
    if isinstance(beklenen, list):
        if not isinstance(uretilen, list) or len(beklenen) != len(uretilen):
            hatalar.append(f"{yol}: {beklenen!r} beklenirken {uretilen!r}")
            return
        for indeks, (beklenen_oge, uretilen_oge) in enumerate(zip(beklenen, uretilen)):
            _ayni(beklenen_oge, uretilen_oge, f"{yol}[{indeks}]", hatalar)
        return
    if type(beklenen) is not type(uretilen) or beklenen != uretilen:
        hatalar.append(
            f"{yol}: beklenen {beklenen!r} ({type(beklenen).__name__}), "
            f"bulunan {uretilen!r} ({type(uretilen).__name__})"
        )


def satirlari_karsilastir(beklenen: list[Any], uretilen: list[Any]) -> list[str]:
    hatalar: list[str] = []
    if len(beklenen) != len(uretilen):
        hatalar.append(f"satır sayısı: beklenen {len(beklenen)}, bulunan {len(uretilen)}")
    for satir_no, (beklenen_satir, uretilen_satir) in enumerate(zip(beklenen, uretilen), start=1):
        _ayni(beklenen_satir, uretilen_satir, f"satır {satir_no}", hatalar)
    return hatalar


def jsonl_oku(yol: str) -> list[Any]:
    with open(yol, "r", encoding="utf-8-sig") as f:
        return [json.loads(satir) for satir in f if satir.strip()]


def main(argv: list[str]) -> int:
    if argv[:1] == ["--canli"] and len(argv) == 4:
        from rezervasyon.model import GirdiHatasi, ayarlari_metinden_oku, dosya_oku, talepleri_metinden_oku
        from rezervasyon.replay import gunlugu_dogrula

        try:
            ayarlar = ayarlari_metinden_oku(dosya_oku(argv[1]))
            talepler = talepleri_metinden_oku(dosya_oku(argv[2]))
            gunluk = jsonl_oku(argv[3])
        except (OSError, GirdiHatasi, json.JSONDecodeError) as exc:
            print(f"Girdi hatası: {exc}", file=sys.stderr)
            return 2
        rapor = gunlugu_dogrula(ayarlar, talepler, gunluk)
        for hata in rapor["hatalar"]:
            print("  HATA:", hata)
        print(
            f"{'GEÇTİ' if rapor['gecti'] else 'KALDI'}: {rapor['eslesen']}/{rapor['toplam']} satır "
            f"replay ile tutarlı (tamam={rapor['tamam']}, red={rapor['red']})"
        )
        return 0 if rapor["gecti"] else 1

    if len(argv) == 2 and not argv[0].startswith("--"):
        try:
            beklenen, uretilen = jsonl_oku(argv[0]), jsonl_oku(argv[1])
        except (OSError, json.JSONDecodeError) as exc:
            print(f"Girdi hatası: {exc}", file=sys.stderr)
            return 2
        hatalar = satirlari_karsilastir(beklenen, uretilen)
        for hata in hatalar:
            print("  HATA:", hata)
        print(f"{'GEÇTİ' if not hatalar else 'KALDI'}: {len(beklenen)} satır, {len(hatalar)} hata")
        return 0 if not hatalar else 1

    print(KULLANIM, file=sys.stderr)
    return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
