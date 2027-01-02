# -*- coding: utf-8 -*-
"""
THEDLAX BOT v5.0 - 🪙 Altın etkinlikleri (hepsi otomatik, tüm sunucularda ortak)

• Altın yağmuru ve hazine avı: bot kendi kendine aktif sunucuların sohbet kanallarına düşürür.
• Çift altın: hafta sonları otomatik x2 (td!etkinlikmod ile istediğin zaman x2-x5 etkinlik açabilirsin).
• td!saatlik: saatte bir bonus.  td!kasa: günlük kasa.
• Giriş serisi: her gün yaz, 3/7/14/30/60/100. günde büyük ödül.
• Seviye kilometre taşları: 5/10/25/50/75/100. seviyede büyük ödül (her sezon yeniden).
• Topluluk hedefi: bugünkü toplam mesaj hedefi geçilince ≥5 mesaj yazan herkese ödül.

Ayarlar: aşağıdaki sabitler. Veri: veri_v47.json
"""
import os
import sys
import json
import time
import random
import asyncio
import datetime

import discord
from discord.ext import commands

DOSYA = "veri_v47.json"
TR = datetime.timezone(datetime.timedelta(hours=3))
DURUM = {"kirli": False}
G = {}
veri = {"mod": {"c": 1, "bitis": 0, "ad": ""}, "saatlik": {}, "kasa": {}, "seri": {}, "ms": {},
        "hedef": {"gun": "", "say": 0, "hedef": 1000, "tamam": False, "kisi": {}, "dun": 0}, "son": {"olay": 0}}

SAATLIK = (100, 250)
KASA_GUN = 86400
SERI_ODUL = {3: 1_000, 7: 3_000, 14: 6_000, 30: 15_000, 60: 30_000, 100: 60_000}
SEVIYE_ODUL = {5: 2_000, 10: 5_000, 25: 15_000, 50: 40_000, 75: 80_000, 100: 150_000}
HEDEF_MIN, HEDEF_ODUL, HEDEF_KISI_MIN_MESAJ = 1000, 750, 5
YAGMUR = (400, 1500)
HAZINE = (800, 2500)
OLAY_ARA = (2.5 * 3600, 5 * 3600)       # iki otomatik olay arası (sn)
OLAY_SAAT = (9, 24)                     # sadece bu saatler arasında (TR)
OLAY_SUNUCU = 3                         # bir seferde en fazla kaç aktif sunucuya
AKTIF_DK = 30                           # kanalda son mesaj bu kadar dakika içindeyse "aktif"
KELIMELER = ["altinkapi", "hazine", "elmas", "gumus", "yakut", "zumrut", "kervan", "define", "safir", "sandik"]

HAZINELER = {}                          # {kanal_id: (kelime, miktar, bitis)}


def m(ad):
    return sys.modules[ad]


def bugun():
    return datetime.datetime.now(TR).strftime("%Y-%m-%d")


def dun():
    return (datetime.datetime.now(TR) - datetime.timedelta(days=1)).strftime("%Y-%m-%d")


def para(n):
    return f"{int(n):,}".replace(",", ".")


def isaretle():
    DURUM["kirli"] = True


def yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            v = json.load(f)
        for k in veri:
            if isinstance(v.get(k), dict):
                veri[k].update(v[k])
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        print(f"v47 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v47 verisi kaydedilemedi: {e!r}")


async def kaydet_dongusu():
    while True:
        await asyncio.sleep(60)
        if DURUM["kirli"]:
            kaydet()


# ======================================================================= çarpan
def carpan():
    """Aktif altın çarpanı: elle açılan etkinlik, yoksa hafta sonu x2."""
    mod = veri["mod"]
    if mod["bitis"] > time.time():
        return float(mod["c"])
    return 2.0 if datetime.datetime.now(TR).weekday() >= 5 else 1.0


def etkinlik_yazi():
    mod = veri["mod"]
    if mod["bitis"] > time.time():
        return f"🎉 **{mod['ad'] or 'Altın etkinliği'}** x{mod['c']:g} (bitiş <t:{int(mod['bitis'])}:R>)"
    if datetime.datetime.now(TR).weekday() >= 5:
        return "🎉 **Hafta sonu etkinliği** x2 altın"
    return ""


def prem(uid):
    try:
        return m("v45").kaz_carpan(uid)
    except Exception:
        return 1.0


def ver(uid, miktar):
    m("v15").eko_ekle(0, uid, int(miktar))
    m("v15").isaretle()


# ======================================================================= seviye kilometre taşı
def sezon_anahtari():
    try:
        return str(m("v42").veri["sezon"])
    except Exception:
        return "0"


def ms_ver(uid, seviye):
    """Seviye atlayınca çağrılır (v15). Kilometre taşıysa altın yatırır, miktarı döner."""
    n = SEVIYE_ODUL.get(int(seviye))
    if not n:
        return 0
    liste = veri["ms"].setdefault(str(uid), [])
    anahtar = f"{sezon_anahtari()}:{seviye}"
    if anahtar in liste:
        return 0
    liste.append(anahtar)
    n = int(n * min(carpan(), 2.0))
    ver(uid, n)
    isaretle()
    return n


def ms_yazi(seviye):
    n = SEVIYE_ODUL.get(int(seviye))
    return f"\n🎁 Kilometre taşı: **+{para(n)} 🪙**" if n else ""


# ======================================================================= seri ve hedef
def seri_isle(uid):
    """Günün ilk mesajında çağrılır. (seri, ödül) döner; bugün zaten işlendiyse (0, 0)."""
    s = veri["seri"].setdefault(str(uid), {"n": 0, "son": ""})
    if s["son"] == bugun():
        return 0, 0
    s["n"] = s["n"] + 1 if s["son"] == dun() else 1
    s["son"] = bugun()
    odul = 0
    if s["n"] in SERI_ODUL:
        odul = int(SERI_ODUL[s["n"]] * min(carpan(), 2.0))
        ver(uid, odul)
    isaretle()
    return s["n"], odul


def hedef_say(uid):
    """Her mesajda çağrılır. Hedef geçilince ödül alacakların listesini döner (yalnız bir kez)."""
    h = veri["hedef"]
    if h["gun"] != bugun():
        h["dun"] = h["say"] if h["gun"] else 0
        h["gun"], h["say"], h["tamam"], h["kisi"] = bugun(), 0, False, {}
        h["hedef"] = max(HEDEF_MIN, int(h["dun"] * 1.1))
    h["say"] += 1
    h["kisi"][str(uid)] = h["kisi"].get(str(uid), 0) + 1
    isaretle()
    if h["say"] >= h["hedef"] and not h["tamam"]:
        h["tamam"] = True
        return [int(u) for u, n in h["kisi"].items() if n >= HEDEF_KISI_MIN_MESAJ]
    return []


# ======================================================================= otomatik olaylar
def aktif_kanal(g):
    try:
        ch = m("v41").kanal_sec(g)
    except Exception:
        return None
    if ch is None or not ch.last_message_id:
        return None
    yas = (discord.utils.utcnow() - discord.utils.snowflake_time(ch.last_message_id)).total_seconds()
    return ch if yas <= AKTIF_DK * 60 else None


class YagmurView(discord.ui.View):
    def __init__(self, miktar):
        super().__init__(timeout=600)
        self.miktar, self.alan, self.mesaj = miktar, None, None

    @discord.ui.button(label="Topla!", emoji="🪙", style=discord.ButtonStyle.success)
    async def topla(self, interaction, button):
        if self.alan is not None:
            return await interaction.response.send_message("😢 Biri senden önce topladı.", ephemeral=True)
        self.alan = interaction.user.id
        self.stop()
        ver(interaction.user.id, self.miktar)
        _s48("yagmur", interaction.user.id)
        e = discord.Embed(title="🪙 Altın yağmuru bitti", color=0xFFCC00,
                          description=f"{interaction.user.mention} en hızlı davrandı ve **{para(self.miktar)} 🪙** kazandı!")
        await interaction.response.edit_message(embed=e, view=None)

    async def on_timeout(self):
        if self.alan is None and self.mesaj is not None:
            try:
                await self.mesaj.edit(content=None, embed=discord.Embed(title="🪙 Altın yağmuru kimse almadan bitti", color=0xFFCC00), view=None)
            except discord.HTTPException:
                pass


async def olay_gonder(ch, tur=None):
    tur = tur or random.choice(["yagmur", "yagmur", "hazine"])
    c = carpan()
    try:
        if tur == "yagmur":
            miktar = int(random.randint(*YAGMUR) * c)
            v = YagmurView(miktar)
            e = discord.Embed(title="🪙 ALTIN YAĞMURU!", color=0xFFCC00,
                              description=f"Gökyüzünden **{para(miktar)} 🪙** düştü! İlk basan alır 👇" + (f"\n{etkinlik_yazi()}" if c > 1 else ""))
            v.mesaj = await ch.send(embed=e, view=v)
        else:
            kelime = random.choice(KELIMELER)
            miktar = int(random.randint(*HAZINE) * c)
            HAZINELER[ch.id] = (kelime, miktar, time.time() + 300)
            e = discord.Embed(title="🗺️ HAZİNE AVI!", color=0xFFCC00,
                              description=f"Gizli kelime: **`{kelime}`**\nBu kanala **ilk yazan** **{para(miktar)} 🪙** kazanır! (5 dakika)")
            await ch.send(embed=e)
        return True
    except (discord.Forbidden, discord.HTTPException) as ex:
        print(f"v47 olay gönderilemedi ({ch.guild.name}): {ex!r}")
        return False


def _s48(tur, uid):
    try:
        sys.modules["v48"].say(uid, tur)
    except Exception:
        pass


async def olay_dongusu(bot):
    await bot.wait_until_ready()
    if not veri["son"]["olay"]:
        veri["son"]["olay"] = time.time() + random.uniform(*OLAY_ARA)
    while True:
        try:
            await asyncio.sleep(90)
            saat = datetime.datetime.now(TR).hour
            if not veri["son"].get("oto") or time.time() < veri["son"]["olay"] or not (OLAY_SAAT[0] <= saat < OLAY_SAAT[1]):
                continue
            adaylar = [c for c in (aktif_kanal(g) for g in bot.guilds) if c is not None]
            random.shuffle(adaylar)
            tur = random.choice(["yagmur", "yagmur", "hazine"])
            for ch in adaylar[:1 if tur == "yagmur" else OLAY_SUNUCU]:   # altın yağmuru tek sunucuda
                await olay_gonder(ch, tur)
                await asyncio.sleep(2)
            veri["son"]["olay"] = time.time() + random.uniform(*OLAY_ARA)
            isaretle()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"v47 olay döngüsü hatası: {e!r}")


# ======================================================================= komutlar
class V47Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, mesaj):
        if mesaj.author.bot or mesaj.guild is None:
            return
        uid = mesaj.author.id
        h = HAZINELER.get(mesaj.channel.id)
        if h:
            kelime, miktar, bitis = h
            if time.time() > bitis:
                HAZINELER.pop(mesaj.channel.id, None)
            elif mesaj.content.strip().lower() == kelime:
                HAZINELER.pop(mesaj.channel.id, None)
                ver(uid, miktar)
                _s48("hazine", uid)
                try:
                    await mesaj.reply(f"🗺️ **Hazineyi buldun!** +**{para(miktar)} 🪙**", mention_author=False)
                except discord.HTTPException:
                    pass
        n, odul = seri_isle(uid)
        if odul:
            try:
                await mesaj.reply(f"🔥 **{n} günlük seri!** Ödül: **+{para(odul)} 🪙**", mention_author=False)
            except discord.HTTPException:
                pass
        alacak = hedef_say(uid)
        if alacak:
            c = min(carpan(), 2.0)
            for u in alacak:
                ver(u, HEDEF_ODUL * c)
            if not veri["son"].get("oto"):
                return
            try:
                await mesaj.channel.send(f"🎉 **Topluluk hedefi tamamlandı!** Bugün en az {HEDEF_KISI_MIN_MESAJ} mesaj yazan **{len(alacak)} kişiye** "
                                         f"**+{para(HEDEF_ODUL * c)} 🪙** yattı. Hedef: {para(veri['hedef']['hedef'])} mesaj.")
            except discord.HTTPException:
                pass

    @commands.command(name="saatlik")
    async def saatlik(self, ctx):
        """⏰ Saatte bir altın bonusu al"""
        uid = str(ctx.author.id)
        kalan = veri["saatlik"].get(uid, 0) + 3600 - time.time()
        if kalan > 0:
            return await ctx.send(f"⏳ Bir sonraki saatlik bonusun <t:{int(time.time() + kalan)}:R>.")
        miktar = int(random.randint(*SAATLIK) * carpan() * prem(ctx.author.id))
        veri["saatlik"][uid] = time.time()
        ver(ctx.author.id, miktar)
        isaretle()
        await ctx.send(f"⏰ **+{para(miktar)} 🪙** saatlik bonus! " + etkinlik_yazi())

    @commands.command(name="kasa", aliases=["gunlukkasa"])
    async def kasa(self, ctx):
        """🎁 Günlük bedava kasa: altın, XP katlayıcı ya da ek yapay zeka hakkı çıkar"""
        uid = str(ctx.author.id)
        if veri["kasa"].get(uid) == bugun():
            return await ctx.send("📦 Bugünkü kasanı zaten açtın, yarın tekrar gel.")
        veri["kasa"][uid] = bugun()
        ek = premium_kasa(ctx.author.id)
        if ek:
            await ctx.send(ek)
        _s48("kasa", ctx.author.id)
        isaretle()
        c = carpan() * prem(ctx.author.id)
        r = random.random()
        v45 = m("v45")
        if r < 0.70:
            n = int(random.randint(500, 2500) * c)
            ver(ctx.author.id, n)
            yazi = f"🪙 **{para(n)}** altın"
        elif r < 0.85:
            n = int(random.randint(3000, 6000) * c)
            ver(ctx.author.id, n)
            yazi = f"💰 **{para(n)}** altın (büyük ödül!)"
        elif r < 0.93:
            e = v45.env(ctx.author.id)
            e["kredi"]["ai"] = e["kredi"].get("ai", 0) + 5
            v45.isaretle()
            yazi = "🤖 **+5 ek yapay zeka hakkı**"
        elif r < 0.98:
            e = v45.env(ctx.author.id)
            if v45.booster_ver(e, 2, 3600):
                v45.isaretle()
                yazi = "⚡ **XP x2 (1 saat)**"
            else:
                n = int(2000 * c)
                ver(ctx.author.id, n)
                yazi = f"🪙 **{para(n)}** altın"
        else:
            n = int(15000 * c)
            ver(ctx.author.id, n)
            yazi = f"🎰 **JACKPOT! {para(n)}** altın"
        await ctx.send(f"🎁 {ctx.author.mention} kasayı açtı: {yazi}", allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="seri", aliases=["girisserisi"])
    async def seri(self, ctx):
        """🔥 Günlük giriş serin ve sıradaki ödüller"""
        s = veri["seri"].get(str(ctx.author.id), {"n": 0, "son": ""})
        aktif = s["son"] in (bugun(), dun())
        n = s["n"] if aktif else 0
        sonraki = next((g for g in sorted(SERI_ODUL) if g > n), None)
        satir = " • ".join(f"{g}. gün **{para(o)}**" for g, o in SERI_ODUL.items())
        await ctx.send(f"🔥 Serin: **{n} gün**" + (f" (bugün yazdın ✅)" if s["son"] == bugun() else " (bugün yaz, seri sürsün)")
                       + (f"\nSıradaki ödül: **{sonraki}. gün** ({para(SERI_ODUL[sonraki])} 🪙)" if sonraki else "\nTüm seri ödüllerini aldın! 👑")
                       + f"\nÖdüller: {satir}")

    @commands.command(name="etkinlikmod", usage="<çarpan 2-5> <saat> [ad] | kapat")
    @commands.is_owner()
    async def etkinlikmod(self, ctx, carpan_: str = "", saat: int = 0, *, ad: str = ""):
        """🎉 (Bot sahibi) Tüm sunucularda x2-x5 altın etkinliği başlat/durdur (hafta sonu zaten otomatik x2)"""
        if carpan_.lower() in ("kapat", "kapa", "bitir"):
            veri["mod"] = {"c": 1, "bitis": 0, "ad": ""}
            isaretle()
            return await ctx.send("🔕 Etkinlik kapatıldı.")
        try:
            c = float(carpan_.replace(",", "."))
        except ValueError:
            return await ctx.send(f"Kullanım: `td!etkinlikmod <çarpan> <saat> [ad]` • `td!etkinlikmod kapat`\nŞu an: {etkinlik_yazi() or 'etkinlik yok'}")
        if not (1.5 <= c <= 5 and 1 <= saat <= 168):
            return await ctx.send("❌ Çarpan 1,5–5, süre 1–168 saat olmalı.")
        veri["mod"] = {"c": c, "bitis": time.time() + saat * 3600, "ad": ad[:40] or "Altın etkinliği"}
        isaretle()
        await ctx.send(f"✅ {etkinlik_yazi()} başladı. Pasif kazanç, görev, saatlik, kasa, yağmur ve hazine ödülleri etkilenir.")

    @commands.command(name="otoolay", usage="[ac|kapat]")
    @commands.is_owner()
    async def otoolay(self, ctx, durum: str = ""):
        """🤖 (Bot sahibi) Otomatik olayları (yağmur, hazine, boss, duyurular) aç/kapat. Kapalıyken gizli test yapılır"""
        if durum.lower() in ("ac", "aç", "on"):
            veri["son"]["oto"] = True
        elif durum.lower() in ("kapat", "kapa", "off"):
            veri["son"]["oto"] = False
        isaretle()
        await ctx.send(f"🤖 Otomatik olaylar: **{'AÇIK' if veri['son'].get('oto') else 'KAPALI'}** (`td!otoolay ac|kapat`)")

    @commands.command(name="altinyagmuru", aliases=["yagmurtest"])
    @commands.is_owner()
    async def altinyagmuru(self, ctx, tur: str = ""):
        """🪙 (Bot sahibi) Bu kanala hemen altın yağmuru ya da hazine avı düşür (test)"""
        await olay_gonder(ctx.channel, "hazine" if tur.lower().startswith("h") else "yagmur")


async def kur(bot, g):
    yukle()
    G["bot"] = bot
    await bot.add_cog(V47Cog(bot))
    bot._v47_kayit = asyncio.create_task(kaydet_dongusu())
    bot._v47_olay = asyncio.create_task(olay_dongusu(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🪙 Altın Etkinlikleri (v5.0)"] = [
            "Otomatik: 🪙 altın yağmuru ve 🗺️ hazine avı (aktif sohbetlere kendiliğinden düşer), 🎉 hafta sonu x2 altın, 🎁 seviye kilometre taşları (5/10/25/50/75/100), 🎯 topluluk hedefi",
            "`saatlik` Saatlik bonus  •  `kasa` Günlük kasa  •  `seri` Giriş serisi ödülleri (3/7/14/30/60/100. gün)",
            "`etkinlikmod <çarpan> <saat> [ad]` / `kapat` (sahip) x2-x5 etkinlik  •  `altinyagmuru [hazine]` (sahip) hemen düşür",
        ]
