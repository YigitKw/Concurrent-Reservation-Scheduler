from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from typing import Any, Iterable

POLITIKALAR = ("FCFS", "SJF", "ONCELIK", "RR")

PARAMETRE_ALT_SINIR = {
    "isci_sayisi": 1,
    "kuantum_ms": 1,
    "baglam_ms": 0,
    "yaslanma_ms": 1,
}

PARAMETRE_UST_SINIR = {
    "isci_sayisi": 256,
    "kuantum_ms": 10_000_000,
    "baglam_ms": 10_000_000,
    "yaslanma_ms": 10_000_000,
}

MAKSIMUM_SLOT_SAYISI = 10_000


class GirdiHatasi(ValueError):
    pass


def _tamsayi_mi(deger: Any) -> bool:
    return isinstance(deger, int) and not isinstance(deger, bool)


@dataclass(frozen=True)
class Rol:
    ad: str
    oncelik: int
    kota: int


@dataclass(frozen=True)
class Ayarlar:
    politika: str
    isci_sayisi: int
    kuantum_ms: int
    baglam_ms: int
    yaslanma_ms: int
    roller: dict[str, Rol]
    kaynaklar: dict[str, int]
    kullanicilar: dict[str, str]

    def rol(self, kullanici: Any) -> Rol | None:
        rol_adi = self.kullanicilar.get(kullanici) if isinstance(kullanici, str) else None
        return self.roller.get(rol_adi) if rol_adi is not None else None

    def rol_onceligi(self, kullanici: Any) -> int:
        rol = self.rol(kullanici)
        return rol.oncelik if rol else 0

    def kota(self, kullanici: Any) -> int:
        rol = self.rol(kullanici)
        return rol.kota if rol else 0

    def slot_gecerli(self, kaynak: Any, slot: Any) -> bool:
        if not isinstance(kaynak, str) or kaynak not in self.kaynaklar:
            return False
        return _tamsayi_mi(slot) and 1 <= slot <= self.kaynaklar[kaynak]

    def parametreler(self) -> dict[str, Any]:
        return {
            "politika": self.politika,
            "isci_sayisi": self.isci_sayisi,
            "kuantum_ms": self.kuantum_ms,
            "baglam_ms": self.baglam_ms,
            "yaslanma_ms": self.yaslanma_ms,
        }

    def ustune_yaz(self, degerler: dict[str, Any] | None) -> "Ayarlar":
        if not degerler:
            return self
        bilinen = {"politika", *PARAMETRE_ALT_SINIR}
        temiz = {k: v for k, v in degerler.items() if k in bilinen and v is not None}
        yeni = replace(self, **temiz)
        _parametreleri_denetle(yeni.parametreler())
        return yeni


@dataclass(frozen=True)
class Talep:
    no: int
    varis_ms: int
    islem_ms: int
    tur: str
    kullanici: Any
    kaynak: Any = None
    slot: Any = None
    kalemler: Any = None
    ham: dict = field(default_factory=dict, compare=False, repr=False)

    def istek_metni(self) -> str:
        if self.tur == "paket":
            if isinstance(self.kalemler, list):
                parcalar = []
                for kalem in self.kalemler:
                    if isinstance(kalem, dict):
                        parcalar.append(f"{kalem.get('kaynak')}#{kalem.get('slot')}")
                    else:
                        parcalar.append(str(kalem))
                return " + ".join(parcalar) if parcalar else "(boş paket)"
            return "(geçersiz paket)"
        return f"{self.kaynak}#{self.slot}"


def _parametreleri_denetle(parametre_sozlugu: dict[str, Any]) -> None:
    politika = parametre_sozlugu["politika"]
    if politika not in POLITIKALAR:
        raise GirdiHatasi(f"politika {POLITIKALAR} değerlerinden biri olmalı: {politika!r}")
    for parametre_adi, alt_sinir in PARAMETRE_ALT_SINIR.items():
        ust_sinir = PARAMETRE_UST_SINIR[parametre_adi]
        deger = parametre_sozlugu[parametre_adi]
        if not _tamsayi_mi(deger) or not (alt_sinir <= deger <= ust_sinir):
            raise GirdiHatasi(
                f"{parametre_adi} {alt_sinir} ile {ust_sinir} arasında bir tam sayı olmalı: {deger!r}"
            )


def _rolleri_coz(roller_ham: Any) -> dict[str, Rol]:
    if not isinstance(roller_ham, dict):
        raise GirdiHatasi("Başlangıç dosyasındaki 'roller' alanı bir JSON nesnesi olmalı.")
    roller: dict[str, Rol] = {}
    for rol_adi, rol_ozellikleri in roller_ham.items():
        if not isinstance(rol_adi, str) or not rol_adi.strip():
            raise GirdiHatasi("Rol adı boş olmayan bir metin olmalı.")
        if not isinstance(rol_ozellikleri, dict):
            raise GirdiHatasi(f"'{rol_adi}' rolü bir JSON nesnesi olmalı.")
        oncelik = rol_ozellikleri.get("oncelik")
        kota = rol_ozellikleri.get("kota")
        if not _tamsayi_mi(oncelik):
            raise GirdiHatasi(f"'{rol_adi}' rolünün oncelik değeri tam sayı olmalı: {oncelik!r}")
        if not _tamsayi_mi(kota) or kota < 0:
            raise GirdiHatasi(f"'{rol_adi}' rolünün kota değeri 0 veya daha büyük tam sayı olmalı: {kota!r}")
        roller[rol_adi] = Rol(rol_adi, oncelik, kota)
    return roller


def _kaynaklari_coz(kaynaklar_ham: Any) -> dict[str, int]:
    if not isinstance(kaynaklar_ham, list):
        raise GirdiHatasi("Başlangıç dosyasındaki 'kaynaklar' alanı bir JSON dizisi olmalı.")
    kaynaklar: dict[str, int] = {}
    for kaynak_nesnesi in kaynaklar_ham:
        if not isinstance(kaynak_nesnesi, dict):
            raise GirdiHatasi("Her kaynak tanımı bir JSON nesnesi olmalı.")
        kaynak_id = kaynak_nesnesi.get("id")
        slot_sayisi = kaynak_nesnesi.get("slot_sayisi")
        if not isinstance(kaynak_id, str) or not kaynak_id.strip():
            raise GirdiHatasi("Kaynak 'id' alanı boş olmayan bir metin olmalı.")
        if kaynak_id in kaynaklar:
            raise GirdiHatasi(f"Tekrarlı kaynak kimliği: {kaynak_id!r}")
        if not _tamsayi_mi(slot_sayisi) or not (1 <= slot_sayisi <= MAKSIMUM_SLOT_SAYISI):
            raise GirdiHatasi(
                f"'{kaynak_id}' kaynağı için slot_sayisi 1 ile {MAKSIMUM_SLOT_SAYISI} arasında tam sayı olmalı: {slot_sayisi!r}"
            )
        kaynaklar[kaynak_id] = slot_sayisi
    return kaynaklar


def _kullanicilari_coz(kullanicilar_ham: Any) -> dict[str, str]:
    if not isinstance(kullanicilar_ham, list):
        raise GirdiHatasi("Başlangıç dosyasındaki 'kullanicilar' alanı bir JSON dizisi olmalı.")
    kullanicilar: dict[str, str] = {}
    for kullanici_nesnesi in kullanicilar_ham:
        if not isinstance(kullanici_nesnesi, dict):
            raise GirdiHatasi("Her kullanıcı tanımı bir JSON nesnesi olmalı.")
        kullanici_id = kullanici_nesnesi.get("id")
        rol_adi = kullanici_nesnesi.get("rol")
        if not isinstance(kullanici_id, str) or not kullanici_id.strip():
            raise GirdiHatasi("Kullanıcı 'id' alanı boş olmayan bir metin olmalı.")
        if not isinstance(rol_adi, str) or not rol_adi.strip():
            raise GirdiHatasi(f"'{kullanici_id}' kullanıcısının 'rol' alanı boş olmayan bir metin olmalı.")
        if kullanici_id in kullanicilar:
            raise GirdiHatasi(f"Tekrarlı kullanıcı kimliği: {kullanici_id!r}")
        kullanicilar[kullanici_id] = rol_adi
    return kullanicilar


def ayarlari_coz(veri: Any) -> Ayarlar:
    if not isinstance(veri, dict):
        raise GirdiHatasi("Başlangıç dosyası bir JSON nesnesi olmalı.")
    ayarlar = Ayarlar(
        politika=veri.get("politika"),
        isci_sayisi=veri.get("isci_sayisi"),
        kuantum_ms=veri.get("kuantum_ms"),
        baglam_ms=veri.get("baglam_ms"),
        yaslanma_ms=veri.get("yaslanma_ms"),
        roller=_rolleri_coz(veri.get("roller")),
        kaynaklar=_kaynaklari_coz(veri.get("kaynaklar")),
        kullanicilar=_kullanicilari_coz(veri.get("kullanicilar")),
    )
    _parametreleri_denetle(ayarlar.parametreler())
    return ayarlar


def ayarlari_metinden_oku(metin: str) -> Ayarlar:
    try:
        veri = json.loads(metin.lstrip("\ufeff"))
    except json.JSONDecodeError as exc:
        raise GirdiHatasi(f"Başlangıç dosyası geçerli JSON değil: {exc}") from exc
    return ayarlari_coz(veri)


def talepleri_coz(satirlar: Iterable[Any]) -> list[Talep]:
    talepler: list[Talep] = []
    for no, satir_nesnesi in enumerate(satirlar, start=1):
        if not isinstance(satir_nesnesi, dict):
            raise GirdiHatasi(f"{no}. talep bir JSON nesnesi değil.")
        varis_ms, islem_ms = satir_nesnesi.get("varis_ms"), satir_nesnesi.get("islem_ms")
        if not _tamsayi_mi(varis_ms) or varis_ms < 0:
            raise GirdiHatasi(f"{no}. talep: varis_ms 0 veya daha büyük tam sayı olmalı.")
        if not _tamsayi_mi(islem_ms) or islem_ms < 1:
            raise GirdiHatasi(f"{no}. talep: islem_ms 1 veya daha büyük tam sayı olmalı.")
        talepler.append(
            Talep(
                no=no,
                varis_ms=varis_ms,
                islem_ms=islem_ms,
                tur=satir_nesnesi.get("tur"),
                kullanici=satir_nesnesi.get("kullanici"),
                kaynak=satir_nesnesi.get("kaynak"),
                slot=satir_nesnesi.get("slot"),
                kalemler=satir_nesnesi.get("kalemler"),
                ham=satir_nesnesi,
            )
        )
    return talepler


def talepleri_metinden_oku(metin: str) -> list[Talep]:
    nesneler = []
    for satir_no, satir in enumerate(metin.lstrip("\ufeff").splitlines(), start=1):
        if not satir.strip():
            continue
        try:
            nesneler.append(json.loads(satir))
        except json.JSONDecodeError as exc:
            raise GirdiHatasi(f"Talep dosyası {satir_no}. satır geçerli JSON değil: {exc}") from exc
    return talepleri_coz(nesneler)


def dosya_oku(yol: str) -> str:
    with open(yol, "r", encoding="utf-8-sig") as f:
        return f.read()
