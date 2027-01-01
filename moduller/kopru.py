# -*- coding: utf-8 -*-
"""Dlax Coin <-> X-Coin köprüsü (iki botta da AYNI dosya kullanılır).

Nasıl çalışır:
  - Her bot küçük bir HTTP sunucusu açar (/kopru/dus, /kopru/iade, /kopru/bakiye).
  - Bir bot satın alma yaparken karşı botun API'sine "bu kişiden şu kadar düş" der.
  - Her istek ortak gizli anahtarla (HMAC-SHA256) imzalanır, sahte istek kabul edilmez.
  - Her işlemin benzersiz bir islem_id'si vardır: aynı istek iki kez uygulanmaz.
  - Bağlantı koparsa otomatik iade denenir; başaramazsa iade kaydedilir ve tekrar denenir.

Ortam değişkenleri (ikisi de tanımlı değilse köprü kapalı kalır, bot normal çalışır):
  KOPRU_ANAHTAR     ortak gizli anahtar (en az 16 karakter, iki botta AYNI)
  KOPRU_DIGER_URL   karşı botun adresi, örn. http://1.2.3.4:8081
  KOPRU_PORT        bu botun köprü portu (boşsa SERVER_PORT, o da yoksa varsayılan; bot-hosting.net SERVER_PORT verir)
  KOPRU_GUNLUK_LIMIT  kişi başı günlük harcama sınırı, bu botun coin'iyle (isteğe bağlı)
  KOPRU_KUR         1 Dlax Coin = kaç X Coin (varsayılan 1.6, iki botta AYNI olmalı)
  KOPRU_VERI        işlem kayıt dosyası (varsayılan kopru_islemler.json)
"""
import os
import json
import time
import hmac
import math
import uuid
import hashlib
import asyncio
from fractions import Fraction

VARSAYILAN_KUR = Fraction("1.6")   # 1 Dlax Coin = 1.6 X Coin
ZAMAN_TOLERANS = 120               # saniye: bundan eski/ileri istekler reddedilir
ISTEK_ZAMAN_ASIMI = 10             # saniye
SAKLAMA_GUN = 30                   # işlem kayıtları bu kadar gün tutulur
MAX_MIKTAR = 100_000_000
X_ZORLUK = 5                       # Dlax botunda X Coin ile alışveriş kaç kat pahalı

KOPRU = None   # bot başlarken Kopru.ortamdan(...) sonucu buraya konur (None = köprü kapalı)


def _bugun():
    return time.strftime("%Y-%m-%d", time.gmtime())


class Kopru:
    def __init__(self, taraf, diger_url, anahtar, bakiye_al, bakiye_degistir,
                 islem_dosyasi="kopru_islemler.json", port=8080, host="0.0.0.0",
                 gunluk_limit=0, kur=VARSAYILAN_KUR):
        """taraf: "dlax" ya da "x" (bu bot hangisi).
        bakiye_al(uid) -> int
        bakiye_degistir(uid, delta) -> yeni bakiye (int); düşüş yetersizse None döner, para ASLA eksiye düşmez."""
        assert taraf in ("dlax", "x")
        self.taraf = taraf
        self.diger_url = diger_url.rstrip("/")
        self.anahtar = anahtar.encode("utf-8")
        self.bakiye_al = bakiye_al
        self.bakiye_degistir = bakiye_degistir
        self.islem_dosyasi = islem_dosyasi
        self.port, self.host = port, host
        self.gunluk_limit = int(gunluk_limit)
        self.kur = Fraction(kur)
        self.ad = "Dlax Coin" if taraf == "dlax" else "X Coin"            # bu botun coin'i
        self.diger_ad = "X Coin" if taraf == "dlax" else "Dlax Coin"      # karşı botun coin'i
        self.kayit = self._yukle()
        self._runner = None
        self._gorev = None
        self._aktif = set()   # çift tıklamayı engeller

    # ------------------------------------------------------------ kur / fiyat
    def diger_fiyat(self, fiyat_yerel):
        """Bu botun coin'iyle yazılan fiyatın karşı botun coin'indeki karşılığı (yukarı yuvarlanır)."""
        if self.taraf == "dlax":
            # X Coin kazanmak daha kolay olduğu için x5. Kur değişmez, karşı botta ayar gerekmez.
            return math.ceil(fiyat_yerel * self.kur) * X_ZORLUK
        return math.ceil(fiyat_yerel / self.kur)          # X -> Dlax

    @classmethod
    def ortamdan(cls, taraf, bakiye_al, bakiye_degistir, varsayilan_port=8080, varsayilan_limit=0):
        anahtar = os.getenv("KOPRU_ANAHTAR", "").strip()
        url = os.getenv("KOPRU_DIGER_URL", "").strip()
        if len(anahtar) < 16 or not url:
            return None
        return cls(taraf, url, anahtar, bakiye_al, bakiye_degistir,
                   islem_dosyasi=os.getenv("KOPRU_VERI", "kopru_islemler.json"),
                   port=int(os.getenv("KOPRU_PORT") or os.getenv("SERVER_PORT") or varsayilan_port),   # bot-hosting.net portu SERVER_PORT ile verir
                   gunluk_limit=int(os.getenv("KOPRU_GUNLUK_LIMIT", varsayilan_limit)),
                   kur=Fraction(os.getenv("KOPRU_KUR", str(VARSAYILAN_KUR))))

    # ------------------------------------------------------------ kayıt dosyası
    def _yukle(self):
        try:
            with open(self.islem_dosyasi, "r", encoding="utf-8") as f:
                v = json.load(f)
            v.setdefault("islemler", {})
            v.setdefault("bekleyen_iade", [])
            return v
        except (OSError, ValueError):
            return {"islemler": {}, "bekleyen_iade": []}

    def _kaydet(self):
        sinir = time.time() - SAKLAMA_GUN * 86400
        self.kayit["islemler"] = {k: v for k, v in self.kayit["islemler"].items() if v.get("zaman", 0) >= sinir}
        gecici = self.islem_dosyasi + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(self.kayit, f, ensure_ascii=False)
        os.replace(gecici, self.islem_dosyasi)

    # ------------------------------------------------------------ imza
    def _imzala(self, govde: bytes) -> str:
        return hmac.new(self.anahtar, govde, hashlib.sha256).hexdigest()

    # ------------------------------------------------------------ YEREL işlemler (karşı bot bunları çağırır)
    # Bu fonksiyonlar await İÇERMEZ: kontrol, düşme ve kayıt arasında başka kod araya giremez.
    def dus_yerel(self, islem_id, uid, miktar):
        """(ok, mesaj, yeni_bakiye)"""
        if not isinstance(islem_id, str) or not 8 <= len(islem_id) <= 64:
            return False, "Geçersiz işlem kimliği.", None
        if not isinstance(uid, int) or not isinstance(miktar, int) or isinstance(miktar, bool):
            return False, "Geçersiz istek.", None
        k = self.kayit["islemler"].get(islem_id)
        if k:
            if k["kullanici"] != uid or (k["durum"] == "dus" and k["miktar"] != miktar):
                return False, "İşlem kimliği çakışması.", None
            if k["durum"] == "dus":
                return True, "Zaten uygulandı.", self.bakiye_al(uid)
            return False, "Bu işlem iptal edilmiş.", None
        if not 1 <= miktar <= MAX_MIKTAR:
            return False, "Miktar geçersiz.", None
        if self.gunluk_limit:
            bugun = _bugun()
            harcanan = sum(v["miktar"] for v in self.kayit["islemler"].values()
                           if v["kullanici"] == uid and v.get("gun") == bugun and v["durum"] == "dus")
            if harcanan + miktar > self.gunluk_limit:
                return False, f"Günlük köprü limiti aşılır (günde en fazla {self.gunluk_limit:,} {self.ad}).".replace(",", "."), None
        yeni = self.bakiye_degistir(uid, -miktar)
        if yeni is None:
            return False, f"Yetersiz {self.ad} bakiyesi.", None
        self.kayit["islemler"][islem_id] = {"kullanici": uid, "miktar": miktar, "durum": "dus",
                                            "zaman": time.time(), "gun": _bugun()}
        self._kaydet()
        return True, "ok", yeni

    def iade_yerel(self, islem_id, uid):
        """Daha önce düşülen parayı geri verir. Bilinmeyen işlem 'iptal' olarak işaretlenir:
        gecikmeli gelen düşme isteği artık uygulanmaz. Miktar istekten değil KAYITTAN alınır."""
        if not isinstance(islem_id, str) or not 8 <= len(islem_id) <= 64 or not isinstance(uid, int):
            return False, "Geçersiz istek."
        k = self.kayit["islemler"].get(islem_id)
        if k is None:
            self.kayit["islemler"][islem_id] = {"kullanici": uid, "miktar": 0, "durum": "iptal",
                                                "zaman": time.time(), "gun": _bugun()}
            self._kaydet()
            return True, "İptal edildi."
        if k["kullanici"] != uid:
            return False, "İşlem kimliği çakışması."
        if k["durum"] == "dus":
            self.bakiye_degistir(uid, k["miktar"])
            k["durum"] = "iade"
            self._kaydet()
        return True, "İade edildi."

    # ------------------------------------------------------------ HTTP SUNUCU
    async def _istek_oku(self, request):
        from aiohttp import web
        govde = await request.read()
        if len(govde) > 4096:
            return None, web.json_response({"ok": False, "hata": "İstek çok büyük."}, status=413)
        if not hmac.compare_digest(request.headers.get("X-Imza", ""), self._imzala(govde)):
            return None, web.json_response({"ok": False, "hata": "İmza geçersiz."}, status=401)
        try:
            d = json.loads(govde)
            if abs(time.time() - float(d.get("zaman", 0))) > ZAMAN_TOLERANS:
                return None, web.json_response({"ok": False, "hata": "İstek zamanı geçersiz."}, status=401)
            if "kur" in d and Fraction(str(d["kur"])) != self.kur:
                return None, web.json_response({"ok": False, "hata": "Kur iki botta aynı değil."}, status=409)
        except (ValueError, TypeError, ZeroDivisionError):
            return None, web.json_response({"ok": False, "hata": "Bozuk istek."}, status=400)
        return d, None

    async def _h_dus(self, request):
        from aiohttp import web
        d, hata = await self._istek_oku(request)
        if hata:
            return hata
        ok, mesaj, yeni = self.dus_yerel(d.get("islem_id"), d.get("kullanici_id"), d.get("miktar"))
        return web.json_response({"ok": ok, "hata": None if ok else mesaj, "bakiye": yeni})

    async def _h_iade(self, request):
        from aiohttp import web
        d, hata = await self._istek_oku(request)
        if hata:
            return hata
        ok, mesaj = self.iade_yerel(d.get("islem_id"), d.get("kullanici_id"))
        return web.json_response({"ok": ok, "hata": None if ok else mesaj})

    async def _h_bakiye(self, request):
        from aiohttp import web
        d, hata = await self._istek_oku(request)
        if hata:
            return hata
        uid = d.get("kullanici_id")
        if not isinstance(uid, int):
            return web.json_response({"ok": False, "hata": "Geçersiz istek."}, status=400)
        return web.json_response({"ok": True, "bakiye": self.bakiye_al(uid)})

    async def baslat(self):
        """HTTP sunucusunu ve bekleyen iadeleri deneyen döngüyü başlatır."""
        from aiohttp import web
        app = web.Application(client_max_size=8192)
        app.add_routes([web.post("/kopru/dus", self._h_dus),
                        web.post("/kopru/iade", self._h_iade),
                        web.post("/kopru/bakiye", self._h_bakiye)])
        self._runner = web.AppRunner(app)
        await self._runner.setup()
        await web.TCPSite(self._runner, self.host, self.port).start()
        self._gorev = asyncio.create_task(self._iade_dongusu())
        print(f"Köprü açık: {self.host}:{self.port} ({self.ad} tarafı)")

    async def durdur(self):
        if self._gorev:
            self._gorev.cancel()
        if self._runner:
            await self._runner.cleanup()

    # ------------------------------------------------------------ İSTEMCİ (karşı bota istek)
    async def _gonder(self, yol, veri):
        import aiohttp
        veri = dict(veri, zaman=time.time(), kur=str(self.kur))
        govde = json.dumps(veri, separators=(",", ":")).encode("utf-8")
        basliklar = {"X-Imza": self._imzala(govde), "Content-Type": "application/json"}
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=ISTEK_ZAMAN_ASIMI)) as s:
            async with s.post(self.diger_url + yol, data=govde, headers=basliklar) as r:
                return r.status, await r.json(content_type=None)

    async def dus(self, uid, miktar_diger, islem_id=None):
        """Karşı botun coin'inden düşer. miktar_diger KARŞI botun biriminde.
        Döner: (ok, bilgi, islem_id). Ulaşılamazsa ödeme alınmış sayılmaz (iade denenir)."""
        islem_id = islem_id or uuid.uuid4().hex
        try:
            durum, c = await self._gonder("/kopru/dus", {"islem_id": islem_id, "kullanici_id": int(uid),
                                                         "miktar": int(miktar_diger)})
        except Exception:
            await self.iade_dene(islem_id, uid)
            return False, f"{self.diger_ad} tarafına ulaşılamadı, ödeme alınmadı.", islem_id
        if durum == 200 and c.get("ok"):
            return True, c.get("bakiye"), islem_id
        return False, (c.get("hata") if isinstance(c, dict) else None) or "Ödeme reddedildi.", islem_id

    async def iade(self, islem_id, uid):
        try:
            durum, c = await self._gonder("/kopru/iade", {"islem_id": islem_id, "kullanici_id": int(uid)})
            return durum == 200 and bool(c.get("ok"))
        except Exception:
            return False

    async def iade_dene(self, islem_id, uid):
        """3 kez dener; olmazsa kaydeder, arka plan döngüsü tekrar dener (para kaybolmaz)."""
        for _ in range(3):
            if await self.iade(islem_id, uid):
                return True
            await asyncio.sleep(2)
        bekleyen = self.kayit["bekleyen_iade"]
        if not any(b["islem_id"] == islem_id for b in bekleyen):
            bekleyen.append({"islem_id": islem_id, "kullanici_id": int(uid)})
            self._kaydet()
        return False

    async def _iade_dongusu(self):
        while True:
            await asyncio.sleep(60)
            try:
                for b in list(self.kayit["bekleyen_iade"]):
                    if await self.iade(b["islem_id"], b["kullanici_id"]):
                        self.kayit["bekleyen_iade"].remove(b)
                        self._kaydet()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                print(f"Köprü iade döngüsü hatası: {e!r}")

    async def diger_bakiye(self, uid):
        try:
            durum, c = await self._gonder("/kopru/bakiye", {"kullanici_id": int(uid)})
            return int(c["bakiye"]) if durum == 200 and c.get("ok") else None
        except Exception:
            return None

    # ------------------------------------------------------------ HAZIR BUTON (mağaza butonları için)
    def buton(self, fiyat_yerel, urunu_ver, etiket=None, emoji="🔁"):
        """'Diğer coin ile al' butonu üretir.
        fiyat_yerel : ürünün BU botun coin'indeki fiyatı
        urunu_ver   : async def urunu_ver(interaction) -> str|None ; ürünü verir, hata verirse otomatik iade edilir"""
        import discord
        fiyat_diger = self.diger_fiyat(fiyat_yerel)
        yazi = etiket or f"{self.diger_ad} ile Al • {fiyat_diger:,}".replace(",", ".")
        b = discord.ui.Button(label=yazi, emoji=emoji, style=discord.ButtonStyle.primary)

        async def cb(interaction):
            uid = interaction.user.id
            if uid in self._aktif:
                return await interaction.response.send_message("⏳ İşlemin sürüyor.", ephemeral=True)
            self._aktif.add(uid)
            try:
                await interaction.response.defer(ephemeral=True)
                ok, bilgi, iid = await self.dus(uid, fiyat_diger)
                if not ok:
                    return await interaction.followup.send(f"❌ {bilgi}", ephemeral=True)
                try:
                    mesaj = await urunu_ver(interaction)
                except Exception as hata:
                    await self.iade_dene(iid, uid)
                    print(f"Köprü: ürün verilemedi, iade edildi: {hata!r}")
                    return await interaction.followup.send("❌ Ürün verilemedi, ödemen iade edildi.", ephemeral=True)
                await interaction.followup.send(
                    mesaj or f"✅ **{fiyat_diger:,} {self.diger_ad}** ile satın alındı.".replace(",", "."), ephemeral=True)
            finally:
                self._aktif.discard(uid)
        b.callback = cb
        return b
