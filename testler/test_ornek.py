from __future__ import annotations

import os
import subprocess
import sys
import unittest

import yardimci as y
from dogrula import satirlari_karsilastir
from rezervasyon import cikti
from rezervasyon.model import ayarlari_metinden_oku, dosya_oku, talepleri_metinden_oku
from rezervasyon.simulasyon import simule_et


def ornek(politika: str | None = None):
    ayarlar = ayarlari_metinden_oku(dosya_oku(y.ornek_yolu("baslangic.json")))
    if politika:
        ayarlar = ayarlar.ustune_yaz({"politika": politika})
    talepler = talepleri_metinden_oku(dosya_oku(y.ornek_yolu("talepler.jsonl")))
    return simule_et(ayarlar, talepler)


def durum_kod(satir):
    return satir["kod"] if satir["durum"] == "RED" else "TAMAM"


class OrnekRR(unittest.TestCase):
    def test_beklenen_dosyayla_alan_alan_ayni(self):
        uretilen = ornek().satirlar()
        beklenen = y.jsonl_oku(y.ornek_yolu("beklenen_sonuclar.jsonl"))
        self.assertEqual(satirlari_karsilastir(beklenen, uretilen), [])

    def test_bayt_duzeyinde_ayni(self):
        with open(y.ornek_yolu("beklenen_sonuclar.jsonl"), "r", encoding="utf-8") as f:
            self.assertEqual(cikti.jsonl(ornek().satirlar()), f.read())

    def test_ozet(self):
        self.assertEqual(
            ornek().ozet,
            {
                "toplam_sure_ms": 105,
                "toplam_bekleme_ms": 225,
                "en_uzun_bekleme_ms": 55,
                "baglam_degisimi": 9,
                "tamam": 5,
                "red": 3,
            },
        )

    def test_isci_parcalari_pdf_tablosu(self):
        beklenen = {
            1: [(1, 0, 0, 20), (3, 20, 25, 45), (5, 45, 50, 60), (6, 60, 65, 75), (8, 75, 80, 100)],
            2: [(2, 0, 0, 20), (4, 20, 25, 35), (1, 35, 40, 60), (7, 60, 65, 75), (3, 75, 80, 90), (1, 90, 95, 105)],
        }
        parcalar = ornek().parcalar
        for isci, liste in beklenen.items():
            gercek = [(p["no"], p["baglam_bas"], p["bas"], p["bit"]) for p in parcalar if p["isci"] == isci]
            self.assertEqual(gercek, liste, f"işçi {isci}")

    def test_satirlar_no_sirasinda_ozet_sonda_tamamda_kod_yok(self):
        satirlar = ornek().satirlar()
        self.assertEqual([s["no"] for s in satirlar[:-1]], list(range(1, 9)))
        self.assertEqual(list(satirlar[-1]), ["ozet"])
        for s in satirlar[:-1]:
            self.assertEqual("kod" in s, s["durum"] == "RED")


class DortPolitika(unittest.TestCase):
    TABLO = {
        "FCFS": ({1: "SLOT_DOLU", 3: "TAMAM", 4: "SLOT_DOLU", 5: "TAMAM"}, 195),
        "SJF": ({1: "SLOT_DOLU", 3: "SLOT_DOLU", 4: "TAMAM", 5: "KOTA_DOLU"}, 140),
        "ONCELIK": ({1: "SLOT_DOLU", 3: "TAMAM", 4: "SLOT_DOLU", 5: "TAMAM"}, 210),
        "RR": ({1: "TAMAM", 3: "SLOT_DOLU", 4: "TAMAM", 5: "KOTA_DOLU"}, 225),
    }
    ORTAK = {2: "TAMAM", 6: "KOTA_DOLU", 7: "TAMAM", 8: "TAMAM"}

    def test_tablo(self):
        for politika, (sonuclar, toplam_bekleme) in self.TABLO.items():
            with self.subTest(politika=politika):
                sonuc = ornek(politika)
                gercek = {s["no"]: durum_kod(s) for s in sonuc.sonuclar}
                self.assertEqual({k: gercek[k] for k in sonuclar}, sonuclar)
                self.assertEqual({k: gercek[k] for k in self.ORTAK}, self.ORTAK)
                self.assertEqual(sonuc.ozet["toplam_bekleme_ms"], toplam_bekleme)


class KomutSatiri(unittest.TestCase):
    def _calistir(self, *ek):
        return subprocess.run(
            [sys.executable, "-m", "rezervasyon", y.ornek_yolu("baslangic.json"), y.ornek_yolu("talepler.jsonl"), *ek],
            cwd=y.KOK,
            capture_output=True,
            timeout=60,
        )

    def test_simulasyon_stdout_beklenenle_bayt_ayni(self):
        p = self._calistir()
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
        with open(y.ornek_yolu("beklenen_sonuclar.jsonl"), "rb") as f:
            self.assertEqual(p.stdout, f.read())

    def test_hatali_kullanim(self):
        p = subprocess.run([sys.executable, "-m", "rezervasyon", "tek.json"], cwd=y.KOK, capture_output=True, timeout=60)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(p.stdout, b"")

    @unittest.skipUnless(os.name == "nt", "Windows betiği")
    def test_calistir_bat(self):
        p = subprocess.run(
            ["cmd", "/c", "calistir.bat", y.ornek_yolu("baslangic.json"), y.ornek_yolu("talepler.jsonl")],
            cwd=y.KOK,
            capture_output=True,
            timeout=60,
        )
        with open(y.ornek_yolu("beklenen_sonuclar.jsonl"), "rb") as f:
            self.assertEqual(p.stdout, f.read())


class KendiSenaryolarimiz(unittest.TestCase):
    SENARYOLAR = ("yaslanma_ve_oncelik", "paket_ve_hatalar", "canli_yaris", "yogun_yuk")

    def test_senaryolar_beklenenle_ayni(self):
        for ad in self.SENARYOLAR:
            with self.subTest(senaryo=ad):
                dizin = os.path.join(y.SENARYO_DIZIN, ad)
                ayarlar = ayarlari_metinden_oku(dosya_oku(os.path.join(dizin, "baslangic.json")))
                talepler = talepleri_metinden_oku(dosya_oku(os.path.join(dizin, "talepler.jsonl")))
                uretilen = simule_et(ayarlar, talepler).satirlar()
                beklenen = y.jsonl_oku(os.path.join(dizin, "beklenen_sonuclar.jsonl"))
                self.assertEqual(satirlari_karsilastir(beklenen, uretilen), [])

    def test_paket_ve_hatalar_5_hata_kodunun_tamamini_icerir(self):
        dizin = os.path.join(y.SENARYO_DIZIN, "paket_ve_hatalar")
        beklenen = y.jsonl_oku(os.path.join(dizin, "beklenen_sonuclar.jsonl"))
        kodlar = {s.get("kod") for s in beklenen[:-1] if s.get("durum") == "RED"}
        self.assertEqual(
            kodlar,
            {"BULUNAMADI", "GECERSIZ_PAKET", "SLOT_DOLU", "KOTA_DOLU", "SAHIP_DEGIL"},
        )


if __name__ == "__main__":
    unittest.main()
