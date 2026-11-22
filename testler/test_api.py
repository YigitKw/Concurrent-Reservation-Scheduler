from __future__ import annotations

import ast
import io
import json
import os
import time
import tokenize
import unittest

import yardimci as y
from dogrula import satirlari_karsilastir
from rezervasyon import cikti
from rezervasyon.model import GirdiHatasi, POLITIKALAR, ayarlari_metinden_oku, dosya_oku, talepleri_metinden_oku
from rezervasyon.simulasyon import simule_et
from web.sunucu import (
    MAKSIMUM_ISTEK_BAYTI,
    RezervasyonHTTPHandler,
    api_an,
    api_canli_baslat,
    api_canli_durum,
    api_karsilastir,
    api_ornek_detay,
    api_ornekler,
    api_parametreler,
    api_simule,
)


def yasakli_simge_var_mi(metin: str) -> list[str]:
    bulunanlar = []
    for c in metin:
        kod = ord(c)
        if (
            0x1F000 <= kod <= 0x1FAFF
            or (0x2600 <= kod <= 0x27BF and kod not in (0x2713, 0x2717))
            or 0x2190 <= kod <= 0x21FF
            or 0x2300 <= kod <= 0x23FF
            or 0x25A0 <= kod <= 0x25FF
            or kod in (0x2026, 0xFE0E, 0xFE0F, 0x200D)
        ):
            bulunanlar.append(f"U+{kod:04X}")
    return bulunanlar


class ApiFonksiyonlari(unittest.TestCase):
    def setUp(self):
        self.baslangic = dosya_oku(y.ornek_yolu("baslangic.json"))
        self.talepler = dosya_oku(y.ornek_yolu("talepler.jsonl"))

    def test_ornekler_listesi_ve_detay(self):
        liste = api_ornekler()["ornekler"]
        adlar = [s["ad"] for s in liste]
        self.assertIn("ornek", adlar)
        self.assertIn("canli_yaris", adlar)
        detay = api_ornek_detay("ornek")
        self.assertEqual(detay["talep_sayisi"], 8)
        self.assertEqual(detay["parametreler"]["politika"], "RR")

    def test_parametreler_ve_talep_dogrulama(self):
        yanit = api_parametreler({"baslangic": self.baslangic, "talepler": self.talepler})
        self.assertEqual(yanit["parametreler"]["isci_sayisi"], 2)
        self.assertIn("ODA-1", yanit["kaynaklar"])
        self.assertEqual(yanit["talep_sayisi"], 8)
        with self.assertRaises(GirdiHatasi):
            api_parametreler({"baslangic": self.baslangic, "talepler": '{"varis_ms": -1, "islem_ms": 5}'})

    def test_api_simule_cli_ile_birebir_ayni(self):
        ayarlar = ayarlari_metinden_oku(self.baslangic)
        talepler = talepleri_metinden_oku(self.talepler)
        for pol in POLITIKALAR:
            with self.subTest(politika=pol):
                api_yanit = api_simule({
                    "baslangic": self.baslangic,
                    "talepler": self.talepler,
                    "ustune_yaz": {"politika": pol},
                })
                cli_sonuc = simule_et(ayarlar.ustune_yaz({"politika": pol}), talepler)
                self.assertEqual(satirlari_karsilastir(cli_sonuc.satirlar(), api_yanit["satirlar"]), [])
                self.assertEqual(api_yanit["jsonl_metni"], cikti.jsonl(cli_sonuc.satirlar()))
                for tablo_satiri, beklenen_satir in zip(api_yanit["talep_tablosu"], cli_sonuc.sonuclar):
                    for alan in ("no", "isci", "baslama_ms", "bitis_ms", "bekleme_ms", "durum"):
                        self.assertEqual(tablo_satiri[alan], beklenen_satir[alan])
                    self.assertEqual(tablo_satiri.get("kod"), beklenen_satir.get("kod"))

    def test_api_an_baglam_degisimi_etiketi(self):
        g = api_an({"baslangic": self.baslangic, "talepler": self.talepler, "t": 22})
        self.assertEqual(g["isciler"][0]["asama"], "baglam")
        self.assertEqual(g["isciler"][0]["asama_etiketi"], "Bağlam değişimi")

    def test_api_karsilastir_ornek_ve_durum_kod_ikilisi(self):
        k = api_karsilastir({"baslangic": self.baslangic, "talepler": self.talepler})
        degisenler = [t["no"] for t in k["talepler"] if t["degisti"]]
        self.assertEqual(degisenler, [1, 3, 4, 5])
        self.assertEqual(k["degisen_sayisi"], 4)

        ozel_baslangic = json.dumps({
            "politika": "FCFS",
            "isci_sayisi": 1,
            "kuantum_ms": 20,
            "baglam_ms": 0,
            "yaslanma_ms": 50,
            "roller": {"OGRENCI": {"oncelik": 1, "kota": 1}},
            "kaynaklar": [{"id": "ODA-1", "slot_sayisi": 2}],
            "kullanicilar": [{"id": "u1", "rol": "OGRENCI"}, {"id": "u2", "rol": "OGRENCI"}],
        })
        ozel_talepler = "\n".join([
            json.dumps(y.rez(0, 20, "u1", "ODA-1", 2)),
            json.dumps(y.rez(5, 15, "u2", "ODA-1", 1)),
            json.dumps(y.rez(5, 10, "u1", "ODA-1", 1)),
        ])
        k2 = api_karsilastir({"baslangic": ozel_baslangic, "talepler": ozel_talepler})
        talep3 = k2["talepler"][2]
        self.assertEqual(talep3["politikalar"]["FCFS"]["kod"], "SLOT_DOLU")
        self.assertEqual(talep3["politikalar"]["SJF"]["kod"], "KOTA_DOLU")
        self.assertTrue(talep3["degisti"], "İkisi de RED ama kodları farklı olan talep işaretlenmeli!")

    def test_api_canli_ustune_yaz_ve_replay(self):
        yanit = api_canli_baslat({
            "baslangic": self.baslangic,
            "talepler": self.talepler,
            "ustune_yaz": {"isci_sayisi": 4},
            "bekle": True,
        })
        self.assertTrue(yanit["bitti"])
        self.assertEqual(yanit["isci_sayisi"], 4)
        self.assertTrue(yanit["dogrulama"]["gecti"])
        durum = api_canli_durum(yanit["id"])
        self.assertTrue(durum["bitti"])
        self.assertEqual(len(durum["gunluk"]), 8)


class _BellekSoket:
    def __init__(self, ham_istek: bytes):
        self._girdi = io.BytesIO(ham_istek)
        self.cikti = io.BytesIO()

    def makefile(self, mode: str, *args, **kwargs):
        return self._girdi if "r" in mode else self.cikti

    def sendall(self, veri: bytes) -> None:
        self.cikti.write(veri)


class HttpSunucuTesti(unittest.TestCase):
    def _ham_istek(self, ham: bytes):
        soket = _BellekSoket(ham)
        RezervasyonHTTPHandler(soket, ("127.0.0.1", 12345), None)
        yanit = soket.cikti.getvalue().decode("utf-8", "replace")
        baslik, _, govde_metni = yanit.partition("\r\n\r\n")
        durum_kodu = int(baslik.splitlines()[0].split()[1])
        return durum_kodu, govde_metni

    def _istek(self, yol: str, veri: dict | None = None):
        if veri is None:
            ham = f"GET {yol} HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n".encode("utf-8")
        else:
            govde = json.dumps(veri).encode("utf-8")
            ham = (
                f"POST {yol} HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                f"Content-Type: application/json\r\nContent-Length: {len(govde)}\r\n\r\n"
            ).encode("utf-8") + govde
        kod, govde_metni = self._ham_istek(ham)
        return kod, json.loads(govde_metni)

    def test_http_uctan_uca(self):
        kod, ornekler = self._istek("/api/ornekler")
        self.assertEqual(kod, 200)
        self.assertGreaterEqual(len(ornekler["ornekler"]), 5)

        kod, detay = self._istek("/api/ornek/ornek")
        self.assertEqual(kod, 200)

        kod, sim = self._istek("/api/simule", {
            "baslangic": detay["baslangic"],
            "talepler": detay["talepler"],
        })
        self.assertEqual(kod, 200)
        self.assertEqual(sim["ozet"]["toplam_bekleme_ms"], 225)

        kod, baslat = self._istek("/api/canli/baslat", {
            "baslangic": detay["baslangic"],
            "talepler": detay["talepler"],
            "ustune_yaz": {"isci_sayisi": 3},
        })
        self.assertEqual(kod, 200)
        is_id = baslat["id"]
        for _ in range(50):
            _, durum = self._istek(f"/api/canli/durum?id={is_id}")
            if durum["bitti"]:
                break
            time.sleep(0.02)
        self.assertTrue(durum["bitti"])
        self.assertTrue(durum["dogrulama"]["gecti"])

        kod_hata, _ = self._istek("/api/simule", {"baslangic": "{bozuk", "talepler": ""})
        self.assertEqual(kod_hata, 400)

        kod_sinir, _ = self._istek("/api/simule", {
            "baslangic": detay["baslangic"],
            "talepler": detay["talepler"],
            "ustune_yaz": {"isci_sayisi": 257},
        })
        self.assertEqual(kod_sinir, 400)

        kod_404, _ = self._istek("/api/ornek/olmayan_senaryo")
        self.assertEqual(kod_404, 404)

    def test_http_guvenlik_ve_icerik_uzunlugu_sinirlari(self):
        for hatali_uzunluk in ("abc", "-5", str(MAKSIMUM_ISTEK_BAYTI + 1)):
            ham = (
                f"POST /api/simule HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                f"Content-Length: {hatali_uzunluk}\r\n\r\n"
            ).encode("utf-8")
            kod, _ = self._ham_istek(ham)
            self.assertEqual(kod, 400, f"Content-Length={hatali_uzunluk}")

        for yol in ("/../../rezervasyon/model.py", "/%2e%2e/rezervasyon/model.py"):
            ham = f"GET {yol} HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n".encode("utf-8")
            kod, _ = self._ham_istek(ham)
            self.assertEqual(kod, 404, yol)

    def test_statik_dosyalar_servis_edilir(self):
        for yol in (
            "/",
            "/css/app.css",
            "/js/api.js",
            "/js/durum.js",
            "/js/cizelge.js",
            "/js/gezinme.js",
            "/js/tablo.js",
            "/js/karsilastir.js",
            "/js/canli.js",
        ):
            with self.subTest(yol=yol):
                ham = f"GET {yol} HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n".encode("utf-8")
                kod, govde = self._ham_istek(ham)
                self.assertEqual(kod, 200)
                self.assertGreater(len(govde), 100)


class TemizKodDenetimi(unittest.TestCase):
    def _proje_dosyalari(self, uzantilar: tuple[str, ...]):
        hedefler = []
        kokler = (
            os.path.join(y.KOK, "rezervasyon"),
            os.path.join(y.KOK, "web"),
            os.path.join(y.KOK, "testler"),
            os.path.join(y.KOK, "ornekler"),
        )
        for kok in kokler:
            for dizin, _, dosyalar in os.walk(kok):
                if "__pycache__" in dizin:
                    continue
                for ad in dosyalar:
                    if ad.endswith(uzantilar):
                        hedefler.append(os.path.join(dizin, ad))
        for ad in ("dogrula.py", "calistir.sh", "calistir.bat", "arayuz.sh", "arayuz.bat"):
            tam = os.path.join(y.KOK, ad)
            if os.path.exists(tam) and ad.endswith(uzantilar):
                hedefler.append(tam)
        return sorted(set(hedefler))

    def test_python_dosyalarinda_yorum_ve_docstring_yok(self):
        for yol in self._proje_dosyalari((".py",)):
            with self.subTest(yol=yol):
                with open(yol, "r", encoding="utf-8") as f:
                    icerik = f.read()
                for tok in tokenize.generate_tokens(io.StringIO(icerik).readline):
                    self.assertNotEqual(tok.type, tokenize.COMMENT, f"{yol}:{tok.start[0]} yorum iceriyor")
                agac = ast.parse(icerik, filename=yol)
                for dugum in ast.walk(agac):
                    if isinstance(dugum, ast.Expr) and isinstance(dugum.value, ast.Constant):
                        if isinstance(dugum.value.value, str):
                            self.fail(f"{yol}:{dugum.lineno} docstring iceriyor")

    def test_arayuzde_yorum_emoji_ve_buyuk_harf_donusumu_yok(self):
        uzantilar = (".py", ".html", ".css", ".js", ".sh", ".bat", ".json", ".jsonl")
        for yol in self._proje_dosyalari(uzantilar):
            with self.subTest(yol=yol):
                with open(yol, "r", encoding="utf-8") as f:
                    icerik = f.read()
                self.assertEqual(yasakli_simge_var_mi(icerik), [], f"{yol} yasakli simge/emoji iceriyor")
                if yol.endswith(".html"):
                    self.assertNotIn("<!--", icerik)
                    self.assertNotIn("-->", icerik)
                elif yol.endswith(".css"):
                    self.assertNotIn("/*", icerik)
                    self.assertNotIn("*/", icerik)
                    self.assertNotIn("text-transform", icerik)
                elif yol.endswith(".js"):
                    self.assertNotIn("/*", icerik)
                    self.assertNotIn("*/", icerik)
                    self.assertNotIn("//", icerik)


if __name__ == "__main__":
    unittest.main()
