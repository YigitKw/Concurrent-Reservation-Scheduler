from __future__ import annotations

import copy
import unittest

import yardimci as y
from rezervasyon import cikti
from rezervasyon.model import GirdiHatasi, ayarlari_coz, ayarlari_metinden_oku, talepleri_metinden_oku
from rezervasyon.simulasyon import an_goruntusu, simule_et


def calistir(talepler, **ayar):
    return simule_et(y.ayarlar(**ayar), y.talepler(*talepler))


def satir(sonuc, no):
    return sonuc.sonuclar[no - 1]


class Temel(unittest.TestCase):
    def test_bos_girdi_yalnizca_sifir_ozet(self):
        sonuc = calistir([])
        self.assertEqual(
            cikti.jsonl(sonuc.satirlar()),
            '{"ozet":{"toplam_sure_ms":0,"toplam_bekleme_ms":0,"en_uzun_bekleme_ms":0,'
            '"baglam_degisimi":0,"tamam":0,"red":0}}\n',
        )

    def test_dosya_varisa_gore_sirali_olmak_zorunda_degil(self):
        s = calistir([y.rez(30, 10, "u1"), y.rez(0, 10, "u2")])
        self.assertEqual((satir(s, 2)["baslama_ms"], satir(s, 2)["durum"]), (0, "TAMAM"))
        self.assertEqual((satir(s, 1)["baslama_ms"], satir(s, 1)["kod"]), (30, "SLOT_DOLU"))

    def test_belirleyici(self):
        talepler = [y.rez(i % 7, 5 + i % 13, f"u{1 + i % 4}", "ODA-1", 1 + i % 4) for i in range(60)]
        for politika in ("FCFS", "SJF", "ONCELIK", "RR"):
            a = calistir(talepler, politika=politika, isci_sayisi=3, baglam_ms=2).satirlar()
            b = calistir(talepler, politika=politika, isci_sayisi=3, baglam_ms=2).satirlar()
            self.assertEqual(a, b)

    def test_parametre_denetimi(self):
        a = y.ayarlar()
        for hatali in (
            {"isci_sayisi": 0},
            {"isci_sayisi": 257},
            {"isci_sayisi": True},
            {"kuantum_ms": 0},
            {"kuantum_ms": 10_000_001},
            {"yaslanma_ms": 0},
            {"yaslanma_ms": 10_000_001},
            {"baglam_ms": -1},
            {"baglam_ms": 10_000_001},
            {"politika": "LIFO"},
            {"isci_sayisi": 1.5},
        ):
            with self.subTest(hatali=hatali), self.assertRaises(GirdiHatasi):
                a.ustune_yaz(hatali)
        self.assertEqual(a.ustune_yaz({"baglam_ms": 0}).baglam_ms, 0)
        self.assertEqual(a.ustune_yaz({"isci_sayisi": 256}).isci_sayisi, 256)

    def test_baslangic_yapisal_ve_sinir_denetimi(self):
        hatali_yapilar = [
            {"roller": []},
            {"roller": {"": {"oncelik": 1, "kota": 1}}},
            {"roller": {"R": {"oncelik": True, "kota": 1}}},
            {"roller": {"R": {"oncelik": 1, "kota": -1}}},
            {"kaynaklar": {}},
            {"kaynaklar": [{"id": "ODA-1", "slot_sayisi": 0}]},
            {"kaynaklar": [{"id": "ODA-1", "slot_sayisi": 10_001}]},
            {"kaynaklar": [{"id": "ODA-1", "slot_sayisi": 1}, {"id": "ODA-1", "slot_sayisi": 2}]},
            {"kullanicilar": {}},
            {"kullanicilar": [{"id": "", "rol": "OGRENCI"}]},
            {"kullanicilar": [{"id": "u1", "rol": 123}]},
            {"kullanicilar": [{"id": "u1", "rol": "OGRENCI"}, {"id": "u1", "rol": "OGRENCI"}]},
        ]
        for degisiklik in hatali_yapilar:
            with self.subTest(degisiklik=degisiklik), self.assertRaises(GirdiHatasi):
                veri = copy.deepcopy(y.TEMEL_BASLANGIC)
                veri.update(degisiklik)
                ayarlari_coz(veri)

        for metin in ("{bozuk", "[1, 2]"):
            with self.subTest(metin=metin), self.assertRaises(GirdiHatasi):
                ayarlari_metinden_oku(metin)

        for satir_metni in ("[1]", '{"varis_ms": true, "islem_ms": 5}', '{"varis_ms": 0, "islem_ms": 0}'):
            with self.subTest(satir_metni=satir_metni), self.assertRaises(GirdiHatasi):
                talepleri_metinden_oku(satir_metni)


class SonuclanmaAni(unittest.TestCase):
    def test_tanimsiz_kullanici_islem_bitince_sonuclanir(self):
        s = calistir([y.rez(0, 30, "yok"), y.rez(0, 10, "u1")], baglam_ms=5)
        self.assertEqual(
            satir(s, 1),
            {"no": 1, "isci": 1, "baslama_ms": 0, "bitis_ms": 30, "bekleme_ms": 0, "durum": "RED", "kod": "BULUNAMADI"},
        )
        self.assertEqual((satir(s, 2)["baslama_ms"], satir(s, 2)["bitis_ms"]), (35, 45))

    def test_tanimsiz_kullanici_oncelik_sifir(self):
        s = calistir([y.rez(0, 30, "yok"), y.rez(0, 10, "u1")], politika="ONCELIK", baglam_ms=5)
        self.assertEqual((satir(s, 2)["baslama_ms"], satir(s, 2)["bitis_ms"]), (0, 10))
        self.assertEqual((satir(s, 1)["baslama_ms"], satir(s, 1)["bitis_ms"]), (15, 45))

    def test_gecersiz_paket_islem_bitince_sonuclanir(self):
        s = calistir([y.paket(5, 25, "u3", ("ODA-1", 1), ("ODA-1", 1))])
        self.assertEqual((satir(s, 1)["bitis_ms"], satir(s, 1)["kod"]), (30, "GECERSIZ_PAKET"))

    def test_ayni_anda_bitenler_no_sirasiyla(self):
        s = calistir([y.rez(0, 10, "u1"), y.rez(0, 10, "u4")], politika="ONCELIK", isci_sayisi=2)
        self.assertEqual((satir(s, 1)["isci"], satir(s, 1)["durum"]), (2, "TAMAM"))
        self.assertEqual((satir(s, 2)["isci"], satir(s, 2)["kod"]), (1, "SLOT_DOLU"))


class BaglamDegisimi(unittest.TestCase):
    def test_ilk_talep_ve_ayni_talebin_devami_baglamsiz(self):
        s = calistir([y.rez(0, 50, "u1")], politika="RR", baglam_ms=5)
        self.assertEqual(
            [(p["baglam_bas"], p["bas"], p["bit"]) for p in s.parcalar],
            [(0, 0, 20), (20, 20, 40), (40, 40, 50)],
        )
        self.assertEqual(s.ozet["baglam_degisimi"], 0)
        self.assertEqual((satir(s, 1)["baslama_ms"], satir(s, 1)["bekleme_ms"]), (0, 0))

    def test_baslama_ilk_baglamin_bittigi_an_bekleme_baglami_kapsar(self):
        s = calistir([y.rez(0, 10, "u1"), y.rez(0, 10, "u2", "ODA-1", 2)], baglam_ms=7)
        self.assertEqual(satir(s, 2)["baslama_ms"], 17)
        self.assertEqual(satir(s, 2)["bekleme_ms"], 27 - 0 - 10)

    def test_bosta_kalan_isci_farkli_talepte_baglam_yapar(self):
        s = calistir([y.rez(0, 10, "u1"), y.rez(100, 10, "u2", "ODA-1", 2)], baglam_ms=5, isci_sayisi=2)
        self.assertEqual(
            satir(s, 2),
            {"no": 2, "isci": 1, "baslama_ms": 105, "bitis_ms": 115, "bekleme_ms": 5, "durum": "TAMAM"},
        )
        self.assertEqual(s.ozet["baglam_degisimi"], 1)

    def test_baglam_sifirken_kutu_genisligi_sifir(self):
        s = calistir([y.rez(0, 10, "u1"), y.rez(0, 10, "u2", "ODA-1", 2)], baglam_ms=0)
        self.assertTrue(all(p["baglam_bas"] == p["bas"] for p in s.parcalar))


class OlaySirasiK2(unittest.TestCase):
    def test_varis_ayrilandan_once_kuyruga_girer(self):
        s = calistir([y.rez(0, 40, "u1"), y.rez(20, 10, "u2", "ODA-1", 2)], politika="RR", baglam_ms=5)
        self.assertEqual((satir(s, 2)["baslama_ms"], satir(s, 2)["bitis_ms"]), (25, 35))
        self.assertEqual((satir(s, 1)["bitis_ms"], satir(s, 1)["bekleme_ms"]), (60, 20))
        self.assertEqual(s.ozet["baglam_degisimi"], 2)

    def test_ayrilanlar_no_sirasiyla_sona(self):
        s = calistir(
            [y.rez(0, 20, "u1"), y.rez(0, 20, "u2", "ODA-1", 2), y.rez(10, 5, "u3", "ODA-1", 3)],
            politika="RR",
            kuantum_ms=10,
            isci_sayisi=2,
        )
        self.assertEqual(
            [(r["no"], r["isci"], r["bitis_ms"]) for r in s.sonuclar],
            [(1, 2, 20), (2, 1, 25), (3, 1, 15)],
        )

    def test_kalan_kuantumdan_kisaysa_kalan_kadar(self):
        s = calistir([y.rez(0, 25, "u1")], politika="RR", kuantum_ms=20)
        self.assertEqual([p["bit"] - p["bas"] for p in s.parcalar], [20, 5])

    def test_k2_dort_adim_ayni_anda_ve_ters_isci_no_sirasi(self):
        s = calistir(
            [
                y.rez(0, 15, "u1", "ODA-1", 1),
                y.rez(0, 35, "u2", "ODA-1", 2),
                y.rez(15, 25, "u3", "ODA-1", 3),
                y.iptal(18, 12, "u1", "ODA-1", 1),
                y.rez(30, 10, "u4", "ODA-1", 1),
            ],
            politika="RR",
            isci_sayisi=3,
            kuantum_ms=10,
            baglam_ms=5,
        )
        self.assertEqual(satir(s, 4)["durum"], "TAMAM")
        self.assertEqual((satir(s, 5)["isci"], satir(s, 5)["baslama_ms"], satir(s, 5)["durum"]), (1, 35, "TAMAM"))
        self.assertEqual((satir(s, 2)["isci"], satir(s, 2)["baslama_ms"], satir(s, 2)["bitis_ms"]), (2, 0, 35))
        self.assertEqual((satir(s, 3)["isci"], satir(s, 3)["bitis_ms"]), (1, 55))
        self.assertEqual(s.ozet["baglam_degisimi"], 4)

    def test_dogrula_tamam_satirinda_kod_alanini_reddeder(self):
        from dogrula import satirlari_karsilastir

        hatalar = satirlari_karsilastir(
            [{"no": 1, "durum": "TAMAM"}],
            [{"no": 1, "durum": "TAMAM", "kod": "YOK"}],
        )
        self.assertTrue(hatalar)


class Politikalar(unittest.TestCase):
    def test_fcfs_esitlikte_no(self):
        s = calistir([y.rez(5, 30, "u1"), y.rez(5, 10, "u2", "ODA-1", 2), y.rez(0, 1, "u3", "ODA-1", 3)])
        self.assertEqual([r["baslama_ms"] for r in s.sonuclar], [5, 35, 0])

    def test_sjf_esitlikte_varis_sonra_no(self):
        s = calistir(
            [
                y.rez(0, 50, "u4", "GPU-1", 1),
                y.rez(20, 10, "u1"),
                y.rez(10, 10, "u2", "ODA-1", 2),
                y.rez(10, 10, "u3", "ODA-1", 3),
                y.rez(5, 30, "u3", "ODA-1", 4),
            ],
            politika="SJF",
        )
        self.assertEqual([r["no"] for r in sorted(s.sonuclar, key=lambda r: r["baslama_ms"])], [1, 3, 4, 2, 5])

    def test_yaslanma_pdf_ornegi(self):
        talepler = [y.rez(0, 120, "u4", "GPU-1", 1), y.rez(0, 10, "u1"), y.rez(120, 10, "u4", "GPU-1", 2)]
        s = calistir(talepler, politika="ONCELIK", yaslanma_ms=50)
        self.assertEqual((satir(s, 2)["baslama_ms"], satir(s, 3)["baslama_ms"]), (120, 130))
        s = calistir(talepler, politika="ONCELIK", yaslanma_ms=100)
        self.assertEqual((satir(s, 3)["baslama_ms"], satir(s, 2)["baslama_ms"]), (120, 130))

    def test_oncelik_yaslanma_sinir_degerleri_ve_uclu_esitlik(self):
        talepler = [
            y.rez(0, 100, "u4", "GPU-1", 1),
            y.rez(1, 10, "u1", "ODA-1", 1),
            y.rez(0, 10, "u1", "ODA-1", 2),
            y.rez(100, 10, "u4", "ODA-1", 3),
            y.rez(0, 10, "u2", "ODA-1", 4),
        ]
        s = calistir(talepler, politika="ONCELIK", yaslanma_ms=50)
        self.assertEqual(
            [(r["no"], r["baslama_ms"]) for r in sorted(s.sonuclar, key=lambda r: r["baslama_ms"])],
            [(1, 0), (3, 100), (5, 110), (2, 120), (4, 130)],
        )


class AnGoruntusu(unittest.TestCase):
    def setUp(self):
        from rezervasyon.model import dosya_oku

        self.a = ayarlari_metinden_oku(dosya_oku(y.ornek_yolu("baslangic.json")))
        self.t = talepleri_metinden_oku(dosya_oku(y.ornek_yolu("talepler.jsonl")))

    def test_baglam_asamasi_ve_kuyruk(self):
        g = an_goruntusu(self.a, self.t, 22)
        self.assertEqual(g["olay_t"], 20)
        self.assertEqual([(i["isci"], i["asama"], i["no"]) for i in g["isciler"]], [(1, "baglam", 3), (2, "baglam", 4)])
        self.assertEqual([k["no"] for k in g["kuyruk"]], [1])
        self.assertEqual(g["sahiplik"]["ODA-1"][0], "u2")

    def test_calisma_asamasi_ve_kalan(self):
        g = an_goruntusu(self.a, self.t, 30)
        isci1 = g["isciler"][0]
        self.assertEqual((isci1["asama"], isci1["no"], isci1["kalan_ms"]), ("calisma", 3, 25))

    def test_son_an(self):
        g = an_goruntusu(self.a, self.t, 105)
        self.assertEqual(g["sonuclanan"], 8)
        self.assertTrue(all(i["asama"] == "bos" for i in g["isciler"]))
        self.assertEqual(g["sahiplik"]["ODA-1"][0], "u1")
        self.assertEqual(g["sahiplik"]["LAB-1"], ["u2", "u4"])

    def test_oncelik_etkin_oncelik_dokumu(self):
        a = self.a.ustune_yaz({"politika": "ONCELIK"})
        g = an_goruntusu(a, self.t, 50)
        for k in g["kuyruk"]:
            self.assertEqual(k["etkin_oncelik"], k["rol_onceligi"] + (50 - k["varis_ms"]) // 50)
        anahtarlar = [(-k["etkin_oncelik"], k["varis_ms"], k["no"]) for k in g["kuyruk"]]
        self.assertEqual(anahtarlar, sorted(anahtarlar))


if __name__ == "__main__":
    unittest.main()
