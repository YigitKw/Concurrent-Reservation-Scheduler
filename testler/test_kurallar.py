from __future__ import annotations

import unittest

import yardimci as y
from rezervasyon.kurallar import RezervasyonDurumu, statik_denetim


class Kurallar(unittest.TestCase):
    def setUp(self):
        self.a = y.ayarlar()
        self.d = RezervasyonDurumu(self.a)

    def uygula(self, nesne):
        talep = y.talepler(nesne)[0]
        durum, kod = self.d.uygula(talep)
        return kod or durum

    def test_rezervasyon_tamam_ve_sahiplik(self):
        self.assertEqual(self.uygula(y.rez(0, 1, "u1", "LAB-1", 2)), "TAMAM")
        self.assertEqual(self.d.sahip[("LAB-1", 2)], "u1")
        self.assertEqual(self.d.adet["u1"], 1)

    def test_bulunamadi_durumlari(self):
        for nesne in (
            y.rez(0, 1, "yok"),
            y.rez(0, 1, "u1", "YOK-1", 1),
            y.rez(0, 1, "u1", "ODA-1", 0),
            y.rez(0, 1, "u1", "LAB-1", 3),
            y.rez(0, 1, "u1", "ODA-1", "1"),
            y.rez(0, 1, "u1", "ODA-1", True),
        ):
            with self.subTest(nesne=nesne):
                self.assertEqual(self.uygula(nesne), "BULUNAMADI")
        self.assertEqual(self.d.adet["u1"], 0)

    def test_slot_dolu_kota_doludan_once(self):
        self.uygula(y.rez(0, 1, "u1", "ODA-1", 1))
        self.uygula(y.rez(0, 1, "u2", "ODA-1", 2))
        self.uygula(y.rez(0, 1, "u2", "ODA-1", 3))
        self.assertEqual(self.uygula(y.rez(0, 1, "u2", "ODA-1", 1)), "SLOT_DOLU")
        self.assertEqual(self.uygula(y.rez(0, 1, "u2", "ODA-1", 4)), "KOTA_DOLU")

    def test_kendi_slotunu_yeniden_isteme_slot_dolu(self):
        self.uygula(y.rez(0, 1, "u3", "GPU-1", 1))
        self.assertEqual(self.uygula(y.rez(0, 1, "u3", "GPU-1", 1)), "SLOT_DOLU")
        self.assertEqual(self.d.adet["u3"], 1)

    def test_tanimsiz_rol_kota_sifir(self):
        a = y.ayarlar(kullanicilar=[{"id": "x", "rol": "MISAFIR"}])
        d = RezervasyonDurumu(a)
        self.assertEqual(d.uygula(y.talepler(y.rez(0, 1, "x"))[0]), ("RED", "KOTA_DOLU"))
        self.assertEqual(a.rol_onceligi("x"), 0)
        self.assertEqual(a.rol_onceligi("tanimsiz"), 0)

    def test_paket_kalem_sayisi_ve_yapi_hatalari(self):
        self.assertEqual(self.uygula(y.paket(0, 1, "u3", ("ODA-1", 1))), "GECERSIZ_PAKET")
        dort = y.paket(0, 1, "u4", ("ODA-1", 1), ("ODA-1", 2), ("ODA-1", 3), ("ODA-1", 4))
        self.assertEqual(self.uygula(dort), "GECERSIZ_PAKET")
        bos = {"varis_ms": 0, "islem_ms": 1, "tur": "paket", "kullanici": "u3", "kalemler": []}
        self.assertEqual(self.uygula(bos), "GECERSIZ_PAKET")
        eksik = {"varis_ms": 0, "islem_ms": 1, "tur": "paket", "kullanici": "u3"}
        self.assertEqual(self.uygula(eksik), "GECERSIZ_PAKET")
        slottan_eksik = {
            "varis_ms": 0,
            "islem_ms": 1,
            "tur": "paket",
            "kullanici": "u3",
            "kalemler": [{"kaynak": "ODA-1"}, {"kaynak": "LAB-1", "slot": 1}],
        }
        self.assertEqual(self.uygula(slottan_eksik), "GECERSIZ_PAKET")
        gecersiz_oge = {
            "varis_ms": 0,
            "islem_ms": 1,
            "tur": "paket",
            "kullanici": "u3",
            "kalemler": ["metin", {"kaynak": "LAB-1", "slot": 1}],
        }
        self.assertEqual(self.uygula(gecersiz_oge), "GECERSIZ_PAKET")

    def test_paket_ayni_kaynak_slot_tekrari_ve_bool_ayrimi(self):
        tekrar = y.paket(0, 1, "u3", ("ODA-1", 2), ("LAB-1", 1), ("ODA-1", 2))
        self.assertEqual(self.uygula(tekrar), "GECERSIZ_PAKET")
        bool_ile_tamsayi = {
            "varis_ms": 0,
            "islem_ms": 1,
            "tur": "paket",
            "kullanici": "u3",
            "kalemler": [{"kaynak": "ODA-1", "slot": True}, {"kaynak": "ODA-1", "slot": 1}],
        }
        self.assertEqual(self.uygula(bool_ile_tamsayi), "BULUNAMADI")
        self.assertEqual(self.uygula(y.paket(0, 1, "u3", ("ODA-1", 1), ("LAB-1", 1))), "TAMAM")

    def test_gecersiz_paket_bulunamadidan_once(self):
        nesne = y.paket(0, 1, "yok", ("YOK", 9), ("YOK", 9))
        self.assertEqual(self.uygula(nesne), "GECERSIZ_PAKET")
        self.assertEqual(self.uygula(y.paket(0, 1, "yok", ("ODA-1", 1), ("ODA-1", 2))), "BULUNAMADI")
        self.assertEqual(self.uygula(y.paket(0, 1, "u3", ("ODA-1", 1), ("LAB-1", 5))), "BULUNAMADI")

    def test_paket_hep_ya_hic_slot_dolu(self):
        self.uygula(y.rez(0, 1, "u1", "LAB-1", 1))
        self.assertEqual(self.uygula(y.paket(0, 1, "u3", ("ODA-1", 2), ("LAB-1", 1))), "SLOT_DOLU")
        self.assertIsNone(self.d.sahip[("ODA-1", 2)])
        self.assertEqual(self.d.adet["u3"], 0)

    def test_paket_hep_ya_hic_kota(self):
        self.uygula(y.rez(0, 1, "u1", "GPU-1", 3))
        self.assertEqual(self.uygula(y.paket(0, 1, "u1", ("ODA-1", 1), ("ODA-1", 2))), "KOTA_DOLU")
        self.assertIsNone(self.d.sahip[("ODA-1", 1)])
        self.assertEqual(self.d.adet["u1"], 1)

    def test_paket_tamam_hepsini_verir(self):
        sonuc = self.uygula(y.paket(0, 1, "u4", ("ODA-1", 1), ("LAB-1", 2), ("GPU-1", 3)))
        self.assertEqual(sonuc, "TAMAM")
        self.assertEqual(self.d.adet["u4"], 3)
        self.assertEqual(self.d.sahip[("GPU-1", 3)], "u4")

    def test_iptal(self):
        self.assertEqual(self.uygula(y.iptal(0, 1, "yok")), "BULUNAMADI")
        self.assertEqual(self.uygula(y.iptal(0, 1, "u1", "LAB-1", 9)), "BULUNAMADI")
        self.assertEqual(self.uygula(y.iptal(0, 1, "u1")), "SAHIP_DEGIL")
        self.uygula(y.rez(0, 1, "u2"))
        self.assertEqual(self.uygula(y.iptal(0, 1, "u1")), "SAHIP_DEGIL")
        self.assertEqual(self.uygula(y.iptal(0, 1, "u2")), "TAMAM")
        self.assertIsNone(self.d.sahip[("ODA-1", 1)])
        self.assertEqual(self.d.adet["u2"], 0)

    def test_iptal_kotadan_duser(self):
        self.uygula(y.rez(0, 1, "u1", "ODA-1", 1))
        self.uygula(y.rez(0, 1, "u1", "ODA-1", 2))
        self.assertEqual(self.uygula(y.rez(0, 1, "u1", "ODA-1", 3)), "KOTA_DOLU")
        self.uygula(y.iptal(0, 1, "u1", "ODA-1", 1))
        self.assertEqual(self.uygula(y.rez(0, 1, "u1", "ODA-1", 3)), "TAMAM")

    def test_statik_denetim_durumdan_bagimsiz(self):
        t = y.talepler(y.rez(0, 1, "u1", "ODA-1", 1))[0]
        self.assertIsNone(statik_denetim(self.a, t))
        self.uygula(y.rez(0, 1, "u2", "ODA-1", 1))
        self.assertIsNone(statik_denetim(self.a, t))

    def test_tanimsiz_tur_cokmez(self):
        nesne = {"varis_ms": 0, "islem_ms": 1, "tur": "bilinmeyen", "kullanici": "u1"}
        self.assertEqual(self.uygula(nesne), "BULUNAMADI")


if __name__ == "__main__":
    unittest.main()
