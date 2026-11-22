from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass
from typing import Any

from .kurallar import RED, RezervasyonDurumu, istenen_slotlar, statik_denetim
from .model import Ayarlar, Talep

KilitAnahtari = tuple


@dataclass
class CanliSonuc:
    gunluk: list[dict]
    sure_ms: float
    tamam: int
    red: int
    isci_sayisi: int
    hata: str | None = None


def kilit_anahtarlari(talep: Talep) -> list[KilitAnahtari]:
    anahtarlar: set[KilitAnahtari] = {(0, talep.kullanici)}
    anahtarlar.update((1, kaynak, slot) for kaynak, slot in istenen_slotlar(talep))
    return sorted(anahtarlar)


class CanliCalistirici:
    def __init__(self, ayarlar: Ayarlar, talepler: list[Talep]):
        self.ayarlar = ayarlar
        self.talepler = sorted(talepler, key=lambda talep: talep.no)
        self.durum = RezervasyonDurumu(ayarlar)

        self.user_locks = {kullanici_id: threading.Lock() for kullanici_id in ayarlar.kullanicilar}
        self.slot_locks = {slot_anahtari: threading.Lock() for slot_anahtari in self.durum.sahip}
        self.log_lock = threading.Lock()

        self._sira = 0
        self.gunluk: list[dict] = []
        self._kuyruk: queue.Queue[Talep] = queue.Queue()
        for talep in self.talepler:
            self._kuyruk.put(talep)

        self.baslangic: float | None = None
        self.bitis: float | None = None
        self.hata: str | None = None

    @property
    def toplam(self) -> int:
        return len(self.talepler)

    @property
    def islenen(self) -> int:
        return len(self.gunluk)

    def gecen_ms(self) -> float:
        if self.baslangic is None:
            return 0.0
        son_zaman = self.bitis if self.bitis is not None else time.perf_counter()
        return (son_zaman - self.baslangic) * 1000

    def _kilitler(self, anahtarlar: list[KilitAnahtari]) -> list[threading.Lock]:
        return [
            self.user_locks[anahtar[1]] if anahtar[0] == 0 else self.slot_locks[(anahtar[1], anahtar[2])]
            for anahtar in anahtarlar
        ]

    def _gunluge_yaz(self, talep: Talep, isci_no: int, durum: str, kod: str | None) -> None:
        with self.log_lock:
            self._sira += 1
            satir: dict[str, Any] = {"sira": self._sira, "no": talep.no, "isci": isci_no, "durum": durum}
            if durum == RED:
                satir["kod"] = kod
            self.gunluk.append(satir)

    def uygula(self, talep: Talep, isci_no: int) -> None:
        statik_hata_kodu = statik_denetim(self.ayarlar, talep)
        if statik_hata_kodu is not None:
            self._gunluge_yaz(talep, isci_no, RED, statik_hata_kodu)
            return
        kilitler = self._kilitler(kilit_anahtarlari(talep))
        for kilit in kilitler:
            kilit.acquire()
        try:
            durum, kod = self.durum.uygula(talep)
            self._gunluge_yaz(talep, isci_no, durum, kod)
        finally:
            for kilit in reversed(kilitler):
                kilit.release()

    def _isci(self, isci_no: int) -> None:
        try:
            while True:
                try:
                    talep = self._kuyruk.get_nowait()
                except queue.Empty:
                    return
                time.sleep(talep.islem_ms / 1000)
                self.uygula(talep, isci_no)
        except Exception as exc:
            self.hata = f"işçi {isci_no}: {exc!r}"

    def calistir(self) -> CanliSonuc:
        self.baslangic = time.perf_counter()
        is_parcaciklari = [
            threading.Thread(target=self._isci, args=(isci_no,), name=f"isci-{isci_no}", daemon=True)
            for isci_no in range(1, self.ayarlar.isci_sayisi + 1)
        ]
        for is_parcacigi in is_parcaciklari:
            is_parcacigi.start()
        for is_parcacigi in is_parcaciklari:
            is_parcacigi.join()
        self.bitis = time.perf_counter()
        return self.sonuc()

    def sonuc(self) -> CanliSonuc:
        with self.log_lock:
            gunluk_kopyasi = list(self.gunluk)
        tamam_sayisi = sum(1 for satir in gunluk_kopyasi if satir["durum"] != RED)
        return CanliSonuc(
            gunluk=gunluk_kopyasi,
            sure_ms=self.gecen_ms(),
            tamam=tamam_sayisi,
            red=len(gunluk_kopyasi) - tamam_sayisi,
            isci_sayisi=self.ayarlar.isci_sayisi,
            hata=self.hata,
        )


def canli_calistir(ayarlar: Ayarlar, talepler: list[Talep]) -> CanliSonuc:
    return CanliCalistirici(ayarlar, talepler).calistir()
