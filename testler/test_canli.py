from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
import unittest

import yardimci as y
from rezervasyon.canli import CanliCalistirici, canli_calistir, kilit_anahtarlari
from rezervasyon.replay import gunlugu_dogrula


class KilitTasarimi(unittest.TestCase):
    def test_kilit_anahtarlari_kanonik_sira_ve_iptal(self):
        t_rez = y.talepler(y.rez(0, 1, "u1", "ODA-1", 2))[0]
        t_ipt = y.talepler(y.iptal(0, 1, "u1", "ODA-1", 2))[0]
        self.assertEqual(kilit_anahtarlari(t_rez), [(0, "u1"), (1, "ODA-1", 2)])
        self.assertEqual(kilit_anahtarlari(t_ipt), [(0, "u1"), (1, "ODA-1", 2)])

        p1 = y.talepler(y.paket(0, 1, "u3", ("ODA-1", 2), ("GPU-1", 1), ("LAB-1", 1)))[0]
        p2 = y.talepler(y.paket(0, 1, "u3", ("LAB-1", 1), ("ODA-1", 2), ("GPU-1", 1)))[0]
        beklenen = [(0, "u3"), (1, "GPU-1", 1), (1, "LAB-1", 1), (1, "ODA-1", 2)]
        self.assertEqual(kilit_anahtarlari(p1), beklenen)
        self.assertEqual(kilit_anahtarlari(p2), beklenen)

    def test_farkli_kullanici_ve_slot_birbirini_beklemez(self):
        a = y.ayarlar(isci_sayisi=2)
        t1, t2 = y.talepler(
            y.rez(0, 1, "u1", "ODA-1", 1),
            y.rez(0, 1, "u2", "LAB-1", 1),
        )
        self.assertTrue(set(kilit_anahtarlari(t1)).isdisjoint(set(kilit_anahtarlari(t2))))

        calistirici = CanliCalistirici(a, [t1, t2])
        t1_kilitleri = calistirici._kilitler(kilit_anahtarlari(t1))
        for k in t1_kilitleri:
            k.acquire()
        try:
            bitti = threading.Event()

            def t2_calis():
                calistirici.uygula(t2, isci_no=2)
                bitti.set()

            th = threading.Thread(target=t2_calis)
            th.start()
            self.assertTrue(bitti.wait(timeout=1.0), "Bağımsız talep diğerinin kilidini bekledi!")
            th.join()
        finally:
            for k in reversed(t1_kilitleri):
                k.release()

        self.assertEqual(len(calistirici.gunluk), 1)
        self.assertEqual(calistirici.gunluk[0]["no"], 2)
        self.assertEqual(calistirici.gunluk[0]["durum"], "TAMAM")

    def test_islem_ms_beklemesinde_kilit_tutulmaz(self):
        a = y.ayarlar(isci_sayisi=2)
        t_list = y.talepler(
            y.rez(0, 80, "u1", "ODA-1", 1),
            y.rez(0, 5, "u2", "ODA-1", 1),
        )
        sonuc = canli_calistir(a, t_list)
        rapor = gunlugu_dogrula(a, t_list, sonuc.gunluk)
        self.assertTrue(rapor["gecti"], rapor["hatalar"])
        self.assertEqual(sonuc.gunluk[0]["no"], 2)
        self.assertEqual(sonuc.gunluk[0]["durum"], "TAMAM")
        self.assertEqual(sonuc.gunluk[1]["no"], 1)
        self.assertEqual(sonuc.gunluk[1]["kod"], "SLOT_DOLU")


class ReplayVeStres(unittest.TestCase):
    def test_50_art_arda_calistirma_replay_yuzde_yuz(self):
        a = y.ayarlar(isci_sayisi=4)
        ham_talepler = [
            y.rez(0, 2, "u1", "ODA-1", 1),
            y.rez(0, 2, "u2", "ODA-1", 1),
            y.paket(0, 2, "u3", ("ODA-1", 2), ("LAB-1", 1)),
            y.paket(0, 2, "u4", ("LAB-1", 1), ("ODA-1", 2)),
            y.rez(0, 2, "u2", "LAB-1", 1),
            y.iptal(0, 2, "u1", "ODA-1", 1),
            y.iptal(0, 2, "u2", "ODA-1", 1),
            y.rez(0, 2, "u1", "GPU-1", 1),
            y.rez(0, 2, "u1", "GPU-1", 2),
            y.rez(0, 2, "u1", "GPU-1", 3),
            y.rez(0, 2, "yok", "ODA-1", 3),
            y.paket(0, 2, "u3", ("ODA-1", 3), ("ODA-1", 3)),
        ]
        t_list = y.talepler(*ham_talepler)

        for tur in range(50):
            sonuc = canli_calistir(a, t_list)
            self.assertIsNone(sonuc.hata)
            rapor = gunlugu_dogrula(a, t_list, sonuc.gunluk)
            self.assertTrue(rapor["gecti"], f"Tur {tur + 1} hatası: {rapor['hatalar']}")
            for satir in sonuc.gunluk:
                self.assertIn(satir["isci"], (1, 2, 3, 4))
                self.assertEqual("kod" in satir, satir["durum"] == "RED")

    def test_capraz_paketler_kilitlenme_yok(self):
        a = y.ayarlar(isci_sayisi=6)
        ham = []
        for i in range(24):
            if i % 3 == 0:
                ham.append(y.paket(0, 1, "u3", ("ODA-1", 1), ("LAB-1", 1), ("GPU-1", 1)))
            elif i % 3 == 1:
                ham.append(y.paket(0, 1, "u4", ("GPU-1", 1), ("LAB-1", 1), ("ODA-1", 1)))
            else:
                ham.append(y.iptal(0, 1, "u3" if i % 2 == 0 else "u4", "ODA-1", 1))
        t_list = y.talepler(*ham)

        bitti = threading.Event()
        sonuc_kutusu = []

        def calis():
            sonuc_kutusu.append(canli_calistir(a, t_list))
            bitti.set()

        th = threading.Thread(target=calis, daemon=True)
        th.start()
        self.assertTrue(bitti.wait(timeout=5.0), "Kilitlenme (deadlock) oluştu!")
        th.join()
        rapor = gunlugu_dogrula(a, t_list, sonuc_kutusu[0].gunluk)
        self.assertTrue(rapor["gecti"], rapor["hatalar"])

    def test_bos_girdi(self):
        a = y.ayarlar(isci_sayisi=2)
        sonuc = canli_calistir(a, [])
        self.assertEqual(sonuc.gunluk, [])
        rapor = gunlugu_dogrula(a, [], sonuc.gunluk)
        self.assertTrue(rapor["gecti"])

    def test_replay_bozuk_gunlugu_yakalar(self):
        a = y.ayarlar(isci_sayisi=2)
        t_list = y.talepler(
            y.rez(0, 1, "u1", "ODA-1", 1),
            y.rez(0, 1, "u2", "ODA-1", 1),
        )
        bozuk = [
            {"sira": 1, "no": 1, "isci": 1, "durum": "TAMAM"},
            {"sira": 2, "no": 2, "isci": 2, "durum": "TAMAM"},
        ]
        rapor = gunlugu_dogrula(a, t_list, bozuk)
        self.assertFalse(rapor["gecti"])

        kodlu_tamam = [
            {"sira": 1, "no": 1, "isci": 1, "durum": "TAMAM", "kod": "YOK"},
            {"sira": 2, "no": 2, "isci": 2, "durum": "RED", "kod": "SLOT_DOLU"},
        ]
        self.assertFalse(gunlugu_dogrula(a, t_list, kodlu_tamam)["gecti"])

    def test_replay_tip_karisikligi_ve_bozuk_yapiyi_reddeder(self):
        a = y.ayarlar(isci_sayisi=2)
        t_list = y.talepler(y.rez(0, 1, "u1", "ODA-1", 1))
        for bozuk in (
            [{"sira": 1, "no": True, "isci": 1, "durum": "TAMAM"}],
            [{"sira": 1, "no": [1], "isci": 1, "durum": "TAMAM"}],
            ["metin"],
            [{"sira": 1, "isci": 1, "durum": "TAMAM"}],
        ):
            with self.subTest(bozuk=bozuk):
                rapor = gunlugu_dogrula(a, t_list, bozuk)
                self.assertFalse(rapor["gecti"])
                self.assertTrue(rapor["hatalar"])

    def test_cli_canli_ve_dogrula_py(self):
        p = subprocess.run(
            [sys.executable, "-m", "rezervasyon", y.ornek_yolu("baslangic.json"), y.ornek_yolu("talepler.jsonl"), "--canli"],
            cwd=y.KOK,
            capture_output=True,
            timeout=30,
        )
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
        with tempfile.NamedTemporaryFile("wb", suffix=".jsonl", delete=False) as f:
            f.write(p.stdout)
            gecici = f.name
        try:
            d = subprocess.run(
                [sys.executable, "dogrula.py", "--canli", y.ornek_yolu("baslangic.json"), y.ornek_yolu("talepler.jsonl"), gecici],
                cwd=y.KOK,
                capture_output=True,
                timeout=30,
            )
            self.assertEqual(d.returncode, 0, d.stdout.decode("utf-8", "replace"))
        finally:
            try:
                os.remove(gecici)
            except OSError:
                pass


if __name__ == "__main__":
    unittest.main()
