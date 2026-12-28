# -*- coding: utf-8 -*-
"""
THEDLAX BOT v4.4 - THEDLAXBOT PREMIUM (Beta) + Ekonomi 2.0

  💎 PREMIUM (Beta): 300.000 🪙 ile HER yerden satın alınır, tüm sunucularda geçerli (td!premiumsatinal)
     • aylık 100.000 🪙 (td!premiumaylik)   • sınırsız td!ciz   • td!video (hareketli GIF)
     • sınırsız yapay zeka sohbeti (+ premiuma özel API anahtarı: GEMINI_PREMIUM_KEY)
     • kişiselleştirme: td!kisisel (hitap, yapay zeka tarzı, unvan, renk, hakkında), td!premiumprofil
  💰 Ekonomi 2.0: tüm sunucularda ortak cüzdan + banka, td!servet, td!servetsira (◀ ▶), td!haftalik, günlük seri bonusu

Veri: veri_v36.json (otomatik yedeğe girer). Premium ve profil verisi v20'de, cüzdan v15'te tutulur.
"""
import io
import os
import re
import sys
import json
import time
import math
import random
import asyncio
import datetime
import traceback

import discord
from discord import app_commands
from discord.ext import commands

from v35 import KilitliView, Sayfalayici, sayfali_gonder, gizle, Sinirlayici

DOSYA = "veri_v36.json"
NO_PING = discord.AllowedMentions.none()
PREMIUM_FIYAT = 100_000                 # (eski sabit) en ucuz kademe; asıl fiyatlar v20.KADEMELER: Pro 100K, Max 200K, Ultra 500K
PREMIUM_AY_SURE = 30 * 86400
PREMIUM_AYLIK_ALTIN = 100_000           # premium üyelere aylık hediye
AYLIK_BEKLEME = 30 * 86400
HAFTALIK_BEKLEME = 7 * 86400
VIDEO_BEKLEME = 60
VIDEO_GERCEK = os.getenv("VIDEO_GERCEK", "").strip().lower() in ("1", "true", "evet")   # gerçek video (Veo) açık mı? (ücretli API)
VIDEO_MODEL = os.getenv("VIDEO_MODEL", "veo-3.0-fast-generate-001").strip()
try:
    VIDEO_GUNLUK = max(1, int(os.getenv("VIDEO_GUNLUK", "3") or 3))                    # kişi başı günlük gerçek video sınırı (maliyet koruması)
except ValueError:
    VIDEO_GUNLUK = 3
TARZLAR = {"samimi": "Samimi ve arkadaşça", "resmi": "Resmi ve kibar", "komik": "Esprili ve eğlenceli",
           "kisa": "Çok kısa ve net", "ayrintili": "Ayrıntılı ve açıklayıcı", "siirsel": "Şiirsel ve duygusal"}
STILLER = {"zoom": "yakınlaşma", "kaydir": "kayan kamera", "nabiz": "nabız", "sallan": "sallanma"}
ALAN_ADLARI = {"hitap": "Hitap", "unvan": "Unvan", "renk": "Renk", "hakkinda": "Hakkında", "tarz": "Yapay zeka tarzı"}

veri = {"uyari": {}, "video": {}}
VIDEO_LIMIT = Sinirlayici(1, VIDEO_BEKLEME)
SATIN_LIMIT = Sinirlayici(3, 60)


def yukle():
    if os.path.exists(DOSYA):
        try:
            with open(DOSYA, encoding="utf-8") as f:
                veri.update(json.load(f))
        except (OSError, ValueError) as e:
            print(f"v36 verisi okunamadı: {gizle(repr(e))}")
    veri.setdefault("uyari", {})
    veri.setdefault("video", {})


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
    except OSError as e:
        print(f"v36 verisi kaydedilemedi: {gizle(repr(e))}")


# ======================================================================
# Yardımcılar (cüzdan v15, banka v18, premium v20)
# ======================================================================
def m15():
    return sys.modules["v15"]


def m18():
    return sys.modules.get("v18")


def m20():
    return sys.modules["v20"]


def para(n):
    return m15().para(int(n))


def cuzdan_para(uid):
    return int(m15().eko_tum().get(str(uid), {}).get("bakiye", 0))


def banka_para(uid):
    v18 = m18()
    if v18 is None:
        return 0
    return int(v18.veri["banka"].get("global", {}).get(str(uid), {}).get("para", 0))


def servet(uid):
    return cuzdan_para(uid) + banka_para(uid)


def global_premium(uid):
    g = m20().veri["genel"].get(str(uid))
    return g is not None and (g == 0 or g > time.time())


def metin_temizle(m, n):
    """Kullanıcı metnini etiket/biçim/kontrol karakterlerinden arındırır (komut/prompt enjeksiyonuna karşı)."""
    m = re.sub(r"[\x00-\x1f\x7f<>@`*_~|\\]", "", m or "")
    return re.sub(r"\s+", " ", m).strip()[:n]


def dogrula(alan, ham):
    """(değer, hata). Boş girdi = alanı temizle."""
    ham = (ham or "").strip()
    if not ham:
        return "", None
    if alan == "hitap":
        if not re.fullmatch(r"[A-Za-z0-9çğıöşüÇĞİÖŞÜ .'\-]{2,24}", ham):
            return None, "❌ Hitap 2-24 karakter olmalı; harf, rakam, boşluk, nokta, tire kullanabilirsin."
        return ham, None
    if alan == "renk":
        m = re.fullmatch(r"#?([0-9a-fA-F]{6})", ham)
        return (m.group(1).lower(), None) if m else (None, "❌ Renk 6 haneli HEX olmalı. Örnek: #ff8800")
    sinir = 24 if alan == "unvan" else 120
    t = metin_temizle(ham, sinir)
    if len(t) < 2:
        return None, "❌ En az 2 geçerli karakter yaz."
    return t, None


# ======================================================================
# GIF üretimi (video yerine hareketli GIF)
# ======================================================================
def gif_uret(bayt, stil):
    """Çizilen resimden hareketli GIF yapar (bloklayıcı: thread'de çalıştırılır). (gif_bayt, hata) döner."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return None, "pillow"
    im = Image.open(io.BytesIO(bayt)).convert("RGB")
    for boyut in (480, 400, 320):
        kucuk = ImageOps.contain(im, (boyut, boyut))
        W, H = kucuk.size
        taban = kucuk.resize((int(W * 1.3), int(H * 1.3)), Image.LANCZOS)
        BW, BH = taban.size
        N = 22
        kareler = []
        for i in range(N):
            t = i / (N - 1)
            if stil == "kaydir":
                x = int((BW - W) * t)
                y = int((BH - H) / 2)
                kare = taban.crop((x, y, x + W, y + H))
            else:
                if stil == "nabiz":
                    z = 1.0 + 0.18 * math.sin(math.pi * t)
                elif stil == "sallan":
                    z = 1.12
                else:
                    z = 1.0 + 0.3 * t
                cw, ch = BW / z / 1.3 * 1.0, BH / z / 1.3 * 1.0
                src = taban
                if stil == "sallan":
                    src = taban.rotate(4 * math.sin(2 * math.pi * t), resample=Image.BICUBIC)
                    cw, ch = W / z * 1.0, H / z * 1.0
                    cw, ch = min(cw * 1.3, BW), min(ch * 1.3, BH)
                cx, cy = BW / 2, BH / 2
                kare = src.crop((int(cx - cw / 2), int(cy - ch / 2), int(cx + cw / 2), int(cy + ch / 2))).resize((W, H), Image.LANCZOS)
            kareler.append(kare.convert("P", palette=Image.ADAPTIVE, colors=128))
        if stil in ("zoom", "kaydir"):
            kareler = kareler + kareler[-2:0:-1]                  # git-gel: döngü yumuşak olsun
        tampon = io.BytesIO()
        kareler[0].save(tampon, format="GIF", save_all=True, append_images=kareler[1:], duration=65, loop=0, optimize=True)
        if tampon.tell() <= 7_500_000:                            # Discord dosya sınırı için güvenli boyut
            return tampon.getvalue(), None
    return None, "boyut"


def veo_video(tarif, anahtar, model):
    """Gemini API (Veo) ile GERÇEK video üretir (bloklayıcı, thread'de çalışır). (mp4_bayt, hata) döner."""
    import urllib.request
    import urllib.error
    taban = "https://generativelanguage.googleapis.com/v1beta"

    def istek(url, govde=None, bekle=60):
        r = urllib.request.Request(url, data=json.dumps(govde).encode("utf-8") if govde is not None else None,
                                   headers={"x-goog-api-key": anahtar, "Content-Type": "application/json"})
        with urllib.request.urlopen(r, timeout=bekle) as c:
            return c.read()
    try:
        yanit = json.loads(istek(f"{taban}/models/{model}:predictLongRunning", {"instances": [{"prompt": tarif}]}))
        isim = yanit["name"]
        for _ in range(40):                                        # en fazla ~6 dakika bekler
            time.sleep(9)
            d = json.loads(istek(f"{taban}/{isim}"))
            if d.get("done"):
                if "error" in d:
                    return None, "api"
                uri = d["response"]["generateVideoResponse"]["generatedSamples"][0]["video"]["uri"]
                return istek(uri, bekle=120), None
        return None, "zaman"
    except urllib.error.HTTPError as e:
        return None, f"http{e.code}"
    except Exception:
        return None, "hata"


try:
    VIDEO_TOPLAM = max(1, int(os.getenv("VIDEO_GUNLUK_TOPLAM", "30") or 30))                # tüm bot için günlük gerçek video sınırı (fatura koruması)
except ValueError:
    VIDEO_TOPLAM = 30


def video_hak(uid):
    bugun = datetime.date.today().isoformat()
    tg, ta = veri["video"].get("_toplam", ["", 0])
    if tg == bugun and ta >= VIDEO_TOPLAM:
        return 0
    gun, adet = veri["video"].get(str(uid), ["", 0])
    return VIDEO_GUNLUK if gun != bugun else max(0, VIDEO_GUNLUK - adet)


def video_hak_dus(uid):
    bugun = datetime.date.today().isoformat()
    gun, adet = veri["video"].get(str(uid), ["", 0])
    veri["video"][str(uid)] = [bugun, (adet if gun == bugun else 0) + 1]
    tg, ta = veri["video"].get("_toplam", ["", 0])
    veri["video"]["_toplam"] = [bugun, (ta if tg == bugun else 0) + 1]
    kaydet()


# ======================================================================
# Satın alma onayı ve kişiselleştirme paneli
# ======================================================================
class SatinOnay(KilitliView):
    def __init__(self, cog, uye, ay, kademe=1):
        super().__init__(uye.id, 90)
        self.cog, self.uye, self.ay, self.kademe = cog, uye, ay, kademe
        try:
            import kopru
            if kopru.KOPRU:   # köprü açıksa ikinci ödeme seçeneği
                fiyat = kopru.KOPRU.diger_fiyat(getattr(__import__("sys").modules.get("v51"), "kampanya", lambda f: f)(m20().KADEMELER[kademe]["fiyat"] * ay))
                xb = discord.ui.Button(label=f"X Coin ile Al • {para(fiyat)}", emoji="🔁", style=discord.ButtonStyle.primary)
                xb.callback = self.x_ile
                self.add_item(xb)
        except Exception as hata:
            print(f"Köprü butonu eklenemedi: {hata!r}")

    @discord.ui.button(label="Satın al", emoji="✅", style=discord.ButtonStyle.success)
    async def evet(self, interaction, button):
        self.stop()
        for c in self.children:
            c.disabled = True
        if not SATIN_LIMIT.dene(interaction.user.id):
            return await interaction.response.edit_message(content="⏳ Çok sık denedin, biraz bekle.", embed=None, view=None)
        ok, mesaj = await self.cog.satin_al(self.uye, self.ay, self.kademe)
        await interaction.response.edit_message(content=mesaj, embed=None, view=None)

    async def x_ile(self, interaction):
        self.stop()
        for c in self.children:
            c.disabled = True
        await interaction.response.defer()   # köprü isteği 3 saniyeden uzun sürebilir
        if not SATIN_LIMIT.dene(interaction.user.id):
            return await interaction.edit_original_response(content="⏳ Çok sık denedin, biraz bekle.", embed=None, view=None)
        ok, mesaj = await self.cog.satin_al(self.uye, self.ay, self.kademe, odeme="xcoin")
        await interaction.edit_original_response(content=mesaj, embed=None, view=None)

    @discord.ui.button(label="İptal", emoji="✖️", style=discord.ButtonStyle.secondary)
    async def iptal(self, interaction, button):
        self.stop()
        await interaction.response.edit_message(content="🛒 Satın alma iptal edildi.", embed=None, view=None)


class KademeSec(KilitliView):
    """Pro / Max / Ultra seçimi (1 aylık satın alma onayına götürür)."""
    def __init__(self, cog, uye):
        super().__init__(uye.id, 120)
        self.cog, self.uye = cog, uye
        for k, b in m20().KADEMELER.items():
            btn = discord.ui.Button(label=f"{b['ad']} • {fiyat_yaz(b['fiyat'], sade=True)}", emoji=b["emoji"], style=discord.ButtonStyle.primary)
            btn.callback = self._secildi(k)
            self.add_item(btn)

    def _secildi(self, k):
        async def cb(interaction):
            self.stop()
            b = m20().KADEMELER[k]
            bakiye = cuzdan_para(interaction.user.id)
            e = discord.Embed(title=f"{b['emoji']} PREMIUM {b['ad']}", color=0xF1C40F,
                              description=f"🧾 %10 TDV dahil • 1 ay • **{para(getattr(__import__("sys").modules.get("v51"), "kampanya", lambda f: f)(b['fiyat']))} 🪙**\nCüzdanın: **{para(bakiye)} 🪙** " + ("✅" if bakiye >= getattr(__import__("sys").modules.get("v51"), "kampanya", lambda f: f)(b["fiyat"]) else "❌ yetersiz"))
            v = SatinOnay(self.cog, self.uye, 1, k)
            await interaction.response.edit_message(embed=e, view=v)
            v.mesaj = interaction.message
        return cb


class AlanModal(discord.ui.Modal):
    def __init__(self, panel, alan, etiket, en_cok, uzun=False):
        super().__init__(title=f"{ALAN_ADLARI[alan]} ayarla"[:45], timeout=300)
        self.panel, self.alan = panel, alan
        self.kutu = discord.ui.TextInput(label=etiket[:45], max_length=en_cok, required=False,
                                         style=discord.TextStyle.paragraph if uzun else discord.TextStyle.short)
        self.add_item(self.kutu)

    async def on_submit(self, interaction):
        if not m20().vip_mi(self.panel.gid, interaction.user.id):
            return await interaction.response.send_message("💎 PREMIUM süren bitmiş.", ephemeral=True)
        deger, hata = dogrula(self.alan, self.kutu.value)
        if hata:
            return await interaction.response.send_message(hata, ephemeral=True)
        m20().profil_yaz(interaction.user.id, **{self.alan: deger})
        await interaction.response.edit_message(embed=self.panel.embed(interaction.user), view=self.panel)

    async def on_error(self, interaction, error):
        print(f"v36 modal hatası: {gizle(repr(error))}")


def profil_embed(uye, gid, panel=False):
    m = m20()
    prof = m.profil_al(uye.id)
    renk = int(prof["renk"], 16) if prof.get("renk") else 0xF1C40F
    aktif = m.vip_mi(gid, uye.id)
    e = discord.Embed(title=f"💎 {prof.get('unvan') or uye.display_name}", color=renk,
                      description=prof.get("hakkinda") or ("*Hakkında yazısı yok*" if panel else None))
    e.set_thumbnail(url=uye.display_avatar.url)
    if aktif:
        bitis = m.veri["genel"].get(str(uye.id)) if global_premium(uye.id) else m.vip_kayit(gid).get(str(uye.id))
        e.add_field(name="PREMIUM (Beta)", value="✅ süresiz" if not bitis else f"✅ <t:{int(bitis)}:R> bitiyor", inline=True)
    else:
        e.add_field(name="PREMIUM (Beta)", value="❌ yok", inline=True)
    e.add_field(name="🪙 Cüzdan", value=para(cuzdan_para(uye.id)), inline=True)
    e.add_field(name="🏦 Banka", value=para(banka_para(uye.id)), inline=True)
    if panel:
        e.add_field(name="🗣️ Hitap", value=prof.get("hitap") or "—", inline=True)
        e.add_field(name="🎭 Yapay zeka tarzı", value=TARZLAR.get(prof.get("tarz"), "Varsayılan"), inline=True)
        e.add_field(name="🎨 Renk", value=f"#{prof['renk']}" if prof.get("renk") else "—", inline=True)
    return e


class KisiselPanel(KilitliView):
    """PREMIUM kişiselleştirme paneli: sadece açan kişi kullanır, her tıklamada premium yeniden doğrulanır."""

    def __init__(self, yazar, gid):
        super().__init__(yazar.id, 300)
        self.gid = gid
        self.secim = discord.ui.Select(
            placeholder="🎭 Yapay zeka konuşma tarzı", row=1,
            options=[discord.SelectOption(label=ad, value=k) for k, ad in TARZLAR.items()])
        self.secim.callback = self.tarz_cb
        self.add_item(self.secim)

    async def interaction_check(self, interaction):
        if not await super().interaction_check(interaction):
            return False
        if not m20().vip_mi(self.gid, interaction.user.id):
            await interaction.response.send_message("💎 PREMIUM (Beta) süren bitmiş. `td!premiumsatinal` ile yenileyebilirsin.", ephemeral=True)
            return False
        return True

    def embed(self, uye):
        return profil_embed(uye, self.gid, panel=True)

    async def tarz_cb(self, interaction):
        deger = self.secim.values[0]
        if deger not in TARZLAR:                                  # sadece sabit listedeki değerler kabul edilir
            return await interaction.response.send_message("❌ Geçersiz seçim.", ephemeral=True)
        m20().profil_yaz(interaction.user.id, tarz=deger)
        await interaction.response.edit_message(embed=self.embed(interaction.user), view=self)

    @discord.ui.button(label="Hitap", emoji="🗣️", style=discord.ButtonStyle.primary, row=0)
    async def hitap(self, interaction, button):
        await interaction.response.send_modal(AlanModal(self, "hitap", "Sana nasıl hitap edeyim? (boş = kaldır)", 24))

    @discord.ui.button(label="Unvan", emoji="🏷️", style=discord.ButtonStyle.primary, row=0)
    async def unvan(self, interaction, button):
        await interaction.response.send_modal(AlanModal(self, "unvan", "Unvanın (boş = kaldır)", 24))

    @discord.ui.button(label="Renk", emoji="🎨", style=discord.ButtonStyle.primary, row=0)
    async def renk(self, interaction, button):
        await interaction.response.send_modal(AlanModal(self, "renk", "HEX renk, örn #ff8800 (boş = kaldır)", 7))

    @discord.ui.button(label="Hakkında", emoji="📝", style=discord.ButtonStyle.primary, row=0)
    async def hakkinda(self, interaction, button):
        await interaction.response.send_modal(AlanModal(self, "hakkinda", "Kısa hakkında yazın (boş = kaldır)", 120, uzun=True))

    @discord.ui.button(label="Sıfırla", emoji="🗑️", style=discord.ButtonStyle.danger, row=2)
    async def sifirla(self, interaction, button):
        m20().veri["profil"].pop(str(interaction.user.id), None)
        m20().isaretle20()
        await interaction.response.edit_message(embed=self.embed(interaction.user), view=self)

    @discord.ui.button(label="Kapat", emoji="✖️", style=discord.ButtonStyle.secondary, row=2)
    async def kapat(self, interaction, button):
        self.stop()
        await interaction.response.edit_message(view=None)


# ======================================================================
class V36(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.kilitler = {}
        self.video_aktif = asyncio.Semaphore(2)
        self.gorev = None

    async def cog_load(self):
        self.gorev = asyncio.create_task(self.dongu())
        try:   # Dlax <-> X-Coin köprüsü (KOPRU_ANAHTAR ve KOPRU_DIGER_URL yoksa kapalı kalır)
            import kopru
            def _bakiye(uid):
                return int(m15().eko(0, uid)["bakiye"])
            def _degistir(uid, delta):
                e = m15().eko(0, uid)
                if e["bakiye"] + delta < 0:
                    return None
                e["bakiye"] += delta
                m15().isaretle()
                return int(e["bakiye"])
            kopru.KOPRU = kopru.Kopru.ortamdan("dlax", _bakiye, _degistir, 8082, 500_000)
            if kopru.KOPRU:
                await kopru.KOPRU.baslat()
        except Exception as hata:
            print(f"Köprü başlatılamadı: {hata!r}")

    async def cog_unload(self):
        if self.gorev:
            self.gorev.cancel()
        try:
            import kopru
            if kopru.KOPRU:
                await kopru.KOPRU.durdur()
        except Exception:
            pass

    # ------------------------------------------------------------------ satın alma / aylık bonus
    async def satin_al(self, uye, ay, kademe=1, odeme="dlax"):
        """(başarılı_mı, mesaj). Kullanıcı başına kilit: çift tıklamayla iki kez ödeme alınmaz."""
        kilit = self.kilitler.setdefault(uye.id, asyncio.Lock())
        async with kilit:
            m = m20()
            if not isinstance(ay, int) or not 1 <= ay <= 12:
                return False, "❌ Süre 1-12 ay arasında olmalı."
            if kademe not in m.KADEMELER:
                return False, "❌ Kademe: pro, max ya da ultra."
            b = m.KADEMELER[kademe]
            e = m15().eko(0, uye.id)
            simdi = time.time()
            mevcut = m.veri["genel"].get(str(uye.id))
            aktif = mevcut is not None and (mevcut == 0 or mevcut > simdi)
            eski_k = m.veri["gk"].get(str(uye.id), 2) if aktif else 0
            if aktif and eski_k not in m.KADEMELER:
                eski_k = 2
            if aktif and mevcut == 0 and eski_k >= kademe:
                return False, "ℹ️ Zaten süresiz PREMIUM üyeliğin var."
            if aktif and eski_k > kademe:
                return False, f"❌ Zaten daha yüksek kademen var ({m.kademe_ad(eski_k)}). Süresi bitince ya da daha yüksek kademe alarak devam edebilirsin."
            bedel, kredi = getattr(__import__("sys").modules.get("v51"), "kampanya", lambda f: f)(b["fiyat"] * ay), 0
            if aktif and eski_k < kademe and mevcut:       # yükseltme: eski kademenin kalan günlerinin parası düşülür
                kredi = int((mevcut - simdi) / PREMIUM_AY_SURE * getattr(__import__("sys").modules.get("v51"), "kampanya", lambda f: f)(m.KADEMELER[eski_k]["fiyat"]))
                bedel = max(0, bedel - kredi)
            if not (odeme == "xcoin" and bedel > 0) and e["bakiye"] < bedel:
                return False, (f"❌ Yeterli altının yok. Gerekli: **{para(bedel)} 🪙**, cüzdanın: **{para(e['bakiye'])} 🪙**.\n"
                               "`td!calis`, `td!gunluk`, `td!haftalik` ile altın kazanabilirsin.")
            baslangic = mevcut if (aktif and eski_k == kademe and mevcut) else simdi
            yeni = baslangic + ay * PREMIUM_AY_SURE
            if yeni - simdi > 366 * 86400:
                return False, "❌ En fazla 12 ay ileriye satın alabilirsin."
            x_odenen, islem_id = 0, None
            if odeme == "xcoin" and bedel > 0:
                import kopru
                if not kopru.KOPRU:
                    return False, "❌ X Coin köprüsü şu an bağlı değil."
                x_odenen = kopru.KOPRU.diger_fiyat(bedel)
                ok, bilgi, islem_id = await kopru.KOPRU.dus(uye.id, x_odenen)
                if not ok:
                    return False, f"❌ X Coin ödemesi alınamadı: {bilgi}"
            else:
                e["bakiye"] -= bedel
                m15().isaretle()
            try:
                m.veri["genel"][str(uye.id)] = yeni
                m.veri["gk"][str(uye.id)] = kademe
                veri["uyari"].pop(str(uye.id), None)
                m.isaretle20()
                kaydet()
            except Exception:
                if x_odenen:
                    await kopru.KOPRU.iade_dene(islem_id, uye.id)   # ürün verilemedi: X Coin geri
                raise
        asyncio.create_task(self.roller_esitle(uye.id))
        return True, (f"{b['emoji']} **THEDLAXBOT PREMIUM {b['ad']}** aktif! **{ay} ay** • <t:{int(yeni)}:F> tarihine kadar, **tüm sunucularda** geçerli.\n"
                      + (f"Ödenen: **{para(x_odenen)} X Coin** ({para(bedel)} 🪙 değerinde)" if x_odenen else f"Ödenen: **{para(bedel)} 🪙**") + (f" (eski kademenden {para(kredi)} 🪙 düşüldü)" if kredi else "")
                      + f" • Yeni bakiye: **{para(e['bakiye'])} 🪙**\n"
                      "`td!haklarim` ile limitlerini gör, `td!kisisel` ile kişiselleştir!")

    def aylik_ver(self, uid, gid):
        m = m20()
        if not m.vip_mi(gid, uid):
            return False, "💎 Bu bonus sadece PREMIUM üyeler içindir. `td!premiumsatinal` ile alabilirsin."
        miktar = m.KADEMELER[m.kademe_al(gid, uid)].get("aylik", 0)
        if not miktar:
            return False, "ℹ️ Aylık altın **Max** ve **Ultra** kademelerinde var. `td!premiumsatinal`"
        simdi = time.time()
        son = m.veri["aylik"].get(str(uid), 0)
        if simdi - son < AYLIK_BEKLEME:
            return False, f"⏳ Aylık altınını zaten aldın. <t:{int(son + AYLIK_BEKLEME)}:R> tekrar alabilirsin."
        m15().eko_ekle(0, uid, miktar)
        m.veri["aylik"][str(uid)] = simdi
        m.isaretle20()
        return True, f"💎 Aylık PREMIUM bonusun: **{para(miktar)} 🪙** cüzdanına eklendi! (Bakiye: {para(cuzdan_para(uid))} 🪙)"

    async def roller_esitle(self, uid):
        """PREMIUM rolü ayarlı olan tüm ortak sunucularda rolü ver/al."""
        m = m20()
        for guild in list(self.bot.guilds):
            try:
                rol = m.V20.vip_rol(guild)
                uye = guild.get_member(uid)
                if rol is None and uye is not None and m.vip_mi(guild.id, uid):
                    rol = await m.V20.rol_hazirla(guild)
                if rol is None or uye is None or rol >= guild.me.top_role or rol.managed or sys.modules["v15"].riskli_rol(rol):
                    continue                                    # tehlikeli yetkili roller otomatik verilmez
                aktif = m.vip_mi(guild.id, uid)
                if aktif and rol not in uye.roles:
                    await uye.add_roles(rol, reason="PREMIUM (Beta)")
                elif not aktif and rol in uye.roles:
                    await uye.remove_roles(rol, reason="PREMIUM süresi bitti")
            except discord.HTTPException:
                pass
            await asyncio.sleep(0.5)

    async def dongu(self):
        """Küresel PREMIUM süresi: bitmeden 1 gün önce DM uyarısı, bitince temizlik."""
        await self.bot.wait_until_ready()
        while True:
            try:
                m, simdi = m20(), time.time()
                for uid, bitis in list(m.veri["genel"].items()):
                    if not bitis:
                        continue
                    kisi = self.bot.get_user(int(uid))
                    if bitis <= simdi:
                        m.veri["genel"].pop(uid, None)
                        veri["uyari"].pop(uid, None)
                        m.isaretle20()
                        kaydet()
                        asyncio.create_task(self.roller_esitle(int(uid)))
                        if kisi is not None:
                            try:
                                await kisi.send("💎 THEDLAXBOT PREMIUM (Beta) süren bitti. Yenilemek için `td!premiumsatinal` yazabilirsin.")
                            except discord.HTTPException:
                                pass
                    elif bitis - simdi <= 86400 and veri["uyari"].get(uid) != bitis and kisi is not None:
                        veri["uyari"][uid] = bitis
                        kaydet()
                        try:
                            await kisi.send(f"💎 THEDLAXBOT PREMIUM (Beta) süren <t:{int(bitis)}:R> bitecek. `td!premiumsatinal` ile uzatabilirsin.")
                        except discord.HTTPException:
                            pass
            except Exception as e:
                print(f"v36 döngü hatası: {gizle(repr(e))}")
            await asyncio.sleep(600)

    @commands.hybrid_command(name="premiumsatinal", aliases=["premiumbuy"], usage="[ay 1-12]")
    @app_commands.describe(ay="Kaç ay? (her ay 300.000 🪙, 1-12)")
    @commands.guild_only()
    async def premiumsatinal(self, ctx, kademe: str = None, ay: int = 1):
        """💎 PREMIUM satın al: Pro 100.000 • Max 200.000 • Ultra 500.000 🪙 (ay başı, tüm sunucularda geçerli)"""
        m = m20()
        eslesme = {"pro": 1, "1": 1, "max": 2, "2": 2, "ultra": 3, "3": 3}
        bakiye = cuzdan_para(ctx.author.id)
        if kademe is None or kademe.lower() not in eslesme:
            e = discord.Embed(title="💎 THEDLAXBOT PREMIUM", color=0xF1C40F,
                              description=m.kademe_tablo() + f"\n\nCüzdanın: **{para(bakiye)} 🪙**\nAşağıdan kademeni seç ya da `td!premiumsatinal <pro|max|ultra> [ay]` yaz.")
            v = KademeSec(self, ctx.author)
            v.mesaj = await ctx.send(embed=e, view=v)
            return
        if not 1 <= ay <= 12:
            return await ctx.send("❌ Süre 1 ile 12 ay arasında olmalı.")
        k = eslesme[kademe.lower()]
        b = m.KADEMELER[k]
        bedel = getattr(__import__("sys").modules.get("v51"), "kampanya", lambda f: f)(b["fiyat"] * ay)
        e = discord.Embed(title=f"{b['emoji']} PREMIUM {b['ad']}", color=0xF1C40F,
                          description=f"🧾 %10 TDV dahil • **{ay} ay** • Fiyat: **{para(bedel)} 🪙** (ayı {para(getattr(__import__("sys").modules.get("v51"), "kampanya", lambda f: f)(b['fiyat']))} 🪙, her yerde aynı)\n"
                                      f"Cüzdanın: **{para(bakiye)} 🪙** " + ("✅" if bakiye >= bedel else "❌ yetersiz")
                                      + "\n⚠️ Her ay **otomatik yenilenir**; iade sadece ilk 24 saat. Ödemezsen 3 gün sonra **icra**: cüzdan ve banka haczedilir.")
        v = SatinOnay(self, ctx.author, ay, k)
        v.mesaj = await ctx.send(embed=e, view=v)

    @commands.hybrid_command(name="premiumaylik", aliases=["premiummonthly"])
    @commands.guild_only()
    async def premiumaylik(self, ctx):
        """🪙 PREMIUM üyelere aylık 100.000 altın"""
        ok, mesaj = self.aylik_ver(ctx.author.id, ctx.guild.id)
        await ctx.send(mesaj)

    # ------------------------------------------------------------------ video (hareketli GIF)
    @commands.hybrid_command(name="video", aliases=["gif", "hareket"], usage="[gif|zoom|kaydir|nabiz|sallan] <ne çizilsin>")
    @app_commands.describe(tarif="Ne çizilsin? Başına gif/zoom/kaydir/nabiz/sallan yazarsan hareketli GIF yapılır")
    @commands.guild_only()
    async def video(self, ctx, *, tarif: str):
        """🎬 PREMIUM: gerçek video (açıksa) ya da hareketli GIF üretir"""
        m = m20()
        if not m.vip_mi(ctx.guild.id, ctx.author.id):
            return await ctx.send("💎 Bu komut sadece PREMIUM (Beta) üyeler içindir. `td!premiumsatinal`")
        parca = tarif.strip().split(None, 1)
        stil, zorla_gif = "zoom", False
        if parca and parca[0].lower() in STILLER:
            stil, zorla_gif, tarif = parca[0].lower(), True, (parca[1] if len(parca) > 1 else "")
        elif parca and parca[0].lower() == "gif":
            zorla_gif, tarif = True, (parca[1] if len(parca) > 1 else "")
        tarif = tarif.strip()
        if len(tarif) < 3:
            return await ctx.send("❌ Ne çizeyim? Örnek: `td!video karlı dağlarda gün batımı` ya da `td!video kaydir karlı dağlar`")
        if len(tarif) > m.CIZ_MAX_HARF:
            return await ctx.send(f"❌ Tarif en fazla {m.CIZ_MAX_HARF} karakter olabilir.")
        anahtar = os.getenv("GEMINI_PREMIUM_KEY", "").strip() or os.getenv("GEMINI_KEY", "").strip()
        gercek = bool(VIDEO_GERCEK and anahtar and not zorla_gif and video_hak(ctx.author.id) > 0 and m.kademe_al(ctx.guild.id, ctx.author.id) >= 2)
        if not VIDEO_LIMIT.dene(ctx.author.id):
            return await ctx.send(f"⏳ Video/GIF için {VIDEO_BEKLEME} saniyede bir istek yapabilirsin.")
        await ctx.defer()
        durum = await ctx.send("🎬 Video hazırlanıyor (1-5 dakika sürebilir)..." if gercek else f"🎞️ GIF hazırlanıyor ({STILLER[stil]})... (20-60 saniye)")
        m.PREMIUM_ISTEK.set(True)
        async with self.video_aktif:
            if gercek:
                mp4, vhata = None, "hata"
                try:
                    mp4, vhata = await asyncio.wait_for(asyncio.to_thread(veo_video, tarif, anahtar, VIDEO_MODEL), 420)
                except Exception as e:
                    print(f"video hatası: {gizle(repr(e))}")
                if mp4 and len(mp4) <= ctx.guild.filesize_limit:
                    video_hak_dus(ctx.author.id)
                    await ctx.send(f"🎬 **{tarif[:200]}**\n_PREMIUM • gerçek video • bugün {video_hak(ctx.author.id)} video hakkın kaldı_",
                                   file=discord.File(io.BytesIO(mp4), filename="video.mp4"), allowed_mentions=NO_PING)
                    try:
                        await durum.delete()
                    except discord.HTTPException:
                        pass
                    return
                try:
                    await durum.edit(content=f"⚠️ Gerçek video üretilemedi ({vhata if not mp4 else 'dosya çok büyük'}), hareketli GIF'e geçiyorum...")
                except discord.HTTPException:
                    pass
            try:
                bayt, hata, saglayici = await asyncio.wait_for(asyncio.to_thread(m.resim_uret, tarif), m.CIZ_ZAMAN_ASIMI)
            except asyncio.TimeoutError:
                bayt, hata, saglayici = None, "zaman", ""
            except Exception as e:
                print(f"video çizim hatası: {gizle(repr(e))}")
                bayt, hata, saglayici = None, type(e).__name__, ""
            gif, ghata = (None, None)
            if bayt:
                try:
                    gif, ghata = await asyncio.wait_for(asyncio.to_thread(gif_uret, bayt, stil), 90)
                except Exception as e:
                    print(f"gif hatası: {gizle(repr(e))}")
                    gif, ghata = None, "hata"
        if not gif:
            VIDEO_LIMIT.k.pop(ctx.author.id, None)                    # başarısız deneme bekleme koymasın
            yazi = (m.CIZ_HATA.get(hata, f"❌ Resim çizilemedi ({hata}).") if not bayt else
                    "❌ GIF için Pillow gerekli (`pip install pillow`)." if ghata == "pillow" else "❌ GIF hazırlanamadı, tekrar dene.")
            try:
                return await durum.edit(content=yazi)
            except discord.HTTPException:
                return await ctx.send(yazi)
        await ctx.send(f"🎞️ **{tarif[:200]}**\n_{saglayici} • {STILLER[stil]} stili • hareketli GIF_",
                       file=discord.File(io.BytesIO(gif), filename="hareket.gif"), allowed_mentions=NO_PING)
        try:
            await durum.delete()
        except discord.HTTPException:
            pass

    # ------------------------------------------------------------------ kişiselleştirme
    @commands.command(name="kisisel", aliases=["kişisel", "premiumayar"])
    @commands.guild_only()
    async def kisisel(self, ctx):
        """✨ PREMIUM kişiselleştirme paneli: hitap, yapay zeka tarzı, unvan, renk, hakkında"""
        if not m20().vip_mi(ctx.guild.id, ctx.author.id):
            return await ctx.send("💎 Bu panel sadece PREMIUM (Beta) üyeler içindir. `td!premiumsatinal`")
        v = KisiselPanel(ctx.author, ctx.guild.id)
        v.mesaj = await ctx.send(embed=v.embed(ctx.author), view=v)

    @commands.hybrid_command(name="premiumprofil", aliases=["pprofil"], usage="[@kişi]")
    @commands.guild_only()
    async def premiumprofil(self, ctx, uye: discord.Member = None):
        """💎 PREMIUM profil kartı (unvan, hakkında, renk, servet)"""
        uye = uye or ctx.author
        await ctx.send(embed=profil_embed(uye, ctx.guild.id), allowed_mentions=NO_PING)

    # ------------------------------------------------------------------ Ekonomi 2.0
    def siralama(self):
        """Küresel servet sıralaması: (uid, cüzdan+banka)"""
        tum = set(m15().eko_tum()) | set((m18().veri["banka"].get("global", {}) if m18() else {}))
        liste = [(u, servet(u)) for u in tum]
        return sorted([x for x in liste if x[1] > 0], key=lambda x: -x[1])

    @commands.hybrid_command(name="servet", aliases=["ekonomi", "net"], usage="[@kişi]")
    @commands.guild_only()
    async def servet(self, ctx, uye: discord.Member = None):
        """💰 Cüzdan + banka + küresel sıra (tüm sunucularda aynı)"""
        uye = uye or ctx.author
        if uye.bot:
            return await ctx.send("🤖 Botların cüzdanı yok.")
        cuz, ban = cuzdan_para(uye.id), banka_para(uye.id)
        sirali = self.siralama()
        sira = next((i for i, (u, _) in enumerate(sirali, 1) if u == str(uye.id)), None)
        e15 = m15().eko_tum().get(str(uye.id), {})
        prem = m20().vip_mi(ctx.guild.id, uye.id)
        e = discord.Embed(title=f"💰 {uye.display_name}" + (" 💎" if prem else ""), color=0xF1C40F,
                          description="🌍 **Küresel cüzdan:** tüm sunucularda aynı paran geçerli")
        e.set_thumbnail(url=uye.display_avatar.url)
        e.add_field(name="🪙 Cüzdan", value=para(cuz), inline=True)
        e.add_field(name="🏦 Banka", value=para(ban), inline=True)
        e.add_field(name="💎 Toplam servet", value=para(cuz + ban), inline=True)
        e.add_field(name="🌍 Küresel sıra", value=f"**#{sira}** / {len(sirali)}" if sira else "—", inline=True)
        e.add_field(name="🔥 Günlük seri", value=f"{e15.get('seri', 0)} gün", inline=True)
        e.set_footer(text="td!gunluk • td!haftalik • td!calis • td!servetsira")
        await ctx.send(embed=e, allowed_mentions=NO_PING)

    @commands.hybrid_command(name="servetsira", aliases=["globalzengin"])
    @commands.guild_only()
    async def servetsira(self, ctx):
        """🌍 Küresel servet sıralaması (◀ ▶ sayfalı)"""
        sirali = self.siralama()[:200]
        if not sirali:
            return await ctx.send("📭 Henüz kimsenin parası yok.")
        madalya = {1: "🥇", 2: "🥈", 3: "🥉"}
        satirlar = []
        for i, (u, s) in enumerate(sirali, 1):
            k = self.bot.get_user(int(u))
            ad = discord.utils.escape_markdown(k.display_name)[:24] if k else f"Kullanıcı …{u[-4:]}"
            satirlar.append(f"{madalya.get(i, f'**{i}.**')} {ad} — **{para(s)} 🪙**")
        await sayfali_gonder(ctx, "🌍 Küresel en zenginler", satirlar, 0xF1C40F, 10)

    @commands.hybrid_command(name="haftalik", aliases=["weekly"])
    @commands.guild_only()
    async def haftalik(self, ctx):
        """📅 Haftalık altın ödülü (7 günde bir, tüm sunucularda ortak)"""
        e = m15().eko(0, ctx.author.id)
        simdi = time.time()
        son = e.get("haftalik", 0)
        if simdi - son < HAFTALIK_BEKLEME:
            return await ctx.send(f"⏳ Haftalık ödülünü zaten aldın. <t:{int(son + HAFTALIK_BEKLEME)}:R> tekrar alabilirsin.")
        miktar = random.randint(2000, 4000)
        prem = m20().vip_mi(ctx.guild.id, ctx.author.id)
        if prem:
            miktar = int(miktar * 1.5)
        e["bakiye"] += miktar
        e["haftalik"] = simdi
        m15().isaretle()
        await ctx.send(f"📅 Haftalık ödülün: **{para(miktar)} 🪙**" + (" (💎 PREMIUM +%50)" if prem else "") + f" • Bakiye: {para(e['bakiye'])} 🪙")


YARDIM = {
    "💎 PREMIUM (Beta) & 💰 Ekonomi 2.0 (v4.4)": [
        "`premiumsatinal [pro|max|ultra] [ay]` Satın al: Pro 100.000 • Max 200.000 • Ultra 500.000 🪙 (tüm sunucularda geçerli)",
        "`premiumaylik` Aylık altın (Max 40.000 • Ultra 150.000)  •  `premium [@kişi]` Kademeler ve durum  •  `premiumpanel` Butonlu panel",
        "`ciz <tarif>` Sınırsız resim  •  `video <tarif>` Gerçek video (VIDEO_GERCEK=1 ise) ya da hareketli GIF  •  `video gif|zoom|kaydir|nabiz|sallan <tarif>` GIF (PREMIUM)",
        "`kisisel` Hitap, yapay zeka tarzı, unvan, renk, hakkında paneli  •  `premiumprofil [@kişi]` Profil kartı",
        "Yapay zeka sohbetinde PREMIUM'a sınırsız hak + özel API anahtarı (GEMINI_PREMIUM_KEY)",
        "`servet [@kişi]` Cüzdan+banka+küresel sıra  •  `servetsira` Küresel zenginler (◀ ▶)  •  `haftalik` Haftalık ödül",
        "Tüm ekonomi (cüzdan, banka, günlük, çalış, balık, maden...) artık **tüm sunucularda ortak**",
    ],
}


async def kur(bot, g):
    yukle()
    await bot.add_cog(V36(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek.update(YARDIM)
