from __future__ import annotations

import copy
import json
import os
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KOK not in sys.path:
    sys.path.insert(0, KOK)

from rezervasyon.model import ayarlari_coz, talepleri_coz

ORNEK_DIZIN = os.path.join(KOK, "ornekler", "ornek")
SENARYO_DIZIN = os.path.join(KOK, "testler", "senaryolar")

TEMEL_BASLANGIC = {
    "politika": "FCFS",
    "isci_sayisi": 1,
    "kuantum_ms": 20,
    "baglam_ms": 0,
    "yaslanma_ms": 50,
    "roller": {
        "OGRENCI": {"oncelik": 1, "kota": 2},
        "ARASTIRMACI": {"oncelik": 2, "kota": 4},
        "TEKNISYEN": {"oncelik": 3, "kota": 6},
    },
    "kaynaklar": [
        {"id": "ODA-1", "slot_sayisi": 4},
        {"id": "LAB-1", "slot_sayisi": 2},
        {"id": "GPU-1", "slot_sayisi": 3},
    ],
    "kullanicilar": [
        {"id": "u1", "rol": "OGRENCI"},
        {"id": "u2", "rol": "OGRENCI"},
        {"id": "u3", "rol": "ARASTIRMACI"},
        {"id": "u4", "rol": "TEKNISYEN"},
    ],
}


def ayarlar(**degisiklik):
    veri = copy.deepcopy(TEMEL_BASLANGIC)
    veri.update(degisiklik)
    return ayarlari_coz(veri)


def rez(varis, islem, kullanici, kaynak="ODA-1", slot=1, tur="rezervasyon"):
    return {
        "varis_ms": varis,
        "islem_ms": islem,
        "tur": tur,
        "kullanici": kullanici,
        "kaynak": kaynak,
        "slot": slot,
    }


def iptal(varis, islem, kullanici, kaynak="ODA-1", slot=1):
    return rez(varis, islem, kullanici, kaynak, slot, tur="iptal")


def paket(varis, islem, kullanici, *kalemler):
    return {
        "varis_ms": varis,
        "islem_ms": islem,
        "tur": "paket",
        "kullanici": kullanici,
        "kalemler": [{"kaynak": k, "slot": s} for k, s in kalemler],
    }


def talepler(*nesneler):
    return talepleri_coz(list(nesneler))


def ornek_yolu(ad: str) -> str:
    return os.path.join(ORNEK_DIZIN, ad)


def jsonl_oku(yol: str):
    with open(yol, "r", encoding="utf-8") as f:
        return [json.loads(s) for s in f if s.strip()]
