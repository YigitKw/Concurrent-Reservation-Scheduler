from __future__ import annotations

import json
import mimetypes
import os
import sys
import threading
import time
import urllib.parse
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

KOK_DIZIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KOK_DIZIN not in sys.path:
    sys.path.insert(0, KOK_DIZIN)

from rezervasyon import cikti
from rezervasyon.canli import CanliCalistirici
from rezervasyon.kurallar import RED
from rezervasyon.model import (
    POLITIKALAR,
    Ayarlar,
    GirdiHatasi,
    Talep,
    ayarlari_metinden_oku,
    dosya_oku,
    talepleri_metinden_oku,
)
from rezervasyon.replay import gunlugu_dogrula
from rezervasyon.simulasyon import Simulator, an_goruntusu, simule_et

STATIK_DIZIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
MAKSIMUM_ISTEK_BAYTI = 10 * 1024 * 1024

HAZIR_SENARYOLAR: list[dict[str, str]] = [
    {
        "ad": "ornek",
        "baslik": "PDF Örnek Senaryosu (8 talep · RR)",
        "aciklama": "PDF Bölüm 6'daki 8 taleplik referans senaryo (2 işçi, kuantum 20 ms, bağlam 5 ms).",
        "dizin": os.path.join(KOK_DIZIN, "ornekler", "ornek"),
    },
    {
        "ad": "canli_yaris",
        "baslik": "Canlı Mod Yarış Senaryosu (12 talep · 4 işçi)",
        "aciklama": "3'lü paketlerle tekil slot isteklerinin yarıştığı, canlı modda kabul sayısının çalıştırmadan çalıştırmaya değiştiği senaryo.",
        "dizin": os.path.join(KOK_DIZIN, "testler", "senaryolar", "canli_yaris"),
    },
    {
        "ad": "yaslanma_ve_oncelik",
        "baslik": "Yaşlanma ve Öncelik Eşitliği (ONCELIK)",
        "aciklama": "Bekledikçe artan etkin öncelik, eşitlikte varış zamanı kuralı ve tanımsız kullanıcı (öncelik 0) senaryosu.",
        "dizin": os.path.join(KOK_DIZIN, "testler", "senaryolar", "yaslanma_ve_oncelik"),
    },
    {
        "ad": "paket_ve_hatalar",
        "baslik": "Paket ve 5 Hata Kodu (SJF · bağlam 0 ms)",
        "aciklama": "K8'deki 5 hata kodunun tamamını (GECERSIZ_PAKET, BULUNAMADI, SLOT_DOLU, KOTA_DOLU, SAHIP_DEGIL) içeren senaryo.",
        "dizin": os.path.join(KOK_DIZIN, "testler", "senaryolar", "paket_ve_hatalar"),
    },
    {
        "ad": "yogun_yuk",
        "baslik": "Yoğun Yük Senaryosu (25 talep · 3 işçi)",
        "aciklama": "Çok sayıda talep, kaynak ve kullanıcı altında zaman çizelgesi okunabilirliği ve politika farklarını gösteren senaryo.",
        "dizin": os.path.join(KOK_DIZIN, "testler", "senaryolar", "yogun_yuk"),
    },
]


def _girdi_coz(istek: dict[str, Any]) -> tuple[Ayarlar, list[Talep]]:
    if not isinstance(istek, dict):
        raise GirdiHatasi("İstek gövdesi JSON nesnesi olmalı.")
    baslangic_metni = istek.get("baslangic")
    talepler_metni = istek.get("talepler")
    if not isinstance(baslangic_metni, str) or not baslangic_metni.strip():
        raise GirdiHatasi("Başlangıç dosyası metni boş olamaz.")
    if not isinstance(talepler_metni, str):
        raise GirdiHatasi("Talep dosyası metni geçersiz.")
    ayarlar = ayarlari_metinden_oku(baslangic_metni)
    ustune_yaz = istek.get("ustune_yaz")
    if isinstance(ustune_yaz, dict):
        ayarlar = ayarlar.ustune_yaz(ustune_yaz)
    talepler = talepleri_metinden_oku(talepler_metni)
    return ayarlar, talepler


def api_ornekler() -> dict[str, Any]:
    liste = []
    for senaryo in HAZIR_SENARYOLAR:
        if os.path.isdir(senaryo["dizin"]):
            liste.append(
                {
                    "ad": senaryo["ad"],
                    "baslik": senaryo["baslik"],
                    "aciklama": senaryo["aciklama"],
                }
            )
    return {"ornekler": liste}


def api_ornek_detay(ad: str) -> dict[str, Any]:
    hedef = next((senaryo for senaryo in HAZIR_SENARYOLAR if senaryo["ad"] == ad), None)
    if hedef is None or not os.path.isdir(hedef["dizin"]):
        raise KeyError(f"Senaryo bulunamadı: {ad}")
    baslangic = dosya_oku(os.path.join(hedef["dizin"], "baslangic.json"))
    talepler = dosya_oku(os.path.join(hedef["dizin"], "talepler.jsonl"))
    ayarlar = ayarlari_metinden_oku(baslangic)
    talep_listesi = talepleri_metinden_oku(talepler)
    return {
        "ad": hedef["ad"],
        "baslik": hedef["baslik"],
        "aciklama": hedef["aciklama"],
        "baslangic": baslangic,
        "talepler": talepler,
        "parametreler": ayarlar.parametreler(),
        "talep_sayisi": len(talep_listesi),
    }


def api_parametreler(istek: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(istek, dict):
        raise GirdiHatasi("İstek gövdesi JSON nesnesi olmalı.")
    baslangic_metni = istek.get("baslangic")
    if not isinstance(baslangic_metni, str) or not baslangic_metni.strip():
        raise GirdiHatasi("Başlangıç dosyası metni boş olamaz.")
    ayarlar = ayarlari_metinden_oku(baslangic_metni)
    yanit: dict[str, Any] = {
        "parametreler": ayarlar.parametreler(),
        "roller": {k: {"oncelik": r.oncelik, "kota": r.kota} for k, r in ayarlar.roller.items()},
        "kaynaklar": ayarlar.kaynaklar,
        "kullanicilar": ayarlar.kullanicilar,
    }
    if "talepler" in istek and istek["talepler"] is not None:
        talepler_metni = istek["talepler"]
        if not isinstance(talepler_metni, str):
            raise GirdiHatasi("Talep dosyası metni geçersiz.")
        yanit["talep_sayisi"] = len(talepleri_metinden_oku(talepler_metni))
    return yanit


def api_simule(istek: dict[str, Any]) -> dict[str, Any]:
    ayarlar, talepler = _girdi_coz(istek)
    simulator = Simulator(ayarlar, talepler, olay_kaydi=True)
    sonuc = simulator.calistir()
    talep_haritasi = {talep.no: talep for talep in talepler}

    zengin_parcalar = []
    for parca in sonuc.parcalar:
        talep_nesnesi = talep_haritasi[parca["no"]]
        zengin_parcalar.append(
            {
                **parca,
                "kullanici": talep_nesnesi.kullanici,
                "rol": ayarlar.kullanicilar.get(talep_nesnesi.kullanici),
                "tur": talep_nesnesi.tur,
                "istek": talep_nesnesi.istek_metni(),
                "varis_ms": talep_nesnesi.varis_ms,
                "islem_ms": talep_nesnesi.islem_ms,
            }
        )

    talep_tablosu = []
    for sonuc_satiri in sonuc.sonuclar:
        talep_nesnesi = talep_haritasi[sonuc_satiri["no"]]
        satir: dict[str, Any] = {
            "no": sonuc_satiri["no"],
            "varis_ms": talep_nesnesi.varis_ms,
            "islem_ms": talep_nesnesi.islem_ms,
            "tur": talep_nesnesi.tur,
            "kullanici": talep_nesnesi.kullanici,
            "rol": ayarlar.kullanicilar.get(talep_nesnesi.kullanici),
            "istek": talep_nesnesi.istek_metni(),
            "isci": sonuc_satiri["isci"],
            "baslama_ms": sonuc_satiri["baslama_ms"],
            "bitis_ms": sonuc_satiri["bitis_ms"],
            "bekleme_ms": sonuc_satiri["bekleme_ms"],
            "durum": sonuc_satiri["durum"],
        }
        if sonuc_satiri["durum"] == RED:
            satir["kod"] = sonuc_satiri["kod"]
        talep_tablosu.append(satir)

    olay_anlari = [olay["t"] for olay in sonuc.olaylar]
    son_an = sonuc.ozet["toplam_sure_ms"]
    return {
        "parametreler": ayarlar.parametreler(),
        "kaynaklar": ayarlar.kaynaklar,
        "kullanicilar": ayarlar.kullanicilar,
        "roller": {k: {"oncelik": r.oncelik, "kota": r.kota} for k, r in ayarlar.roller.items()},
        "sonuclar": sonuc.sonuclar,
        "ozet": sonuc.ozet,
        "satirlar": sonuc.satirlar(),
        "jsonl_metni": cikti.jsonl(sonuc.satirlar()),
        "parcalar": zengin_parcalar,
        "talep_tablosu": talep_tablosu,
        "olaylar": sonuc.olaylar,
        "olay_anlari": olay_anlari,
        "ilk_goruntu": simulator.goruntu(son_an),
    }


def api_an(istek: dict[str, Any]) -> dict[str, Any]:
    ayarlar, talepler = _girdi_coz(istek)
    zaman_ms = istek.get("t", 0)
    if not isinstance(zaman_ms, int) or isinstance(zaman_ms, bool) or zaman_ms < 0:
        raise GirdiHatasi("t 0 veya daha büyük bir tam sayı olmalı.")
    return an_goruntusu(ayarlar, talepler, zaman_ms)


def api_karsilastir(istek: dict[str, Any]) -> dict[str, Any]:
    ayarlar, talepler = _girdi_coz(istek)
    politika_sonuclari: dict[str, dict[str, Any]] = {}
    no_bazli: dict[str, dict[int, dict[str, Any]]] = {}

    for politika in POLITIKALAR:
        politika_ayarlari = ayarlar.ustune_yaz({"politika": politika})
        sonuc = simule_et(politika_ayarlari, talepler, olay_kaydi=False)
        politika_sonuclari[politika] = {"ozet": sonuc.ozet, "sonuclar": sonuc.sonuclar}
        no_bazli[politika] = {satir["no"]: satir for satir in sonuc.sonuclar}

    karsilastirma_satirlari = []
    degisen_sayisi = 0
    for talep_nesnesi in sorted(talepler, key=lambda x: x.no):
        no = talep_nesnesi.no
        durum_kod_ikilileri = [
            (no_bazli[politika][no]["durum"], no_bazli[politika][no].get("kod"))
            for politika in POLITIKALAR
        ]
        degisti = len(set(durum_kod_ikilileri)) > 1
        if degisti:
            degisen_sayisi += 1
        politika_detaylari = {}
        for politika in POLITIKALAR:
            kayit = no_bazli[politika][no]
            politika_detaylari[politika] = {
                "durum": kayit["durum"],
                "kod": kayit.get("kod"),
                "etiket": kayit["kod"] if kayit["durum"] == RED else "TAMAM",
                "bekleme_ms": kayit["bekleme_ms"],
                "baslama_ms": kayit["baslama_ms"],
                "bitis_ms": kayit["bitis_ms"],
                "isci": kayit["isci"],
            }
        karsilastirma_satirlari.append(
            {
                "no": no,
                "kullanici": talep_nesnesi.kullanici,
                "rol": ayarlar.kullanicilar.get(talep_nesnesi.kullanici),
                "tur": talep_nesnesi.tur,
                "istek": talep_nesnesi.istek_metni(),
                "varis_ms": talep_nesnesi.varis_ms,
                "islem_ms": talep_nesnesi.islem_ms,
                "degisti": degisti,
                "politikalar": politika_detaylari,
            }
        )

    return {
        "parametreler": ayarlar.parametreler(),
        "politikalar": politika_sonuclari,
        "talepler": karsilastirma_satirlari,
        "degisen_sayisi": degisen_sayisi,
    }


class _CanliIs:
    def __init__(self, is_id: str, ayarlar: Ayarlar, talepler: list[Talep]):
        self.id = is_id
        self.ayarlar = ayarlar
        self.talepler = talepler
        self.calistirici = CanliCalistirici(ayarlar, talepler)
        self.bitti = False
        self.dogrulama: dict[str, Any] | None = None
        self.olusturma = time.time()
        self._thread = threading.Thread(target=self._calis, name=f"canli-is-{is_id[:6]}", daemon=True)

    def baslat(self) -> None:
        self._thread.start()

    def bekle(self, timeout: float | None = None) -> None:
        self._thread.join(timeout=timeout)

    def _calis(self) -> None:
        try:
            sonuc = self.calistirici.calistir()
            self.dogrulama = gunlugu_dogrula(self.ayarlar, self.talepler, sonuc.gunluk)
        except Exception as exc:
            if not self.calistirici.hata:
                self.calistirici.hata = f"canlı çalıştırma hatası: {exc!r}"
        finally:
            self.bitti = True

    def durum_sozlugu(self) -> dict[str, Any]:
        calistirici = self.calistirici
        bitti_mi = self.bitti
        temel: dict[str, Any] = {
            "id": self.id,
            "bitti": bitti_mi,
            "islenen": calistirici.islenen,
            "toplam": calistirici.toplam,
            "gecen_ms": round(calistirici.gecen_ms(), 1),
            "isci_sayisi": self.ayarlar.isci_sayisi,
            "hata": calistirici.hata,
        }
        if not bitti_mi:
            return temel

        sonuc = calistirici.sonuc()
        talep_haritasi = {talep.no: talep for talep in self.talepler}
        zengin_gunluk = []
        for gunluk_satiri in sonuc.gunluk:
            talep_nesnesi = talep_haritasi.get(gunluk_satiri["no"])
            satir: dict[str, Any] = {
                "sira": gunluk_satiri["sira"],
                "no": gunluk_satiri["no"],
                "isci": gunluk_satiri["isci"],
                "durum": gunluk_satiri["durum"],
                "kullanici": talep_nesnesi.kullanici if talep_nesnesi else None,
                "tur": talep_nesnesi.tur if talep_nesnesi else None,
                "istek": talep_nesnesi.istek_metni() if talep_nesnesi else "",
                "islem_ms": talep_nesnesi.islem_ms if talep_nesnesi else 0,
            }
            if gunluk_satiri["durum"] == RED:
                satir["kod"] = gunluk_satiri["kod"]
            zengin_gunluk.append(satir)

        temel.update(
            {
                "tamam": sonuc.tamam,
                "red": sonuc.red,
                "ham_gunluk": sonuc.gunluk,
                "gunluk": zengin_gunluk,
                "jsonl_metni": cikti.jsonl(sonuc.gunluk),
                "dogrulama": self.dogrulama,
            }
        )
        return temel


_CANLI_ISLER: dict[str, _CanliIs] = {}
_CANLI_KILIT = threading.Lock()


def api_canli_baslat(istek: dict[str, Any]) -> dict[str, Any]:
    ayarlar, talepler = _girdi_coz(istek)
    is_id = uuid.uuid4().hex[:12]
    is_nesnesi = _CanliIs(is_id, ayarlar, talepler)
    with _CANLI_KILIT:
        if len(_CANLI_ISLER) > 64:
            eski_isler = sorted(_CANLI_ISLER.values(), key=lambda x: x.olusturma)[:32]
            for eski_is in eski_isler:
                if eski_is.bitti:
                    _CANLI_ISLER.pop(eski_is.id, None)
        _CANLI_ISLER[is_id] = is_nesnesi
    is_nesnesi.baslat()
    if istek.get("bekle"):
        is_nesnesi.bekle()
    return is_nesnesi.durum_sozlugu()


def api_canli_durum(is_id: str) -> dict[str, Any]:
    with _CANLI_KILIT:
        is_nesnesi = _CANLI_ISLER.get(is_id)
    if is_nesnesi is None:
        raise KeyError(f"Canlı mod işi bulunamadı: {is_id}")
    return is_nesnesi.durum_sozlugu()


class RezervasyonHTTPHandler(BaseHTTPRequestHandler):
    server_version = "RezervasyonSunucusu/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        if os.environ.get("REZ_HTTP_LOG") == "1":
            super().log_message(format, *args)

    def _json_gonder(self, veri: Any, durum: int = HTTPStatus.OK) -> None:
        govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self.send_response(durum)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(govde)

    def _json_oku(self) -> dict[str, Any]:
        ham_uzunluk = self.headers.get("Content-Length")
        if ham_uzunluk is None or not ham_uzunluk.strip():
            uzunluk = 0
        else:
            try:
                uzunluk = int(ham_uzunluk.strip())
            except ValueError as exc:
                raise GirdiHatasi("Geçersiz Content-Length başlığı.") from exc
        if uzunluk < 0 or uzunluk > MAKSIMUM_ISTEK_BAYTI:
            raise GirdiHatasi(
                f"İstek gövdesi boyutu 0 ile {MAKSIMUM_ISTEK_BAYTI} bayt arasında olmalı."
            )
        ham = self.rfile.read(uzunluk) if uzunluk > 0 else b"{}"
        try:
            veri = json.loads(ham.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise GirdiHatasi(f"Geçersiz JSON isteği: {exc}") from exc
        if not isinstance(veri, dict):
            raise GirdiHatasi("JSON gövdesi bir nesne olmalı.")
        return veri

    def _statik_gonder(self, goreli_yol: str) -> None:
        statik_kok = os.path.abspath(STATIK_DIZIN)
        temiz_yol = os.path.normpath(goreli_yol.lstrip("/"))
        tam_yol = os.path.abspath(os.path.join(statik_kok, temiz_yol))
        if os.path.commonpath([tam_yol, statik_kok]) != statik_kok or not os.path.isfile(tam_yol):
            self._json_gonder({"hata": "Dosya bulunamadı."}, HTTPStatus.NOT_FOUND)
            return
        tahmin, _ = mimetypes.guess_type(tam_yol)
        icerik_tipi = tahmin or "application/octet-stream"
        if icerik_tipi.startswith(("text/", "application/javascript", "application/json")):
            icerik_tipi += "; charset=utf-8"
        with open(tam_yol, "rb") as f:
            veri = f.read()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", icerik_tipi)
        self.send_header("Content-Length", str(len(veri)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(veri)

    def do_GET(self) -> None:
        ayrik = urllib.parse.urlsplit(self.path)
        yol = ayrik.path
        sorgu = urllib.parse.parse_qs(ayrik.query)
        try:
            if yol == "/api/ornekler":
                self._json_gonder(api_ornekler())
            elif yol.startswith("/api/ornek/"):
                ad = urllib.parse.unquote(yol[len("/api/ornek/"):])
                self._json_gonder(api_ornek_detay(ad))
            elif yol == "/api/canli/durum":
                is_id = (sorgu.get("id") or [""])[0]
                self._json_gonder(api_canli_durum(is_id))
            elif yol in ("/", "/index.html"):
                self._statik_gonder("index.html")
            else:
                self._statik_gonder(yol)
        except KeyError as exc:
            self._json_gonder({"hata": str(exc)}, HTTPStatus.NOT_FOUND)
        except GirdiHatasi as exc:
            self._json_gonder({"hata": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._json_gonder({"hata": f"Sunucu hatası: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_POST(self) -> None:
        yol = urllib.parse.urlsplit(self.path).path
        try:
            istek = self._json_oku()
            if yol == "/api/parametreler":
                self._json_gonder(api_parametreler(istek))
            elif yol == "/api/simule":
                self._json_gonder(api_simule(istek))
            elif yol == "/api/an":
                self._json_gonder(api_an(istek))
            elif yol == "/api/karsilastir":
                self._json_gonder(api_karsilastir(istek))
            elif yol == "/api/canli/baslat":
                self._json_gonder(api_canli_baslat(istek))
            else:
                self._json_gonder({"hata": f"Bilinmeyen uç: {yol}"}, HTTPStatus.NOT_FOUND)
        except GirdiHatasi as exc:
            self._json_gonder({"hata": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._json_gonder({"hata": f"Sunucu hatası: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)


def sunucu_olustur(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), RezervasyonHTTPHandler)


def main(argv: list[str] | None = None) -> int:
    argumanlar = list(sys.argv[1:] if argv is None else argv)
    port = int(argumanlar[0]) if argumanlar else int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "127.0.0.1")
    httpd = sunucu_olustur(host, port)
    gercek_port = httpd.server_address[1]
    print(f"Kayıt Haftası Rezervasyon Sunucusu çalışıyor: http://{host}:{gercek_port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu kapatılıyor...")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
