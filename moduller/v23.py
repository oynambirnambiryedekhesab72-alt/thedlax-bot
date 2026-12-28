# -*- coding: utf-8 -*-
"""
THEDLAX BOT v2.3 - Animasyonlu emoji sistemi

Developer Portal > Uygulaman > Emojis bölümüne yüklediğin td_*.gif dosyalarını (emoji_uret.py üretir)
botun tüm mesajlarında otomatik kullanır. Hiçbir komutu tek tek değiştirmek gerekmez:
bot bir mesaj gönderirken ❤️ 🪙 🔥 🎉 ✅ ❌ gibi sıradan emojileri, yüklediğin animasyonlu karşılıklarıyla değiştirir.
Yüklenmemiş emojiler olduğu gibi kalır, yani hiçbir şey bozulmaz.

Komutlar:  emojidurum  (hangi emojiler yüklü?)   emojiyenile  (yeni yüklediklerini hemen al)
"""
import os
import re
import json
import asyncio

import discord
from discord.ext import commands

# sıradan emoji -> uygulama emojisi adı
EMOJI_HARITA = {
    "td_ask": ["❤️", "❤", "💘", "💖", "💗", "💞", "💓", "💕"],
    "td_para": ["🪙", "💰"],
    "td_elmas": ["💎"],
    "td_yildiz": ["⭐", "🌟"],
    "td_ates": ["🔥"],
    "td_nota": ["🎵", "🎶"],
    "td_balik": ["🎣", "🐟", "🐠"],
    "td_kazma": ["⛏️", "⛏"],
    "td_kilic": ["⚔️", "⚔", "🗡️"],
    "td_kalkan": ["🛡️", "🛡"],
    "td_onay": ["✅", "✔️"],
    "td_hata": ["❌"],
    "td_kutlama": ["🎉", "🎊"],
    "td_pasta": ["🎂"],
    "td_hediye": ["🎁"],
    "td_tac": ["👑"],
    "td_zil": ["🔔"],
    "td_uyari": ["⚠️", "⚠"],
    "td_saat": ["⏰", "🕘", "⏳", "⌛"],
    "td_buyu": ["✨"],
    "td_youtube": ["📺"],
    "td_kupa": ["🏆"],
    "td_roket": ["🚀"],
    "td_yukleme": ["🔄"],
}

DURUM = {"var": {}, "regex": None, "harita": {}, "yamali": False}
MISSING = discord.utils.MISSING
GIF_KLASOR = os.path.abspath("emoji_gif")
try:
    with open(os.path.join(GIF_KLASOR, "harita.json"), "r", encoding="utf-8") as _f:
        EMOJI_HARITA.update(json.load(_f))      # botla gelen ek animasyonlu emojiler (emoji_gif klasörü)
except Exception as _e:
    print(f"Ek emoji haritası okunamadı: {_e!r}")


def yenile_regex():
    harita = {}
    for ad, simgeler in EMOJI_HARITA.items():
        kod = DURUM["var"].get(ad)
        if kod:
            for s in simgeler:
                harita[s] = kod
    DURUM["harita"] = harita
    if harita:
        anahtarlar = sorted(harita, key=len, reverse=True)
        DURUM["regex"] = re.compile("|".join(re.escape(a) for a in anahtarlar))
    else:
        DURUM["regex"] = None


def metin_cevir(t, limit):
    if not isinstance(t, str) or not t or DURUM["regex"] is None:
        return t
    yeni = DURUM["regex"].sub(lambda m: DURUM["harita"][m.group(0)], t)
    return yeni if len(yeni) <= limit else t        # sınırı aşıyorsa değiştirme


def embed_cevir(e):
    if not isinstance(e, discord.Embed):
        return e
    if e.title:
        e.title = metin_cevir(e.title, 256)
    if e.description:
        e.description = metin_cevir(e.description, 4096)
    for i, f in enumerate(list(e.fields)):
        e.set_field_at(i, name=metin_cevir(f.name, 256), value=metin_cevir(f.value, 1024), inline=f.inline)
    return e


def kw_cevir(kw):
    if DURUM["regex"] is None:
        return
    if isinstance(kw.get("content"), str):
        kw["content"] = metin_cevir(kw["content"], 2000)
    if kw.get("embed") not in (None, MISSING):
        embed_cevir(kw["embed"])
    if isinstance(kw.get("embeds"), (list, tuple)):
        for e in kw["embeds"]:
            embed_cevir(e)


def yama_uygula():
    """Gönderme / düzenleme fonksiyonlarını bir kez sarmalar."""
    if DURUM["yamali"]:
        return
    DURUM["yamali"] = True

    orj_send = discord.abc.Messageable.send

    async def send(self, content=None, **kw):
        try:
            if isinstance(content, str):
                content = metin_cevir(content, 2000)
            kw_cevir(kw)
        except Exception as e:
            print(f"Emoji dönüştürme hatası: {e!r}")
        return await orj_send(self, content, **kw)
    discord.abc.Messageable.send = send

    def duzenleme_sar(sinif, ad):
        orj = getattr(sinif, ad)

        async def yeni(self, *a, **kw):
            try:
                kw_cevir(kw)
            except Exception as e:
                print(f"Emoji dönüştürme hatası: {e!r}")
            return await orj(self, *a, **kw)
        setattr(sinif, ad, yeni)

    duzenleme_sar(discord.Message, "edit")
    duzenleme_sar(discord.Interaction, "edit_original_response")
    duzenleme_sar(discord.InteractionResponse, "edit_message")

    orj_sm = discord.InteractionResponse.send_message

    async def send_message(self, content=None, **kw):
        try:
            if isinstance(content, str):
                content = metin_cevir(content, 2000)
            kw_cevir(kw)
        except Exception as e:
            print(f"Emoji dönüştürme hatası: {e!r}")
        return await orj_sm(self, content, **kw)
    discord.InteractionResponse.send_message = send_message


class EmojiSistemi(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.gorev = None

    def cog_unload(self):
        if self.gorev:
            self.gorev.cancel()

    async def yenile(self):
        try:
            liste = await self.bot.fetch_application_emojis()
        except AttributeError:
            print("Emoji sistemi: discord.py sürümü uygulama emojilerini desteklemiyor (2.5+ gerekli).")
            return -1
        except discord.HTTPException as e:
            print(f"Emoji sistemi: emojiler alınamadı: {e!r}")
            return -1
        DURUM["var"] = {e.name: str(e) for e in liste if e.name.startswith("td_")}
        yenile_regex()
        return len(DURUM["var"])

    async def eksik_yukle(self, en_cok=130):
        """emoji_gif klasöründeki GIF'lerden Discord'a yüklenmemiş olanları uygulama emojisi olarak yükler."""
        try:
            dosyalar = sorted(f for f in os.listdir(GIF_KLASOR) if f.endswith(".gif"))
        except OSError:
            return 0
        yuklenen = 0
        for f in dosyalar:
            ad = f[:-4]
            if ad in DURUM["var"] or yuklenen >= en_cok:
                continue
            try:
                with open(os.path.join(GIF_KLASOR, f), "rb") as fh:
                    veri = fh.read()
                await self.bot.create_application_emoji(name=ad, image=veri)
                yuklenen += 1
            except discord.HTTPException as e:
                print(f"Emoji yüklenemedi ({ad}): {str(e)[:120]}")
                if getattr(e, "status", 0) == 429:
                    break
            except Exception as e:
                print(f"Emoji yüklenemedi ({ad}): {e!r}")
                break
            await asyncio.sleep(3)
        if yuklenen:
            print(f"Emoji sistemi: {yuklenen} yeni emoji yüklendi.")
        return yuklenen

    async def dongu(self):
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            try:
                n = await self.yenile()
                if n >= 0:
                    print(f"Emoji sistemi: {n} animasyonlu emoji bulundu.")
                    if await self.eksik_yukle() > 0:
                        n = await self.yenile()
                        print(f"Emoji sistemi: yükleme sonrası {n} animasyonlu emoji.")
            except asyncio.CancelledError:
                raise
            except Exception as e:
                print(f"Emoji sistemi hatası: {e!r}")
            await asyncio.sleep(3600)

    @commands.hybrid_command(name="emojidurum", aliases=["emojilerim"])
    @commands.has_permissions(manage_guild=True)
    async def emojidurum(self, ctx):
        """Hangi animasyonlu emojiler yüklü, hangileri eksik (yetkili)"""
        yuklu = [ad for ad in EMOJI_HARITA if ad in DURUM["var"]]
        eksik = [ad for ad in EMOJI_HARITA if ad not in DURUM["var"]]
        metin = f"🎨 **Animasyonlu emojiler:** {len(yuklu)}/{len(EMOJI_HARITA)} yüklü\n"
        if yuklu:
            metin += "**Yüklü:** " + " ".join(DURUM["var"][a] for a in yuklu) + "\n"
        if eksik:
            metin += "**Eksik (Developer Portal'a yükle):** " + ", ".join(f"`{a}`" for a in eksik)
        else:
            metin += "Hepsi tamam!"
        await ctx.send(metin[:2000])

    @commands.hybrid_command(name="emojiyenile")
    @commands.has_permissions(manage_guild=True)
    async def emojiyenile(self, ctx):
        """Developer Portal'a yeni yüklediğin emojileri hemen al (yetkili)"""
        n = await self.yenile()
        if n < 0:
            return await ctx.send("❌ Emojiler alınamadı. Konsoldaki 'Emoji sistemi' satırına bak.")
        await ctx.send(f"✅ {n} animasyonlu emoji bulundu. Detay için `td!emojidurum`")


async def kur(bot, g):
    yama_uygula()
    cog = EmojiSistemi(bot)
    await bot.add_cog(cog)
    cog.gorev = asyncio.create_task(cog.dongu())
    g["EK_KATEGORILER"]["🎨 Animasyonlu Emoji"] = [
        "`emojidurum` Hangi animasyonlu emojiler yüklü  •  `emojiyenile` Yeni yüklediklerini hemen al",
        "Emojileri Developer Portal > Emojis bölümüne yüklemen yeterli, bot mesajlarda kendisi kullanır.",
    ]
