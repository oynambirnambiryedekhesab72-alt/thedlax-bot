# -*- coding: utf-8 -*-
"""
THEDLAX BOT v5.0 - Sürüm notları kanalı: sürüm değişince (SURUM) yenilikler "sürüm-notları" kanalına otomatik yazılır.
Kanal: bot sahibinin sunucusunda adı "sürüm notları" olan kanal otomatik bulunur, istersen td!surumnotkanal #kanal ile sen gösterirsin.
Veri: veri_v58.json
"""
import os
import sys
import json
import asyncio
import datetime
import types

import discord
from discord.ext import commands

DOSYA = "veri_v58.json"
TR = datetime.timezone(datetime.timedelta(hours=3))
veri = {"son": "", "kanallar": [], "gonderilen": {}}


def yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            v = json.load(f)
        for k in veri:
            if type(v.get(k)) is type(veri[k]):
                veri[k] = v[k]
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        print(f"v58 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
    except OSError as e:
        print(f"v58 verisi kaydedilemedi: {e!r}")


def sade(ad):
    tablo = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    return "".join(ch for ch in ad.translate(tablo).lower() if ch.isalnum())


def ana():
    return sys.modules["__main__"]


def notlar_embed(surum, eski=None):
    degisiklik = getattr(ana(), "DEGISIKLIKLER", "")
    ilk = degisiklik.split("\n")[0]
    govde = ilk.split(":", 1)[1].strip() if ":" in ilk else ilk
    maddeler = [x.strip(" •") for x in govde.split(" • ") if x.strip(" •")] if " • " in govde else [govde]
    e = discord.Embed(title=f"📝 THEDLAX-BOT v{surum} sürüm notları", color=0xFFCC00,
                      description="\n".join(f"▸ {x}" for x in maddeler)[:4000])
    if eski and eski != surum:
        e.add_field(name="🏷️ Sürüm", value=f"`v{eski}` → `v{surum}`", inline=True)
    e.add_field(name="🗓️ Tarih", value=datetime.datetime.now(TR).strftime("%d.%m.%Y %H:%M"), inline=True)
    e.set_footer(text="Tüm komutlar için: td!yardim • Sürüm bilgisi: td!surum")
    return e


async def kanallari_bul(bot):
    """Ayarlı kanallar + bot sahibinin sunucularında adı 'sürüm notları' olan kanallar."""
    sonuc = []
    gorulen = set()
    for cid in veri["kanallar"]:
        ch = bot.get_channel(int(cid))
        if ch is not None and ch.id not in gorulen:
            gorulen.add(ch.id)
            sonuc.append(ch)
    for g in bot.guilds:
        try:
            sahip = await bot.is_owner(types.SimpleNamespace(id=g.owner_id))
        except Exception:
            sahip = False
        if not sahip:
            continue
        for ch in g.text_channels:
            ad = sade(ch.name)
            if ("surum" in ad and "not" in ad) and ch.id not in gorulen:
                gorulen.add(ch.id)
                sonuc.append(ch)
    return sonuc


async def yaz(bot, surum, eski=None):
    gitti = 0
    for ch in await kanallari_bul(bot):
        try:
            await ch.send(embed=notlar_embed(surum, eski), allowed_mentions=discord.AllowedMentions.none())
            gitti += 1
        except (discord.Forbidden, discord.HTTPException) as e:
            print(f"v58: {ch.id} kanalına yazılamadı: {str(e)[:100]}")
        await asyncio.sleep(1)
    return gitti


class V58Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.basladi = False

    @commands.Cog.listener()
    async def on_ready(self):
        if self.basladi:
            return
        self.basladi = True
        await asyncio.sleep(100)
        try:
            surum = getattr(ana(), "SURUM", None)
            if not surum or veri["son"] == surum:
                return
            eski = veri["son"] or None
            n = await yaz(self.bot, surum, eski)
            if n:                                  # kanal bulunamazsa bir sonraki açılışta tekrar dener
                veri["son"] = surum
                kaydet()
            print(f"v58: sürüm notu v{surum} {n} kanala yazıldı.")
        except Exception as ex:
            print(f"v58 hatası: {ex!r}")

    @commands.command(name="surumnotkanal", usage="[#kanal | kaldir | gonder]")
    @commands.is_owner()
    async def surumnotkanal(self, ctx, secim: str = ""):
        """(Bot sahibi) Sürüm notlarının yazılacağı kanalı ayarla; `gonder` güncel notu hemen yazar"""
        s = secim.lower()
        if s == "gonder":
            n = await yaz(self.bot, getattr(ana(), "SURUM", "?"))
            return await ctx.send(f"📝 Sürüm notu {n} kanala yazıldı." if n else "❌ Uygun kanal bulunamadı. `td!surumnotkanal #kanal` yaz.")
        if s in ("kaldir", "kaldır", "sifirla", "sıfırla"):
            veri["kanallar"].clear()
            kaydet()
            return await ctx.send("✅ Ayarlı kanallar silindi (adı \"sürüm notları\" olan kanallar yine otomatik bulunur).")
        if secim:
            try:
                kanal = await commands.TextChannelConverter().convert(ctx, secim)
            except commands.BadArgument:
                return await ctx.send("❌ Kanalı bulamadım. Örnek: `td!surumnotkanal #sürüm-notları`")
            if kanal.id not in veri["kanallar"]:
                veri["kanallar"].append(kanal.id)
            kaydet()
        bulunan = await kanallari_bul(self.bot)
        await ctx.send("📝 **Sürüm notu kanalları:** " + (", ".join(c.mention for c in bulunan) if bulunan else "yok") +
                       "\n`td!surumnotkanal #kanal` • `kaldir` • `gonder` (güncel notu şimdi yaz)")


async def kur(bot, g):
    yukle()
    await bot.add_cog(V58Cog(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["📝 Sürüm notları (sahip)"] = ["`surumnotkanal [#kanal|gonder]` Sürüm notları kanalı"]
