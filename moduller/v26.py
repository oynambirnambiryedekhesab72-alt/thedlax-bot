# -*- coding: utf-8 -*-
"""
THEDLAX BOT v2.6 - Topluluk modülü

  1) Log sistemi      : kategorili log kanalları (mesaj, üye, ses, rol, sunucu, mod, dm, komut, davet, mapus, modmail),
                        DM logu, denetim kaydı (kim yaptı), eski log'ları da kategoriye yönlendirir
  2) Davet takibi     : kim kimi davet etti, sıralama, rol/para ödülü
  3) Starboard        : ⭐ alan mesajlar en iyiler kanalına düşer
  4) ModMail          : üye bota DM atar, yetkililere özel kanal açılır
  5) Mapushane        : mapusat / tahliye, rolleri geri verir, süreli ceza
  6) İstatistik       : td!istatistik (hareketli GIF grafik)
  7) Oyunlar          : adam asmaca, kelime zinciri, sayı sayma
  8) Yönetim          : kademeli uyarı cezası, tekrarlayan duyuru, çalma listesi, şarkı sözü, AI kişilik modları
  9) Bot köprüsü      : başka botlarla (izin verdiğin) kanal üzerinden konuşma
 10) td!panel         : sayfalı, butonlu yeni yönetici paneli (log, mapushane, topluluk, oyunlar, bot durumu)

Veri: veri_v26.json (otomatik yedeğe girer, çünkü veri*.json)
"""
import io
import os
import re
import sys
import copy
import json
import time
import random
import asyncio
import datetime
import traceback
from datetime import timedelta, timezone
from typing import Optional

import discord
from discord.ext import commands

from v15 import eko, eko_ekle, NO_PING

try:
    from PIL import Image, ImageDraw, ImageFont
    PIL_VAR = True
except Exception:
    PIL_VAR = False

DOSYA = "veri_v26.json"
TR = timezone(timedelta(hours=3))
G = {}
veri = {"s": {}, "stat": {}, "genel": {}}
kirli = False

VARSAYILAN = {
    "log": {"kanallar": {}, "kapali": []},
    "mm": {"acik": False, "kategori": None, "rol": None, "engel": [], "kanallar": {}},
    "davet": {"acik": True, "sayac": {}, "kim": {}, "oduller": [], "para": 0},
    "star": {"acik": False, "kanal": None, "esik": 3, "kayit": {}},
    "mapus": {"rol": None, "kanal": None, "kayitlar": {}},
    "ceza": {"acik": False, "basamak": {}},
    "duyuru": [],
    "zincir": {"kanal": None, "son": "", "kullanilan": [], "son_kisi": 0, "uzunluk": 0, "rekor": 0},
    "sayma": {"kanal": None, "sayi": 0, "son_kisi": 0, "rekor": 0},
    "kisilik": "normal",
    "bot": {"kanal": None, "botlar": [], "acik": False, "dongu": True, "bekle": 40, "saatlik": 10},
}


def _doldur(hedef, varsayilan):
    for k, v in varsayilan.items():
        if k not in hedef:
            hedef[k] = copy.deepcopy(v)
        elif isinstance(v, dict) and isinstance(hedef[k], dict):
            _doldur(hedef[k], v)
    return hedef


def sg(gid):
    return _doldur(veri["s"].setdefault(str(gid), {}), VARSAYILAN)


def isaretle26():
    global kirli
    kirli = True


def yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            v = json.load(f)
    except FileNotFoundError:
        return
    except Exception as e:
        print(f"v26 verisi okunamadı: {e!r}")
        return
    for k in veri:
        if isinstance(v.get(k), dict):
            veri[k] = v[k]


def kaydet():
    global kirli
    gecici = DOSYA + ".tmp"
    try:
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        kirli = False
    except Exception as e:
        print(f"v26 verisi kaydedilemedi: {e!r}")


def bugun():
    return datetime.datetime.now(TR).strftime("%Y-%m-%d")


async def yetkili_mi(ctx, izin="manage_guild"):
    try:
        if await ctx.bot.is_owner(ctx.author):
            return True
    except Exception:
        pass
    p = getattr(ctx.author, "guild_permissions", None)
    return bool(p and (p.administrator or getattr(p, izin, False)))


async def sahip_mi(bot, kisi):
    try:
        return await bot.is_owner(kisi)
    except Exception:
        return False


async def hata(bot, e, nerede):
    """Hata raporunu v25'in hata bildirimine yollar (yoksa konsola yazar)."""
    try:
        m = sys.modules.get("v25")
        if m is not None:
            await m.hata_raporla(bot, e, nerede)
        else:
            traceback.print_exception(type(e), e, e.__traceback__)
    except Exception:
        pass


def kisa(metin, n=1000):
    metin = str(metin or "")
    return metin if len(metin) <= n else metin[: n - 1] + "…"


def prefixler():
    return tuple(G.get("PREFIXLER") or ("td!", "td/"))


def tr_kucuk(metin):
    return metin.replace("I", "ı").replace("İ", "i").lower()


# ======================================================================
# 1) LOG SİSTEMİ
# ======================================================================
LOG_KAT = {
    "mesaj": ("Mesaj logu", "💬"), "uye": ("Üye logu", "👥"), "ses": ("Ses logu", "🎙️"),
    "rol": ("Rol logu", "🏷️"), "sunucu": ("Sunucu logu", "🏰"), "mod": ("Moderasyon logu", "🔨"),
    "dm": ("DM logu", "📩"), "komut": ("Komut logu", "⌨️"), "davet": ("Davet logu", "🔗"),
    "mapus": ("Mapushane logu", "⛓️"), "mm": ("ModMail logu", "📨"),
}

# eski log() çağrılarının başlığına bakıp kategoriye yönlendirir (anahtar küçük harf)
BASLIK_KAT = [
    ("mesaj", "mesaj"), ("üye katıldı", "uye"), ("üye ayrıldı", "uye"), ("roller değişti", "rol"),
    ("rol ", "rol"), ("kanal", "sunucu"), ("ses ", "ses"), ("ses", "ses"),
]


def kat_bul(baslik):
    b = (baslik or "").lower()
    for anahtar, kat in BASLIK_KAT:
        if anahtar in b:
            return kat
    return "mod"          # susturma, yasak, otomod ihlalleri...


def ana_log_kanali(guild):
    m = sys.modules.get("v15")
    try:
        return m.ayar.get(guild.id, {}).get("log")
    except Exception:
        return None


async def log26(guild, kat, baslik, aciklama="", renk=None, alanlar=None):
    """Kategorinin kanalına log atar; kanal ayarlı değilse eski ana log kanalına düşer."""
    try:
        d = sg(guild.id)["log"]
        if kat in d["kapali"]:
            return
        kid = d["kanallar"].get(kat) or ana_log_kanali(guild)
        if not kid:
            return
        kanal = guild.get_channel(kid)
        if kanal is None:
            return
        e = discord.Embed(title=kisa(baslik, 250), description=kisa(aciklama, 4000),
                          color=renk or 0x5865F2, timestamp=discord.utils.utcnow())
        for ad, deger in (alanlar or [])[:20]:
            e.add_field(name=kisa(ad, 250), value=kisa(deger, 1000) or "-", inline=False)
        await kanal.send(embed=e, allowed_mentions=NO_PING)
    except (discord.HTTPException, discord.Forbidden):
        pass
    except Exception as ex:
        print(f"log26 hatası: {ex!r}")


async def log_yonlendir(guild, baslik, aciklama, renk=None, alanlar=None):
    """v15.log yerine geçer: eski loglar da kategorili kanala gider."""
    await log26(guild, kat_bul(baslik), baslik, aciklama, renk, alanlar)


async def log_kanallarini_kur(guild):
    d = sg(guild.id)["log"]
    ow = {guild.default_role: discord.PermissionOverwrite(view_channel=False),
          guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True)}
    kategori = discord.utils.get(guild.categories, name="📜 LOGLAR")
    if kategori is None:
        kategori = await guild.create_category("📜 LOGLAR", overwrites=ow, reason="v2.6 log kurulumu")
    yeni = 0
    for k, (ad, emoji) in LOG_KAT.items():
        mevcut = d["kanallar"].get(k)
        if mevcut and guild.get_channel(mevcut):
            continue
        ch = await guild.create_text_channel(f"{k}-log", category=kategori, overwrites=ow, topic=f"{emoji} {ad}",
                                             reason="v2.6 log kurulumu")
        d["kanallar"][k] = ch.id
        yeni += 1
        if k == "dm" and not veri["genel"].get("dm_kanal"):
            veri["genel"]["dm_kanal"] = ch.id
        await asyncio.sleep(0.4)
    isaretle26()
    kaydet()
    return f"✅ Log kanalları hazır ({yeni} yeni kanal) → {kategori.mention}. Kanalları sadece yetkililer görür."


def log_embed(guild):
    d = sg(guild.id)["log"]
    satir = []
    for k, (ad, emoji) in LOG_KAT.items():
        durum = "🔴" if k in d["kapali"] else "🟢"
        kid = d["kanallar"].get(k)
        yer = f"<#{kid}>" if kid and guild.get_channel(kid) else ("ana log" if ana_log_kanali(guild) else "**kanal yok**")
        satir.append(f"{durum} {emoji} **{ad}** → {yer}")
    e = discord.Embed(title="📜 Log Sistemi", description="\n".join(satir), color=0x5865F2)
    dm = veri["genel"].get("dm_kanal")
    e.add_field(name="📩 DM logu (genel)", value=f"<#{dm}>" if dm else "ayarlı değil (`td!dmlog #kanal`)", inline=False)
    e.set_footer(text="Kanalları tek seferde kurmak için: Log kanallarını kur butonu / td!logkur")
    return e


class LogCog(commands.Cog, name="Log26"):
    def __init__(self, bot):
        self.bot = bot

    # ---------------- DM logu ----------------
    @commands.Cog.listener()
    async def on_message(self, message):
        if message.guild is not None:
            return
        try:
            kid = veri["genel"].get("dm_kanal")
            if not kid:
                return
            kanal = self.bot.get_channel(kid)
            if kanal is None:
                return
            giden = message.author.id == self.bot.user.id
            kisi = getattr(message.channel, "recipient", None) if giden else message.author
            if kisi is None or kisi.bot:
                return
            if not message.content and not message.attachments and not message.embeds:
                return
            icerik = message.content or ""
            if message.attachments:
                icerik += "\n" + "\n".join(a.url for a in message.attachments)
            if not icerik.strip() and message.embeds:
                icerik = "(embed gönderildi)"
            e = discord.Embed(
                title=f"📤 Bot → {kisi}" if giden else f"📩 {kisi} → Bot",
                description=kisa(icerik, 3900), color=0x57F287 if giden else 0x5865F2,
                timestamp=discord.utils.utcnow())
            e.set_footer(text=f"ID: {kisi.id}")
            e.set_thumbnail(url=kisi.display_avatar.url)
            await kanal.send(embed=e, allowed_mentions=NO_PING)
        except Exception as ex:
            print(f"DM log hatası: {ex!r}")

    # ---------------- Komut logu ----------------
    @commands.Cog.listener()
    async def on_command_completion(self, ctx):
        if ctx.guild is None or ctx.command is None:
            return
        yazi = (ctx.message.content if ctx.message and ctx.message.content else ctx.command.qualified_name)
        await log26(ctx.guild, "komut", "⌨️ Komut kullanıldı",
                    f"{ctx.author.mention} → `{kisa(yazi, 200)}`\n{getattr(ctx.channel, 'mention', '')}", 0x95A5A6)

    # ---------------- Mesaj ----------------
    @commands.Cog.listener()
    async def on_message_delete(self, message):
        if message.guild is None or message.author.bot or not message.attachments:
            return
        await log26(message.guild, "mesaj", "🖼️ Silinen dosya(lar)",
                    f"{message.author.mention} — {message.channel.mention}", 0xE74C3C,
                    [("Dosyalar", "\n".join(a.url for a in message.attachments))])

    @commands.Cog.listener()
    async def on_raw_bulk_message_delete(self, payload):
        g = self.bot.get_guild(payload.guild_id) if payload.guild_id else None
        if g is not None:
            await log26(g, "mesaj", "🧹 Toplu mesaj silindi",
                        f"<#{payload.channel_id}> kanalında **{len(payload.message_ids)}** mesaj silindi", 0xE67E22)

    @commands.Cog.listener()
    async def on_guild_channel_pins_update(self, kanal, son):
        await log26(kanal.guild, "mesaj", "📌 Sabit mesajlar güncellendi", kanal.mention, 0xF1C40F)

    # ---------------- Üye ----------------
    @commands.Cog.listener()
    async def on_member_update(self, before, after):
        g = after.guild
        if before.nick != after.nick:
            await log26(g, "uye", "📝 Takma ad değişti", after.mention, 0x3498DB,
                        [("Önce", before.nick or "(yok)"), ("Sonra", after.nick or "(yok)")])
        if before.premium_since != after.premium_since:
            await log26(g, "uye", "💎 Boost " + ("başladı" if after.premium_since else "bitti"), after.mention, 0xF47FFF)

    @commands.Cog.listener()
    async def on_user_update(self, before, after):
        farklar = []
        if before.name != after.name:
            farklar.append(("Kullanıcı adı", f"{before.name} ➜ {after.name}"))
        if getattr(before, "global_name", None) != getattr(after, "global_name", None):
            farklar.append(("Görünen ad", f"{before.global_name or '-'} ➜ {after.global_name or '-'}"))
        if before.avatar != after.avatar:
            farklar.append(("Avatar", "Profil resmi değişti"))
        if not farklar:
            return
        for g in self.bot.guilds:
            if g.get_member(after.id):
                await log26(g, "uye", "🪪 Profil değişti", f"{after.mention} ({after})", 0x3498DB, farklar)

    # ---------------- Ses (giriş/çıkışı v15 yazıyor; burası durum değişimleri) ----------------
    @commands.Cog.listener()
    async def on_voice_state_update(self, uye, before, after):
        if after.channel is None:
            return
        adlar = (("mute", "Sunucu susturması"), ("deaf", "Sunucu sağırlaştırması"), ("self_mute", "Mikrofon"),
                 ("self_deaf", "Kulaklık"), ("self_stream", "Yayın"), ("self_video", "Kamera"))
        satir = []
        for a, ad in adlar:
            b, s = getattr(before, a), getattr(after, a)
            if b != s:
                satir.append(f"{ad}: {'🟢 açıldı' if s else '⚪ kapandı'}")
        if satir and before.channel == after.channel:
            await log26(uye.guild, "ses", "🎚️ Ses durumu", f"{uye.mention} — **{after.channel.name}**\n" + "\n".join(satir), 0x9B59B6)

    # ---------------- Rol ----------------
    @commands.Cog.listener()
    async def on_guild_role_create(self, rol):
        await log26(rol.guild, "rol", "🏷️ Rol oluşturuldu", f"{rol.mention} (`{rol.name}`)", 0x2ECC71)

    @commands.Cog.listener()
    async def on_guild_role_delete(self, rol):
        await log26(rol.guild, "rol", "🗑️ Rol silindi", f"`{rol.name}`", 0xE74C3C)

    @commands.Cog.listener()
    async def on_guild_role_update(self, before, after):
        satir = []
        if before.name != after.name:
            satir.append(f"İsim: `{before.name}` ➜ `{after.name}`")
        if before.color != after.color:
            satir.append(f"Renk: `{before.color}` ➜ `{after.color}`")
        if before.hoist != after.hoist:
            satir.append(f"Ayrı göster: {before.hoist} ➜ {after.hoist}")
        if before.mentionable != after.mentionable:
            satir.append(f"Etiketlenebilir: {before.mentionable} ➜ {after.mentionable}")
        if before.permissions != after.permissions:
            ek = [f"➕ `{n}`" for n, v in after.permissions if v and not getattr(before.permissions, n)]
            ek += [f"➖ `{n}`" for n, v in after.permissions if not v and getattr(before.permissions, n)]
            if ek:
                satir.append("İzinler:\n" + "\n".join(ek[:15]))
        if satir:
            await log26(after.guild, "rol", "🏷️ Rol güncellendi", f"{after.mention}\n" + "\n".join(satir), 0xF1C40F)

    # ---------------- Sunucu ----------------
    @commands.Cog.listener()
    async def on_guild_update(self, before, after):
        satir = []
        if before.name != after.name:
            satir.append(f"İsim: `{before.name}` ➜ `{after.name}`")
        if before.icon != after.icon:
            satir.append("Sunucu ikonu değişti")
        if before.banner != after.banner:
            satir.append("Banner değişti")
        if before.verification_level != after.verification_level:
            satir.append(f"Doğrulama seviyesi: {before.verification_level} ➜ {after.verification_level}")
        if before.afk_channel != after.afk_channel:
            satir.append("AFK kanalı değişti")
        if before.system_channel != after.system_channel:
            satir.append("Sistem mesaj kanalı değişti")
        if satir:
            await log26(after, "sunucu", "🏰 Sunucu ayarları değişti", "\n".join(satir), 0xF1C40F)

    @commands.Cog.listener()
    async def on_guild_channel_update(self, before, after):
        satir = []
        if before.name != after.name:
            satir.append(f"İsim: `{before.name}` ➜ `{after.name}`")
        if getattr(before, "topic", None) != getattr(after, "topic", None):
            satir.append(f"Konu: {kisa(before.topic or '-', 100)} ➜ {kisa(after.topic or '-', 100)}")
        if getattr(before, "slowmode_delay", None) != getattr(after, "slowmode_delay", None):
            satir.append(f"Yavaş mod: {before.slowmode_delay} sn ➜ {after.slowmode_delay} sn")
        if getattr(before, "nsfw", None) != getattr(after, "nsfw", None):
            satir.append(f"NSFW: {before.nsfw} ➜ {after.nsfw}")
        if before.category != after.category:
            satir.append(f"Kategori: {before.category} ➜ {after.category}")
        if before.overwrites != after.overwrites:
            satir.append("Kanal izinleri değişti")
        if satir:
            await log26(after.guild, "sunucu", "🧱 Kanal güncellendi", f"{after.mention}\n" + "\n".join(satir), 0xF1C40F)

    @commands.Cog.listener()
    async def on_guild_emojis_update(self, guild, before, after):
        eski, yeni = {e.id: e for e in before}, {e.id: e for e in after}
        satir = [f"➕ {yeni[i]} `{yeni[i].name}`" for i in yeni if i not in eski]
        satir += [f"➖ `{eski[i].name}`" for i in eski if i not in yeni]
        satir += [f"✏️ `{eski[i].name}` ➜ `{yeni[i].name}`" for i in yeni if i in eski and eski[i].name != yeni[i].name]
        if satir:
            await log26(guild, "sunucu", "😀 Emojiler değişti", "\n".join(satir[:15]), 0xF1C40F)

    @commands.Cog.listener()
    async def on_guild_stickers_update(self, guild, before, after):
        eski, yeni = {e.id for e in before}, {e.id for e in after}
        if eski != yeni:
            await log26(guild, "sunucu", "🏷️ Çıkartmalar değişti", f"{len(yeni - eski)} eklendi, {len(eski - yeni)} silindi", 0xF1C40F)

    @commands.Cog.listener()
    async def on_webhooks_update(self, kanal):
        await log26(kanal.guild, "sunucu", "🪝 Webhook değişti", kanal.mention, 0xF1C40F)

    @commands.Cog.listener()
    async def on_thread_create(self, thread):
        await log26(thread.guild, "sunucu", "🧵 Alt konu açıldı", f"{thread.mention} — {thread.parent.mention if thread.parent else ''}", 0x2ECC71)

    @commands.Cog.listener()
    async def on_thread_delete(self, thread):
        await log26(thread.guild, "sunucu", "🧵 Alt konu silindi", f"`{thread.name}`", 0xE74C3C)

    @commands.Cog.listener()
    async def on_thread_update(self, before, after):
        satir = []
        if before.name != after.name:
            satir.append(f"İsim: `{before.name}` ➜ `{after.name}`")
        if before.archived != after.archived:
            satir.append("Arşivlendi" if after.archived else "Arşivden çıktı")
        if before.locked != after.locked:
            satir.append("Kilitlendi" if after.locked else "Kilit açıldı")
        if satir:
            await log26(after.guild, "sunucu", "🧵 Alt konu güncellendi", f"{after.mention}\n" + "\n".join(satir), 0xF1C40F)

    # ---------------- Denetim kaydı: KİM YAPTI ----------------
    @commands.Cog.listener()
    async def on_audit_log_entry_create(self, entry):
        try:
            yapan = entry.user
            if yapan is None or yapan.id == self.bot.user.id:
                return
            A = discord.AuditLogAction
            tablo = (("kick", "👢 Üye atıldı", "mod"), ("ban", "🔨 Yasaklama (yapan)", "mod"),
                     ("unban", "♻️ Yasak kaldırma (yapan)", "mod"), ("member_prune", "🧹 Üye temizliği", "mod"),
                     ("bot_add", "🤖 Bot eklendi", "sunucu"), ("message_bulk_delete", "🧹 Toplu silme (yapan)", "mesaj"),
                     ("channel_delete", "🧨 Kanal silme (yapan)", "sunucu"), ("channel_create", "🧱 Kanal açma (yapan)", "sunucu"),
                     ("role_delete", "🗑️ Rol silme (yapan)", "rol"), ("role_create", "🏷️ Rol açma (yapan)", "rol"),
                     ("webhook_create", "🪝 Webhook oluşturuldu", "sunucu"), ("member_disconnect", "🔌 Sesten atıldı", "ses"),
                     ("member_move", "↔️ Sesli taşıdı", "ses"))
            for ad, baslik, kat in tablo:
                eylem = getattr(A, ad, None)
                if eylem is not None and entry.action == eylem:
                    hedef = entry.target
                    hedef_ad = getattr(hedef, "mention", None) or getattr(hedef, "name", None) or str(getattr(hedef, "id", "?"))
                    metin = f"**Yapan:** {yapan.mention} ({yapan})\n**Hedef:** {hedef_ad}"
                    if entry.reason:
                        metin += f"\n**Sebep:** {kisa(entry.reason, 300)}"
                    await log26(entry.guild, kat, baslik, metin, 0xED4245)
                    return
        except Exception as ex:
            print(f"denetim log hatası: {ex!r}")

    # ---------------- Komutlar ----------------
    @commands.command(name="logkur")
    @commands.guild_only()
    async def logkur(self, ctx):
        """Tüm log kanallarını (gizli kategori) tek seferde kur (yönetici)"""
        if not await yetkili_mi(ctx, "administrator"):
            return await ctx.send("❌ Bunun için yönetici olmalısın.")
        m = await ctx.send("⏳ Log kanalları kuruluyor...")
        try:
            await m.edit(content=await log_kanallarini_kur(ctx.guild))
        except discord.Forbidden:
            await m.edit(content="❌ Kanal oluşturma iznim yok (Kanalları Yönet gerekli).")

    @commands.command(name="logbelirle", aliases=["logset"], usage="<kategori> #kanal")
    @commands.guild_only()
    async def logbelirle(self, ctx, kategori: str, kanal: discord.TextChannel):
        """Bir log kategorisinin kanalını ayarla (sunucuyu yönet)"""
        if not await yetkili_mi(ctx):
            return await ctx.send("❌ Sunucuyu Yönet yetkisi gerekir.")
        kategori = kategori.lower()
        if kategori not in LOG_KAT:
            return await ctx.send("❌ Kategori: " + ", ".join(f"`{k}`" for k in LOG_KAT))
        sg(ctx.guild.id)["log"]["kanallar"][kategori] = kanal.id
        if kategori == "dm":
            veri["genel"]["dm_kanal"] = kanal.id
        isaretle26()
        kaydet()
        await ctx.send(f"✅ **{LOG_KAT[kategori][0]}** artık {kanal.mention} kanalına yazacak.")

    @commands.command(name="logac", aliases=["logtur", "logkategori"], usage="<kategori>")
    @commands.guild_only()
    async def logac(self, ctx, kategori: str):
        """Bir log kategorisini aç/kapat (sunucuyu yönet)"""
        if not await yetkili_mi(ctx):
            return await ctx.send("❌ Sunucuyu Yönet yetkisi gerekir.")
        kategori = kategori.lower()
        if kategori not in LOG_KAT:
            return await ctx.send("❌ Kategori: " + ", ".join(f"`{k}`" for k in LOG_KAT))
        k = sg(ctx.guild.id)["log"]["kapali"]
        if kategori in k:
            k.remove(kategori)
        else:
            k.append(kategori)
        isaretle26()
        kaydet()
        await ctx.send(f"{'🔴 Kapatıldı' if kategori in k else '🟢 Açıldı'}: **{LOG_KAT[kategori][0]}**")

    @commands.command(name="dmlog", usage="#kanal | kapat")
    @commands.guild_only()
    async def dmlog(self, ctx, kanal: Optional[discord.TextChannel] = None):
        """Bota atılan / botun attığı DM'lerin düştüğü kanalı ayarla (yönetici)"""
        if not await yetkili_mi(ctx, "administrator"):
            return await ctx.send("❌ Bunun için yönetici olmalısın.")
        if kanal is None:
            veri["genel"].pop("dm_kanal", None)
            isaretle26()
            kaydet()
            return await ctx.send("🔕 DM logu kapatıldı. Açmak için `td!dmlog #kanal`")
        veri["genel"]["dm_kanal"] = kanal.id
        sg(ctx.guild.id)["log"]["kanallar"]["dm"] = kanal.id
        isaretle26()
        kaydet()
        await ctx.send(f"✅ DM logu {kanal.mention} kanalına yazılacak. **Gizli bir kanal** olduğundan emin ol.")


def log_kanali(guild, kat):
    kid = sg(guild.id)["log"]["kanallar"].get(kat) or ana_log_kanali(guild)
    return guild.get_channel(kid) if kid else None


# ======================================================================
# 2) DAVET TAKİBİ
# ======================================================================
class DavetCog(commands.Cog, name="Davet26"):
    def __init__(self, bot):
        self.bot = bot
        self.cache = {}

    async def sakla(self, guild):
        try:
            if not guild.me.guild_permissions.manage_guild:
                return
            self.cache[guild.id] = {i.code: (i.uses or 0, i.inviter.id if i.inviter else 0) for i in await guild.invites()}
        except (discord.Forbidden, discord.HTTPException):
            pass

    @commands.Cog.listener()
    async def on_ready(self):
        for g in self.bot.guilds:
            await self.sakla(g)

    @commands.Cog.listener()
    async def on_guild_join(self, guild):
        await self.sakla(guild)

    @commands.Cog.listener()
    async def on_invite_create(self, davet):
        if davet.guild is None:
            return
        self.cache.setdefault(davet.guild.id, {})[davet.code] = (davet.uses or 0, davet.inviter.id if davet.inviter else 0)
        await log26(davet.guild, "davet", "🔗 Davet oluşturuldu",
                    f"Kod: `{davet.code}`\nOluşturan: {davet.inviter.mention if davet.inviter else '?'}\nKanal: {getattr(davet.channel, 'mention', '?')}",
                    0x2ECC71)

    @commands.Cog.listener()
    async def on_invite_delete(self, davet):
        if davet.guild is None:
            return
        self.cache.get(davet.guild.id, {}).pop(davet.code, None)
        await log26(davet.guild, "davet", "🔗 Davet silindi", f"Kod: `{davet.code}`", 0xE74C3C)

    async def odul_kontrol(self, guild, davetci_id):
        d = sg(guild.id)["davet"]
        s = d["sayac"].get(str(davetci_id))
        uye = guild.get_member(davetci_id)
        if not s or uye is None:
            return
        gecerli = s["toplam"] - s["ayrilan"] - s["sahte"]
        for o in d["oduller"]:
            if gecerli >= o["sayi"]:
                rol = guild.get_role(o["rol"])
                if rol and rol not in uye.roles:
                    try:
                        await uye.add_roles(rol, reason=f"{o['sayi']} davet ödülü")
                    except discord.HTTPException:
                        pass

    @commands.Cog.listener()
    async def on_member_join(self, uye):
        g = uye.guild
        if uye.bot:
            await log26(g, "sunucu", "🤖 Bot eklendi", f"{uye.mention} ({uye})", 0xF1C40F)
            return
        d = sg(g.id)["davet"]
        if not d["acik"]:
            return
        eski = self.cache.get(g.id, {})
        yeni = {}
        try:
            if g.me.guild_permissions.manage_guild:
                yeni = {i.code: (i.uses or 0, i.inviter.id if i.inviter else 0) for i in await g.invites()}
        except (discord.Forbidden, discord.HTTPException):
            pass
        if yeni:
            self.cache[g.id] = yeni
        kullanilan = None
        for kod, (u, kim) in yeni.items():
            if u > eski.get(kod, (0, 0))[0]:
                kullanilan = (kod, kim)
                break
        if kullanilan is None and yeni:
            silinen = [(k, v[1]) for k, v in eski.items() if k not in yeni]
            if len(silinen) == 1:
                kullanilan = silinen[0]          # tek kullanımlık davet bitti
        uid = str(uye.id)
        kayit = d["kim"].get(uid)
        sahte = (discord.utils.utcnow() - uye.created_at).days < 7
        davetci = kullanilan[1] if kullanilan else 0
        kod = kullanilan[0] if kullanilan else "?"
        if kayit and kayit.get("ayrildi"):                 # geri döndü: ilk davet edene geri yaz
            s = d["sayac"].get(str(kayit["davetci"]))
            if s and s["ayrilan"] > 0 and not kayit.get("sahte"):
                s["ayrilan"] -= 1
            kayit["ayrildi"] = False
            davetci = kayit["davetci"]
        else:
            if davetci and davetci != uye.id:
                s = d["sayac"].setdefault(str(davetci), {"toplam": 0, "ayrilan": 0, "sahte": 0})
                s["toplam"] += 1
                if sahte:
                    s["sahte"] += 1
                elif d["para"]:
                    try:
                        eko_ekle(g.id, davetci, d["para"])
                    except Exception:
                        pass
            d["kim"][uid] = {"davetci": davetci, "kod": kod, "zaman": int(time.time()), "ayrildi": False, "sahte": sahte}
        isaretle26()
        if davetci and not sahte:
            await self.odul_kontrol(g, davetci)
        yapan = f"<@{davetci}>" if davetci else "bilinmiyor"
        await log26(g, "davet", "📥 Davetle katıldı",
                    f"{uye.mention} ← {yapan}\nKod: `{kod}`" + ("\n⚠️ Hesap 7 günden yeni (sahte sayılır)" if sahte else ""), 0x2ECC71)

    @commands.Cog.listener()
    async def on_member_remove(self, uye):
        d = sg(uye.guild.id)["davet"]
        kayit = d["kim"].get(str(uye.id))
        if not kayit or kayit.get("ayrildi"):
            return
        kayit["ayrildi"] = True
        s = d["sayac"].get(str(kayit["davetci"]))
        if s and not kayit.get("sahte"):
            s["ayrilan"] += 1
        isaretle26()

    # ---------------- Komutlar ----------------
    @commands.command(name="davetler", aliases=["davetlerim", "davetbilgi"], usage="[@kişi]")
    @commands.guild_only()
    async def davetler(self, ctx, uye: discord.Member = None):
        """Kaç kişi davet ettiğini göster"""
        uye = uye or ctx.author
        d = sg(ctx.guild.id)["davet"]
        s = d["sayac"].get(str(uye.id), {"toplam": 0, "ayrilan": 0, "sahte": 0})
        gecerli = s["toplam"] - s["ayrilan"] - s["sahte"]
        kim = d["kim"].get(str(uye.id))
        e = discord.Embed(title=f"🔗 {uye.display_name} davetleri", color=0x5865F2)
        e.add_field(name="✅ Geçerli", value=f"**{gecerli}**", inline=True)
        e.add_field(name="📊 Toplam", value=str(s["toplam"]), inline=True)
        e.add_field(name="🚪 Ayrılan", value=str(s["ayrilan"]), inline=True)
        e.add_field(name="⚠️ Sahte (<7 gün)", value=str(s["sahte"]), inline=True)
        if kim and kim.get("davetci"):
            e.add_field(name="Onu davet eden", value=f"<@{kim['davetci']}>", inline=True)
        if not d["acik"]:
            e.set_footer(text="Davet takibi kapalı (td!davettakip ac)")
        await ctx.send(embed=e, allowed_mentions=NO_PING)

    @commands.command(name="davetsiralama", aliases=["davettop", "davetlistesi"])
    @commands.guild_only()
    async def davetsiralama(self, ctx):
        """En çok davet edenler"""
        d = sg(ctx.guild.id)["davet"]
        sirali = sorted(d["sayac"].items(), key=lambda x: x[1]["toplam"] - x[1]["ayrilan"] - x[1]["sahte"], reverse=True)[:10]
        if not sirali:
            return await ctx.send("📭 Henüz davet kaydı yok. Davet takibi botun davetleri görmesi için **Sunucuyu Yönet** izni ister.")
        madalya = ["🥇", "🥈", "🥉"]
        satir = [f"{madalya[i] if i < 3 else f'`{i + 1}.`'} <@{u}> — **{s['toplam'] - s['ayrilan'] - s['sahte']}** geçerli "
                 f"({s['toplam']} toplam, {s['ayrilan']} ayrıldı)" for i, (u, s) in enumerate(sirali)]
        await ctx.send(embed=discord.Embed(title="🏆 Davet Sıralaması", description="\n".join(satir), color=0xF1C40F), allowed_mentions=NO_PING)

    @commands.command(name="davetkim", usage="@kişi")
    @commands.guild_only()
    async def davetkim(self, ctx, uye: discord.Member):
        """Bir kişiyi kimin davet ettiğini göster"""
        k = sg(ctx.guild.id)["davet"]["kim"].get(str(uye.id))
        if not k or not k.get("davetci"):
            return await ctx.send(f"❔ **{uye.display_name}** için davet eden bilinmiyor.")
        await ctx.send(f"🔗 **{uye.display_name}** ← <@{k['davetci']}> (kod `{k['kod']}`, <t:{k['zaman']}:R>)", allowed_mentions=NO_PING)

    @commands.command(name="davettakip", usage="ac | kapat")
    @commands.guild_only()
    async def davettakip(self, ctx, islem: str = ""):
        """Davet takibini aç/kapat (sunucuyu yönet)"""
        if not await yetkili_mi(ctx):
            return await ctx.send("❌ Sunucuyu Yönet yetkisi gerekir.")
        d = sg(ctx.guild.id)["davet"]
        d["acik"] = islem.lower() in ("ac", "aç", "on") if islem else not d["acik"]
        isaretle26()
        kaydet()
        if d["acik"]:
            await self.sakla(ctx.guild)
        await ctx.send(f"{'🟢 Davet takibi açıldı' if d['acik'] else '🔴 Davet takibi kapatıldı'}")

    @commands.command(name="davetodul", usage="ekle <davet sayısı> @rol | liste | sil <davet sayısı>")
    @commands.guild_only()
    async def davetodul(self, ctx, islem: str = "liste", sayi: int = 0, rol: discord.Role = None):
        """X geçerli davete ulaşana rol ödülü (sunucuyu yönet)"""
        if not await yetkili_mi(ctx):
            return await ctx.send("❌ Sunucuyu Yönet yetkisi gerekir.")
        d = sg(ctx.guild.id)["davet"]
        islem = islem.lower()
        if islem == "ekle" and sayi > 0 and rol is not None:
            if rol >= ctx.guild.me.top_role:
                return await ctx.send("❌ Bu rol benim rolümden yüksek, veremem.")
            d["oduller"] = [o for o in d["oduller"] if o["sayi"] != sayi] + [{"sayi": sayi, "rol": rol.id}]
            isaretle26()
            kaydet()
            return await ctx.send(f"✅ **{sayi}** geçerli davete ulaşan {rol.mention} rolünü alacak.", allowed_mentions=NO_PING)
        if islem == "sil" and sayi > 0:
            d["oduller"] = [o for o in d["oduller"] if o["sayi"] != sayi]
            isaretle26()
            kaydet()
            return await ctx.send(f"🗑️ {sayi} davetlik ödül silindi.")
        if islem == "liste":
            if not d["oduller"]:
                return await ctx.send("📭 Ödül yok. `td!davetodul ekle 10 @rol`")
            return await ctx.send("🎁 **Davet ödülleri**\n" + "\n".join(
                f"• **{o['sayi']}** davet → <@&{o['rol']}>" for o in sorted(d["oduller"], key=lambda x: x["sayi"])
            ) + (f"\n💰 Her geçerli davet: **{d['para']}** para" if d["para"] else ""), allowed_mentions=NO_PING)
        await ctx.send("Kullanım: `td!davetodul ekle <sayı> @rol` • `td!davetodul liste` • `td!davetodul sil <sayı>`")

    @commands.command(name="davetpara", usage="<miktar>")
    @commands.guild_only()
    async def davetpara(self, ctx, miktar: int):
        """Her geçerli davet için verilecek para (0 = kapalı)"""
        if not await yetkili_mi(ctx):
            return await ctx.send("❌ Sunucuyu Yönet yetkisi gerekir.")
        sg(ctx.guild.id)["davet"]["para"] = max(0, min(miktar, 1_000_000))
        isaretle26()
        kaydet()
        await ctx.send(f"💰 Her geçerli davet **{max(0, min(miktar, 1_000_000))}** para kazandıracak.")

    @commands.command(name="davetsifirla", usage="@kişi")
    @commands.guild_only()
    async def davetsifirla(self, ctx, uye: discord.Member):
        """Birinin davet sayacını sıfırla (sunucuyu yönet)"""
        if not await yetkili_mi(ctx):
            return await ctx.send("❌ Sunucuyu Yönet yetkisi gerekir.")
        sg(ctx.guild.id)["davet"]["sayac"].pop(str(uye.id), None)
        isaretle26()
        kaydet()
        await ctx.send(f"🧹 **{uye.display_name}** davet sayacı sıfırlandı.")


# ======================================================================
# 3) STARBOARD
# ======================================================================
def star_embed(msg, sayi):
    e = discord.Embed(description=kisa(msg.content, 3500) or None, color=0xFFAC33, timestamp=msg.created_at)
    e.set_author(name=msg.author.display_name, icon_url=msg.author.display_avatar.url)
    e.add_field(name="Kaynak", value=f"[Mesaja git]({msg.jump_url})", inline=False)
    for a in msg.attachments:
        if (a.content_type or "").startswith("image/"):
            e.set_image(url=a.url)
            break
    else:
        for em in msg.embeds:
            if em.image and em.image.url:
                e.set_image(url=em.image.url)
                break
    return e


class StarCog(commands.Cog, name="Starboard26"):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, p):
        await self.isle(p)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, p):
        await self.isle(p)

    async def isle(self, p):
        try:
            if p.guild_id is None or str(p.emoji) != "⭐":
                return
            g = self.bot.get_guild(p.guild_id)
            if g is None:
                return
            d = sg(g.id)["star"]
            if not d["acik"] or not d["kanal"] or p.channel_id == d["kanal"]:
                return
            kanal, sk = g.get_channel_or_thread(p.channel_id), g.get_channel(d["kanal"])
            if kanal is None or sk is None or getattr(kanal, "nsfw", False):
                return
            try:
                msg = await kanal.fetch_message(p.message_id)
            except discord.HTTPException:
                return
            r = discord.utils.get(msg.reactions, emoji="⭐")
            sayi = 0
            if r is not None:
                kisiler = [u async for u in r.users(limit=100)]
                sayi = r.count - (1 if any(u.id == msg.author.id for u in kisiler) else 0)
            kayit = d["kayit"].get(str(msg.id))
            if sayi >= d["esik"]:
                icerik = f"⭐ **{sayi}** | {kanal.mention}"
                if kayit:
                    try:
                        sm = await sk.fetch_message(kayit)
                        return await sm.edit(content=icerik, embed=star_embed(msg, sayi))
                    except discord.NotFound:
                        pass
                sm = await sk.send(icerik, embed=star_embed(msg, sayi), allowed_mentions=NO_PING)
                d["kayit"][str(msg.id)] = sm.id
                while len(d["kayit"]) > 500:
                    d["kayit"].pop(next(iter(d["kayit"])))
                isaretle26()
            elif kayit:
                try:
                    sm = await sk.fetch_message(kayit)
                    await sm.delete()
                except discord.HTTPException:
                    pass
                d["kayit"].pop(str(msg.id), None)
                isaretle26()
        except Exception as e:
            await hata(self.bot, e, "starboard")

    @commands.command(name="starboard", aliases=["enyiler"], usage="#kanal [eşik] | kapat")
    @commands.guild_only()
    async def starboard(self, ctx, kanal: Optional[discord.TextChannel] = None, esik: int = 0):
        """⭐ alan mesajların düşeceği kanalı ayarla (sunucuyu yönet)"""
        if not await yetkili_mi(ctx):
            return await ctx.send("❌ Sunucuyu Yönet yetkisi gerekir.")
        d = sg(ctx.guild.id)["star"]
        if kanal is None:
            if d["acik"]:
                d["acik"] = False
                isaretle26()
                kaydet()
                return await ctx.send("🔴 Starboard kapatıldı.")
            return await ctx.send("Kullanım: `td!starboard #kanal [eşik]` (varsayılan eşik 3). Kapatmak için `td!starboard`")
        d["kanal"], d["acik"] = kanal.id, True
        if esik > 0:
            d["esik"] = min(esik, 50)
        isaretle26()
        kaydet()
        await ctx.send(f"⭐ Starboard açık: **{d['esik']}** ⭐ alan mesajlar {kanal.mention} kanalına düşer.")

    @commands.command(name="starboardesik", usage="<sayı>")
    @commands.guild_only()
    async def starboardesik(self, ctx, sayi: int):
        """Starboard için gereken ⭐ sayısı"""
        if not await yetkili_mi(ctx):
            return await ctx.send("❌ Sunucuyu Yönet yetkisi gerekir.")
        sg(ctx.guild.id)["star"]["esik"] = max(1, min(sayi, 50))
        isaretle26()
        kaydet()
        await ctx.send(f"✅ Eşik: **{max(1, min(sayi, 50))}** ⭐")


# ======================================================================
# 4) MODMAIL
# ======================================================================
class SunucuSec(discord.ui.View):
    def __init__(self, cog, mesaj, sunucular):
        super().__init__(timeout=120)
        self.cog, self.mesaj = cog, mesaj
        sec = discord.ui.Select(placeholder="Sunucu seç...", options=[
            discord.SelectOption(label=g.name[:100], value=str(g.id)) for g in sunucular[:25]])
        sec.callback = self.sec
        self.add_item(sec)

    async def sec(self, interaction):
        g = self.cog.bot.get_guild(int(interaction.data["values"][0]))
        await interaction.response.edit_message(content="⏳ İletiliyor...", view=None)
        if g is not None:
            await self.cog.ac(self.mesaj, g)


def mm_d(g):
    """Sunucunun ModMail ayarları (eksik alanlar doldurulur)."""
    d = sg(g.id)["mm"]
    d.setdefault("alicilar", [])          # ek yetkililer (DM alacak kişiler)
    d.setdefault("dm_map", {})            # yetkiliye giden DM mesajı -> konuşulan üye (yanıtla cevap verebilsin)
    d.setdefault("gecmis", {})            # üye -> konuşma dökümü (kapanınca log'a gider)
    d.setdefault("kuruldu", False)
    sn = int(time.time())
    for k, v in list(d["kanallar"].items()):
        if v > 10 ** 11:                  # eski sürümde kanal numarasıydı: artık son yazma zamanı
            d["kanallar"][k] = sn
    return d


def mm_alicilar(g):
    """ModMail DM'lerini alacaklar: sunucu sahibi + eklenen yetkililer + (varsa) yetkili rol üyeleri."""
    d = mm_d(g)
    ids = [g.owner_id] + list(d["alicilar"])
    rol = g.get_role(d["rol"]) if d["rol"] else None
    if rol is not None:
        ids += [m.id for m in rol.members if not m.bot]
    return list(dict.fromkeys(i for i in ids if i))[:15]


def mm_yetkili(g, uid):
    if uid in mm_alicilar(g):
        return True
    uye = g.get_member(uid)
    return bool(uye and uye.guild_permissions.manage_messages)


class MMButon(discord.ui.DynamicItem[discord.ui.Button], template=r"td26m:(?P<i>cevap|kapat|engel):(?P<g>\d+):(?P<u>\d+)"):
    ETIKET = {"cevap": ("Cevapla", "↩️", discord.ButtonStyle.primary),
              "kapat": ("Kapat", "🔒", discord.ButtonStyle.secondary),
              "engel": ("Engelle", "🚫", discord.ButtonStyle.danger)}

    def __init__(self, islem, gid, uid):
        etiket, emoji, stil = self.ETIKET[islem]
        super().__init__(discord.ui.Button(label=etiket, emoji=emoji, style=stil, custom_id=f"td26m:{islem}:{gid}:{uid}"))
        self.islem, self.gid, self.uid = islem, gid, uid

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["i"], int(match["g"]), int(match["u"]))

    async def callback(self, interaction):
        cog = interaction.client.get_cog("ModMail26")
        try:
            if cog is None:
                return await interaction.response.send_message("❌ ModMail şu an çalışmıyor.", ephemeral=True)
            await cog.buton(interaction, self.islem, self.gid, self.uid)
        except Exception as e:
            await hata(interaction.client, e, "modmail")
            try:
                if interaction.response.is_done():
                    await interaction.followup.send("❌ Bir hata oldu, tekrar dene.")
                else:
                    await interaction.response.send_message("❌ Bir hata oldu, tekrar dene.")
            except discord.HTTPException:
                pass


def mm_gorunum(gid, uid):
    v = discord.ui.View(timeout=None)
    for islem in ("cevap", "kapat", "engel"):
        v.add_item(MMButon(islem, gid, uid))
    return v


class MMCevapModal(discord.ui.Modal):
    def __init__(self, cog, gid, uid):
        super().__init__(title="↩️ ModMail cevabı", timeout=900)
        self.cog, self.gid, self.uid = cog, gid, uid
        self.kutu = discord.ui.TextInput(label="Cevabın", style=discord.TextStyle.paragraph, max_length=1800, required=True,
                                         placeholder="Yazdığın mesaj üyeye DM olarak gider")
        self.add_item(self.kutu)

    async def on_submit(self, interaction):
        await interaction.response.defer()
        g = self.cog.bot.get_guild(self.gid)
        if g is None:
            return await interaction.followup.send("❌ Sunucuyu bulamadım.")
        ok, mesaj = await self.cog.cevapla(g, interaction.user, self.uid, self.kutu.value)
        await interaction.followup.send("✅ Cevabın üyeye gönderildi." if ok else mesaj)

    async def on_error(self, interaction, error):
        await hata(interaction.client, error, "modmail")


class MailCog(commands.Cog, name="ModMail26"):
    """ModMail: üye bota DM atar -> mesaj yetkililere DM olarak gelir. Cevap: mesaja yanıt ver ya da ↩️ Cevapla butonu."""

    def __init__(self, bot):
        self.bot = bot
        self.son_acma = {}
        self.mesaj_zamanlari = {}      # flood koruması: kişi başı 30 sn'de en fazla 8 DM

    @commands.Cog.listener()
    async def on_message(self, m):
        if m.author.bot or m.guild is not None:
            return
        try:
            await self.dm_geldi(m)
        except Exception as e:
            await hata(self.bot, e, "modmail")

    async def kisi_getir(self, g, uid):
        uye = g.get_member(uid)
        if uye is not None:
            return uye
        try:
            return await self.bot.fetch_user(uid)
        except discord.HTTPException:
            return None

    async def dm_geldi(self, m):
        if (m.content or "").lower().startswith(prefixler()):
            return
        simdi = time.time()
        zamanlar = [t for t in self.mesaj_zamanlari.get(m.author.id, []) if simdi - t < 30]
        if len(zamanlar) >= 8:                                   # yetkililerin DM kutusunu doldurmaya karşı
            self.mesaj_zamanlari[m.author.id] = zamanlar
            return
        zamanlar.append(simdi)
        self.mesaj_zamanlari[m.author.id] = zamanlar
        # 1) Yetkili, ona gelen ModMail mesajına yanıt veriyorsa -> üyeye iletilir
        if m.reference and m.reference.message_id:
            ref = str(m.reference.message_id)
            for g in self.bot.guilds:
                uid = mm_d(g)["dm_map"].get(ref)
                if uid is None:
                    continue
                if not mm_yetkili(g, m.author.id):
                    return await m.channel.send("❌ Bu konuşmaya cevap verme yetkin yok.")
                ok, mesaj = await self.cevapla(g, m.author, int(uid), m.content, m.attachments)
                if not ok:
                    await m.channel.send(mesaj)
                return
        # 2) Normal üye mesajı
        adaylar = []
        for g in self.bot.guilds:
            d = mm_d(g)
            if d["acik"] and g.get_member(m.author.id) and m.author.id not in d["engel"] and m.author.id not in mm_alicilar(g):
                adaylar.append(g)
        if not adaylar:
            return
        for g in adaylar:
            son = mm_d(g)["kanallar"].get(str(m.author.id))
            if son and time.time() - son < 86400:                 # devam eden konuşma
                return await self.ilet(m, g)
        if len(adaylar) == 1:
            return await self.ac(m, adaylar[0])
        await m.channel.send("📨 Hangi sunucunun yetkililerine yazmak istiyorsun?", view=SunucuSec(self, m, adaylar))

    async def ilet(self, m, g, acilis=False):
        """Üyenin mesajını yetkililere DM olarak yollar. Kaç kişiye gittiğini döndürür (boş mesajsa None)."""
        if not m.content and not m.attachments:
            return None
        d = mm_d(g)
        e = discord.Embed(description=kisa(m.content, 3900) or None, color=0x5865F2, timestamp=discord.utils.utcnow())
        e.set_author(name=f"{m.author} • {g.name}", icon_url=m.author.display_avatar.url)
        if acilis:
            uye = g.get_member(m.author.id)
            e.title = "📨 Yeni ModMail"
            e.add_field(name="Kullanıcı", value=f"{m.author.mention} ({m.author})\nID: `{m.author.id}`", inline=False)
            e.add_field(name="Hesap", value=discord.utils.format_dt(m.author.created_at, "R"), inline=True)
            if uye and uye.joined_at:
                e.add_field(name="Katılma", value=discord.utils.format_dt(uye.joined_at, "R"), inline=True)
            e.set_thumbnail(url=m.author.display_avatar.url)
        if m.attachments:
            e.add_field(name="Dosyalar", value="\n".join(a.url for a in m.attachments)[:1000], inline=False)
        e.set_footer(text="↩️ Cevapla butonuna bas ya da bu mesaja Discord'dan yanıt (reply) ver")
        gonderilen = 0
        for uid in mm_alicilar(g):
            kisi = await self.kisi_getir(g, uid)
            if kisi is None:
                continue
            try:
                msg = await kisi.send(embed=e, view=mm_gorunum(g.id, m.author.id))
            except discord.HTTPException:
                continue
            d["dm_map"][str(msg.id)] = m.author.id
            gonderilen += 1
        while len(d["dm_map"]) > 800:
            d["dm_map"].pop(next(iter(d["dm_map"])))
        if gonderilen:
            gm = d["gecmis"].setdefault(str(m.author.id), [])
            gm.append([int(time.time()), f"{m.author}", (m.content or "")[:500] + (" [dosya]" if m.attachments else "")])
            del gm[:-200]
            d["kanallar"][str(m.author.id)] = int(time.time())
            isaretle26()
            kaydet()
        return gonderilen

    async def ac(self, m, g):
        simdi = time.time()
        if simdi - self.son_acma.get(m.author.id, 0) < 30:
            return await m.channel.send("⏳ Biraz yavaş, birkaç saniye sonra tekrar yaz.")
        self.son_acma[m.author.id] = simdi
        n = await self.ilet(m, g, acilis=True)
        if n is None:
            return
        if n == 0:
            return await m.channel.send("❌ Şu an yetkililere ulaşamadım, sonra tekrar dene.")
        await log26(g, "mm", "📨 ModMail açıldı", f"{m.author.mention} → {n} yetkiliye DM gitti", 0x5865F2)

    async def cevapla(self, g, yetkili, uid, metin, dosyalar=()):
        """Yetkilinin cevabını üyeye DM atar. (başarılı_mı, hata_metni) döndürür."""
        metin = (metin or "").strip()
        if not metin and not dosyalar:
            return False, "❌ Boş mesaj gönderemem."
        d = mm_d(g)
        kisi = await self.kisi_getir(g, uid)
        if kisi is None:
            return False, "❌ Kullanıcıyı bulamadım."
        e = discord.Embed(description=kisa(metin, 3900) or None, color=0x57F287, timestamp=discord.utils.utcnow())
        e.set_author(name=f"{g.name} • {yetkili.display_name}", icon_url=g.icon.url if g.icon else None)
        if dosyalar:
            e.add_field(name="Dosyalar", value="\n".join(a.url for a in dosyalar)[:1000], inline=False)
        try:
            await kisi.send(embed=e)
        except discord.HTTPException:
            return False, "❌ Kullanıcıya DM atılamadı (DM'leri kapalı ya da sunucudan ayrılmış olabilir)."
        gm = d["gecmis"].setdefault(str(uid), [])
        gm.append([int(time.time()), f"yetkili {yetkili}", metin[:500]])
        del gm[:-200]
        d["kanallar"][str(uid)] = int(time.time())
        # diğer yetkililer de cevabı görsün (ve onlar da yanıtlayabilsin)
        bilgi = discord.Embed(title=f"↩️ {yetkili.display_name} cevapladı → {kisi}", description=kisa(metin, 3500) or None, color=0x57F287)
        for rid in mm_alicilar(g):
            if rid == yetkili.id:
                continue
            diger = await self.kisi_getir(g, rid)
            if diger is None:
                continue
            try:
                msg = await diger.send(embed=bilgi, view=mm_gorunum(g.id, uid))
                d["dm_map"][str(msg.id)] = uid
            except discord.HTTPException:
                pass
        isaretle26()
        kaydet()
        return True, None

    async def kapat(self, g, uid, kapatan, sebep="Konuşma tamamlandı"):
        d = mm_d(g)
        gm = d["gecmis"].pop(str(uid), [])
        d["kanallar"].pop(str(uid), None)
        isaretle26()
        kaydet()
        if gm:
            satir = [f"[{time.strftime('%d.%m %H:%M', time.localtime(t))}] {kim}: {ic}" for t, kim, ic in gm]
            dosya = discord.File(io.BytesIO("\n".join(satir).encode("utf-8")), filename=f"modmail-{uid}.txt")
            lk = log_kanali(g, "mm")
            if lk is not None:
                try:
                    await lk.send(embed=discord.Embed(title="📨 ModMail kapandı", description=f"<@{uid}> • kapatan {kapatan.mention}\nSebep: {sebep}", color=0xED4245),
                                  file=dosya, allowed_mentions=NO_PING)
                except discord.HTTPException:
                    pass
        kisi = await self.kisi_getir(g, uid)
        if kisi is not None:
            try:
                await kisi.send(embed=discord.Embed(title="📨 Konuşma kapatıldı", description=f"**{g.name}** yetkilileri konuşmayı kapattı.\nSebep: {sebep}\nTekrar yazarsan yeni konuşma açılır.", color=0xED4245))
            except discord.HTTPException:
                pass

    async def buton(self, interaction, islem, gid, uid):
        g = self.bot.get_guild(gid)
        if g is None:
            return await interaction.response.send_message("❌ Sunucuyu bulamadım.")
        if not mm_yetkili(g, interaction.user.id):
            return await interaction.response.send_message("❌ Bunun için yetkin yok.", ephemeral=True)
        if islem == "cevap":
            return await interaction.response.send_modal(MMCevapModal(self, gid, uid))
        await interaction.response.defer()
        if islem == "kapat":
            await self.kapat(g, uid, interaction.user)
            await interaction.followup.send("🔒 Konuşma kapatıldı.")
        else:
            d = mm_d(g)
            if uid not in d["engel"]:
                d["engel"].append(uid)
            await self.kapat(g, uid, interaction.user, "ModMail'den engellendi")
            await interaction.followup.send("🚫 Kullanıcı engellendi ve konuşma kapatıldı.")

    @commands.command(name="modmailkur", aliases=["mmkur"], usage="[@rol]")
    @commands.guild_only()
    async def modmailkur(self, ctx, kategori: Optional[discord.CategoryChannel] = None, rol: Optional[discord.Role] = None):
        """ModMail'i aç: üyenin bota attığı DM, sunucu sahibine (ve istersen bir role) DM olarak gelir (yönetici)"""
        if not await yetkili_mi(ctx, "administrator"):
            return await ctx.send("❌ Bunun için yönetici olmalısın.")
        d = mm_d(ctx.guild)
        d["acik"], d["kuruldu"] = True, True
        if rol:
            d["rol"] = rol.id
        isaretle26()
        kaydet()
        alicilar = " ".join(f"<@{u}>" for u in mm_alicilar(ctx.guild))
        await ctx.send("✅ **ModMail açık.** Üyeler bana **DM** atınca mesaj yetkililere **DM olarak** gelir.\n"
                       f"📬 Alıcılar: {alicilar}\n"
                       "↩️ Cevap vermek için gelen mesaja **yanıt (reply)** ver ya da **Cevapla** butonuna bas.\n"
                       "➕ Alıcı eklemek için `td!mmyetkili @kişi`, bir rolün hepsi alsın istersen `td!modmailkur @rol`.",
                       allowed_mentions=NO_PING)

    @commands.command(name="mmyetkili", usage="[@kişi]")
    @commands.guild_only()
    async def mmyetkili(self, ctx, uye: Optional[discord.Member] = None):
        """ModMail DM'lerini alacak kişiyi ekle/çıkar (yönetici). Sunucu sahibi her zaman alır"""
        if not await yetkili_mi(ctx, "administrator"):
            return await ctx.send("❌ Bunun için yönetici olmalısın.")
        d = mm_d(ctx.guild)
        if uye is not None:
            if uye.bot:
                return await ctx.send("❌ Bot alıcı olamaz.")
            if uye.id == ctx.guild.owner_id:
                return await ctx.send("ℹ️ Sunucu sahibi zaten her zaman alır.")
            if uye.id in d["alicilar"]:
                d["alicilar"].remove(uye.id)
            else:
                d["alicilar"].append(uye.id)
            isaretle26()
            kaydet()
        rol = ctx.guild.get_role(d["rol"]) if d["rol"] else None
        await ctx.send("📬 **ModMail alıcıları:** " + " ".join(f"<@{u}>" for u in mm_alicilar(ctx.guild))
                       + (f"\n🏷️ Rol: {rol.mention} (üyeleri de alır)" if rol else "")
                       + "\n`td!mmyetkili @kişi` ekler/çıkarır", allowed_mentions=NO_PING)

    @commands.command(name="modmail", usage="ac | kapat")
    @commands.guild_only()
    async def modmail(self, ctx, islem: str = ""):
        """ModMail'i aç/kapat (yönetici)"""
        if not await yetkili_mi(ctx, "administrator"):
            return await ctx.send("❌ Bunun için yönetici olmalısın.")
        d = mm_d(ctx.guild)
        d["acik"] = islem.lower() in ("ac", "aç", "on") if islem else not d["acik"]
        isaretle26()
        kaydet()
        await ctx.send("🟢 ModMail açıldı" if d["acik"] else "🔴 ModMail kapatıldı")

    @commands.command(name="mmkapat", aliases=["mailkapat"], usage="[@kişi] [sebep]")
    @commands.guild_only()
    async def mmkapat(self, ctx, uye: Optional[discord.User] = None, *, sebep: str = "Konuşma tamamlandı"):
        """Bir ModMail konuşmasını kapat (döküm log'a gider). Kişi yazmazsan açık konuşmalar listelenir"""
        if not await yetkili_mi(ctx, "manage_messages"):
            return await ctx.send("❌ Yetkin yok.")
        d = mm_d(ctx.guild)
        if uye is None:
            if not d["kanallar"]:
                return await ctx.send("📨 Açık ModMail konuşması yok.")
            return await ctx.send("📨 **Açık konuşmalar:** " + " ".join(f"<@{u}>" for u in d["kanallar"])
                                  + "\nKapatmak için `td!mmkapat @kişi [sebep]` (ya da DM'deki 🔒 butonu)", allowed_mentions=NO_PING)
        if str(uye.id) not in d["kanallar"]:
            return await ctx.send("❌ Bu kişiyle açık bir ModMail konuşması yok.")
        await self.kapat(ctx.guild, uye.id, ctx.author, sebep)
        await ctx.send(f"🔒 **{uye}** ile ModMail konuşması kapatıldı.")

    @commands.command(name="mmengel", usage="@kişi")
    @commands.guild_only()
    async def mmengel(self, ctx, uye: discord.Member):
        """Birini ModMail'den engelle (yetkili)"""
        if not await yetkili_mi(ctx, "manage_messages"):
            return await ctx.send("❌ Yetkin yok.")
        k = mm_d(ctx.guild)["engel"]
        if uye.id in k:
            k.remove(uye.id)
            yazi = f"✅ **{uye.display_name}** engeli kaldırıldı."
        else:
            k.append(uye.id)
            yazi = f"🚫 **{uye.display_name}** ModMail'den engellendi."
        isaretle26()
        kaydet()
        await ctx.send(yazi)


# ======================================================================
# 5) MAPUSHANE
# ======================================================================
def sure_coz26(metin, varsayilan="dk"):
    f = G.get("sure_coz")
    return f(metin, varsayilan) if f else None


def sure_yaz26(sn):
    f = G.get("sure_yaz")
    return f(sn) if f else f"{int(sn)} sn"


class MapusCog(commands.Cog, name="Mapushane26"):
    def __init__(self, bot):
        self.bot = bot
        self.gorev = None

    async def cog_load(self):
        self.gorev = asyncio.create_task(self.dongu())

    def cog_unload(self):
        if self.gorev:
            self.gorev.cancel()

    async def dongu(self):
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            try:
                simdi = time.time()
                for gid, ayar_ in list(veri["s"].items()):
                    g = self.bot.get_guild(int(gid))
                    if g is None:
                        continue
                    for uid, k in list(sg(g.id)["mapus"]["kayitlar"].items()):
                        if k.get("bitis") and k["bitis"] <= simdi:
                            await self.tahliye_et(g, int(uid), "Süre doldu")
            except Exception as e:
                await hata(self.bot, e, "mapushane döngüsü")
            await asyncio.sleep(20)

    async def tahliye_et(self, guild, uid, sebep, yapan=None):
        d = sg(guild.id)["mapus"]
        kayit = d["kayitlar"].pop(str(uid), None)
        isaretle26()
        kaydet()
        if kayit is None:
            return False
        uye = guild.get_member(uid)
        rol = guild.get_role(d["rol"]) if d["rol"] else None
        if uye is not None:
            try:
                if rol and rol in uye.roles:
                    await uye.remove_roles(rol, reason=f"Tahliye: {sebep}")
                eski = [guild.get_role(i) for i in kayit.get("roller", [])]
                eski = [r for r in eski if r is not None and r < guild.me.top_role and r not in uye.roles]
                if eski:
                    await uye.add_roles(*eski, reason="Tahliye: roller geri verildi")
            except discord.HTTPException:
                pass
            try:
                await uye.send(f"🔓 **{guild.name}** sunucusunda mapushaneden çıktın. ({sebep})")
            except discord.HTTPException:
                pass
        kanal = guild.get_channel(d["kanal"]) if d["kanal"] else None
        if kanal is not None:
            try:
                await kanal.send(f"🔓 <@{uid}> tahliye edildi. ({sebep})", allowed_mentions=NO_PING)
            except discord.HTTPException:
                pass
        await log26(guild, "mapus", "🔓 Tahliye", f"<@{uid}> — {sebep}" + (f"\nYapan: {yapan.mention}" if yapan else ""), 0x57F287)
        return True

    @commands.Cog.listener()
    async def on_member_join(self, uye):
        d = sg(uye.guild.id)["mapus"]
        if str(uye.id) in d["kayitlar"] and d["rol"]:
            rol = uye.guild.get_role(d["rol"])
            if rol:
                try:
                    await uye.add_roles(rol, reason="Mapushaneden kaçmaya çalıştı")
                except discord.HTTPException:
                    pass
                await log26(uye.guild, "mapus", "🚨 Kaçma girişimi", f"{uye.mention} sunucudan çıkıp girdi, tekrar mapushaneye alındı.", 0xED4245)

    @commands.Cog.listener()
    async def on_guild_channel_create(self, kanal):
        d = sg(kanal.guild.id)["mapus"]
        rol = kanal.guild.get_role(d["rol"]) if d["rol"] else None
        if rol is not None and kanal.id != d["kanal"]:
            try:
                await kanal.set_permissions(rol, view_channel=False, send_messages=False, connect=False, reason="Mapushane: yeni kanal gizlendi")
            except discord.HTTPException:
                pass

    async def mapus_at(self, guild, uye, yapan, sure_sn, sebep):
        d = sg(guild.id)["mapus"]
        rol = guild.get_role(d["rol"]) if d["rol"] else None
        if rol is None:
            return "❌ Mapushane kurulu değil. Önce `td!mapuskur` yaz (yönetici)."
        if str(uye.id) in d["kayitlar"]:
            return "❌ Bu kişi zaten mapushanede."
        if uye.bot:
            return "❌ Botları mapushaneye atamam."
        if rol >= guild.me.top_role:
            return "❌ Mahpus rolü benim rolümden yüksek. Rolümü yukarı taşı."
        eski = [r for r in uye.roles if not r.is_default() and not r.managed and r < guild.me.top_role and r.id != rol.id]
        bitis = int(time.time() + sure_sn) if sure_sn else 0
        d["kayitlar"][str(uye.id)] = {"roller": [r.id for r in eski], "bitis": bitis, "sebep": sebep[:200],
                                      "yetkili": yapan.id, "zaman": int(time.time())}
        isaretle26()
        kaydet()
        try:
            if eski:
                await uye.remove_roles(*eski, reason=f"Mapushane: {sebep}")
            await uye.add_roles(rol, reason=f"Mapushane: {sebep}")
            if uye.voice is not None:
                await uye.move_to(None)
        except discord.HTTPException as e:
            d["kayitlar"].pop(str(uye.id), None)
            isaretle26()
            return f"❌ Rolleri değiştiremedim ({e.status}). Rolümün üstte olduğundan emin ol."
        sure_yazi = sure_yaz26(sure_sn) if sure_sn else "süresiz"
        kanal = guild.get_channel(d["kanal"]) if d["kanal"] else None
        if kanal is not None:
            try:
                await kanal.send(f"⛓️ {uye.mention} mapushaneye atıldı!\n**Süre:** {sure_yazi}\n**Sebep:** {sebep}\n**Atan:** {yapan.mention}",
                                 allowed_mentions=discord.AllowedMentions(users=[uye]))
            except discord.HTTPException:
                pass
        try:
            await uye.send(f"⛓️ **{guild.name}** sunucusunda mapushaneye atıldın.\nSüre: **{sure_yazi}**\nSebep: {sebep}")
        except discord.HTTPException:
            pass
        await log26(guild, "mapus", "⛓️ Mapushaneye atıldı", f"{uye.mention} ({uye})\nSüre: {sure_yazi}\nSebep: {sebep}\nYapan: {yapan.mention}", 0xED4245)
        return None

    @commands.command(name="mapuskur", aliases=["mapushanekur", "hapiskur"])
    @commands.guild_only()
    async def mapuskur(self, ctx):
        """Mapushane rolünü ve kanalını kur (yönetici)"""
        if not await yetkili_mi(ctx, "administrator"):
            return await ctx.send("❌ Bunun için yönetici olmalısın.")
        m = await ctx.send("⏳ Mapushane kuruluyor...")
        g = ctx.guild
        d = sg(g.id)["mapus"]
        try:
            rol = g.get_role(d["rol"]) or discord.utils.get(g.roles, name="⛓️ Mahpus") or await g.create_role(
                name="⛓️ Mahpus", color=discord.Color.dark_grey(), reason="Mapushane kurulumu")
            PO = discord.PermissionOverwrite
            ow = {g.default_role: PO(view_channel=False),
                  rol: PO(view_channel=True, send_messages=True, read_message_history=True),
                  g.me: PO(view_channel=True, send_messages=True)}
            kanal = g.get_channel(d["kanal"]) or await g.create_text_channel(
                "⛓️-mapushane", overwrites=ow, topic="Mahpuslar sadece burayı görür.", reason="Mapushane kurulumu")
            d["rol"], d["kanal"] = rol.id, kanal.id
            isaretle26()
            kaydet()
            sayac = 0
            for ch in g.channels:
                if ch.id == kanal.id or ch.overwrites_for(rol).view_channel is False:
                    continue
                try:
                    await ch.set_permissions(rol, view_channel=False, send_messages=False, connect=False, reason="Mapushane kurulumu")
                    sayac += 1
                    if sayac % 15 == 0:
                        await m.edit(content=f"⏳ Mapushane kuruluyor... ({sayac} kanal gizlendi)")
                    await asyncio.sleep(0.3)
                except discord.HTTPException:
                    continue
        except discord.Forbidden:
            return await m.edit(content="❌ Rol/kanal oluşturma iznim yok (Rolleri Yönet + Kanalları Yönet gerekli).")
        await m.edit(content=f"✅ Mapushane hazır! Rol: {rol.mention} • Kanal: {kanal.mention}\n"
                             f"Kullanım: `td!mapusat @kişi 30dk sebep` • `td!tahliye @kişi` • `td!mapushane`\n"
                             f"⚠️ Mahpus rolü benim rolümün **altında** olmalı.", allowed_mentions=NO_PING)

    @commands.command(name="mapusat", aliases=["mapus", "hapset", "hapis"], usage="@kişi [süre] [sebep]")
    @commands.guild_only()
    async def mapusat(self, ctx, uye: discord.Member, sure: str = "", *, sebep: str = "Sebep belirtilmedi"):
        """Mapushaneye at: rolleri alınır, süre bitince geri verilir (yetkili)"""
        if not await yetkili_mi(ctx, "manage_roles"):
            return await ctx.send("❌ Rolleri Yönet yetkisi gerekir.")
        hk = G.get("hiyerarsi_kontrol")
        if hk:
            ok, yazi = hk(ctx, uye)
            if not ok:
                return await ctx.send(yazi)
        sn = sure_coz26(sure) if sure else None
        if sure and sn is None:               # ilk kelime süre değilmiş, sebebin parçası
            sebep = f"{sure} {sebep}".strip() if sebep != "Sebep belirtilmedi" else sure
        sonuc = await self.mapus_at(ctx.guild, uye, ctx.author, sn or 0, sebep)
        if sonuc:
            return await ctx.send(sonuc)
        await ctx.send(f"⛓️ **{uye.display_name}** mapushaneye atıldı ({sure_yaz26(sn) if sn else 'süresiz'}).", allowed_mentions=NO_PING)

    @commands.command(name="tahliye", aliases=["mapusac", "serbest", "hapisac"], usage="@kişi")
    @commands.guild_only()
    async def tahliye(self, ctx, uye: discord.Member):
        """Mapushaneden çıkar, rollerini geri ver (yetkili)"""
        if not await yetkili_mi(ctx, "manage_roles"):
            return await ctx.send("❌ Rolleri Yönet yetkisi gerekir.")
        if await self.tahliye_et(ctx.guild, uye.id, f"{ctx.author.display_name} tahliye etti", ctx.author):
            await ctx.send(f"🔓 **{uye.display_name}** tahliye edildi, rolleri geri verildi.", allowed_mentions=NO_PING)
        else:
            await ctx.send("❌ Bu kişi mapushanede değil.")

    @commands.command(name="mapushane", aliases=["mahpuslar", "mapuslist"])
    @commands.guild_only()
    async def mapushane(self, ctx):
        """Mapushanedekileri listele"""
        d = sg(ctx.guild.id)["mapus"]
        if not d["rol"]:
            return await ctx.send("❌ Mapushane kurulu değil. `td!mapuskur` (yönetici)")
        if not d["kayitlar"]:
            return await ctx.send("🕊️ Mapushane şu an boş.")
        satir = []
        for uid, k in d["kayitlar"].items():
            kalan = f"<t:{k['bitis']}:R>" if k.get("bitis") else "süresiz"
            satir.append(f"⛓️ <@{uid}> — {kalan}\n　Sebep: {kisa(k['sebep'], 80)} • atan <@{k['yetkili']}>")
        await ctx.send(embed=discord.Embed(title=f"⛓️ Mapushane ({len(satir)})", description="\n".join(satir)[:4000], color=0x2C2F33), allowed_mentions=NO_PING)


# ======================================================================
# 6) SUNUCU İSTATİSTİĞİ (hareketli GIF grafik)
# ======================================================================
def font(boyut):
    for yol in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(yol, boyut)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=boyut)
    except TypeError:
        return ImageFont.load_default()


def istatistik_gif(ad, gunler, mesaj, uyeler):
    """Üstte günlük mesaj çubukları (yükselir), altta üye sayısı çizgisi (çizilir)."""
    W, H = 760, 480
    f_b, f_k, f_s = font(24), font(14), font(12)
    n = len(gunler)
    etiket = [f"{g[8:10]}.{g[5:7]}" for g in gunler]
    mx = max(max(mesaj), 1)
    umin, umax = min(uyeler), max(uyeler)
    if umax == umin:
        umin, umax = umin - 1, umax + 1
    x0, x1, y0, y1 = 60, 735, 80, 245
    a0, a1, b0, b1 = 60, 735, 320, 440
    gen1 = (x1 - x0) / n
    kareler, sureler = [], []
    KARE = 20
    for k in range(KARE + 1):
        t = min(1.0, k / (KARE - 3))
        ease = 1 - (1 - t) ** 3
        im = Image.new("RGB", (W, H))
        d = ImageDraw.Draw(im)
        for y in range(H):
            d.line([(0, y), (W, y)], fill=(4 + y // 60, 14 + y // 9, 8 + y // 40))
        d.text((24, 16), f"📊 {ad}"[:40].replace("📊 ", ""), font=f_b, fill=(255, 255, 255))
        d.text((24, 50), f"Son {n} gün • günlük mesaj", font=f_k, fill=(150, 205, 156))
        for i in range(5):                                           # kılavuz çizgiler
            y = y1 - (y1 - y0) * i / 4
            d.line([(x0, y), (x1, y)], fill=(34, 86, 42), width=1)
            d.text((8, y - 7), str(int(mx * i / 4)), font=f_s, fill=(120, 175, 128))
        for i, v in enumerate(mesaj):
            h = (v / mx) * (y1 - y0) * ease
            bx0, bx1 = x0 + (i + 0.15) * gen1, x0 + (i + 0.85) * gen1
            renk = (20, 170 + int(70 * v / mx), 40)
            d.rounded_rectangle((bx0, y1 - h, bx1, y1), radius=3, fill=renk)
            if n <= 16 and v and ease > 0.9:
                d.text((bx0, y1 - h - 15), str(v), font=f_s, fill=(215, 255, 218))
        adim = max(1, (n + 9) // 10)
        for i in range(0, n, adim):
            d.text((x0 + (i + 0.1) * gen1, y1 + 4), etiket[i], font=f_s, fill=(120, 175, 128))
        d.text((24, 282), "Üye sayısı", font=f_k, fill=(150, 205, 156))
        for i in range(3):
            y = b1 - (b1 - b0) * i / 2
            d.line([(a0, y), (a1, y)], fill=(34, 86, 42), width=1)
            d.text((6, y - 7), str(int(umin + (umax - umin) * i / 2)), font=f_s, fill=(120, 175, 128))
        gen2 = (a1 - a0) / max(1, n - 1)
        noktalar = [(a0 + i * gen2, b1 - (u - umin) / (umax - umin) * (b1 - b0)) for i, u in enumerate(uyeler)]
        cizilecek = ease * (n - 1)
        tam = int(cizilecek)
        gorunen = noktalar[: tam + 1]
        if tam < n - 1:
            (xa, ya), (xb, yb) = noktalar[tam], noktalar[tam + 1]
            f = cizilecek - tam
            gorunen.append((xa + (xb - xa) * f, ya + (yb - ya) * f))
        if len(gorunen) > 1:
            d.line(gorunen, fill=(70, 255, 85), width=3, joint="curve")
        for (px, py) in gorunen:
            d.ellipse((px - 3, py - 3, px + 3, py + 3), fill=(255, 255, 255))
        d.text((x1 - 70, b0 - 22), f"{uyeler[-1]} üye", font=f_k, fill=(70, 255, 85))
        kareler.append(im)
        sureler.append(70)
    sureler[-1] = 4000
    buf = io.BytesIO()
    kareler[0].save(buf, format="GIF", save_all=True, append_images=kareler[1:], duration=sureler, loop=0, optimize=False)
    buf.seek(0)
    return buf


class StatCog(commands.Cog, name="Istatistik26"):
    def __init__(self, bot):
        self.bot = bot

    def bugun_kayit(self, gid):
        s = veri["stat"].setdefault(str(gid), {})
        k = bugun()
        if k not in s:
            esik = (datetime.datetime.now(TR) - timedelta(days=90)).strftime("%Y-%m-%d")
            for eski in [x for x in s if x < esik]:
                s.pop(eski, None)
            s[k] = {"m": 0, "g": 0, "c": 0, "s": 0, "k": {}}
        return s[k]

    @commands.Cog.listener()
    async def on_message(self, m):
        if m.guild is None or m.author.bot:
            return
        r = self.bugun_kayit(m.guild.id)
        r["m"] += 1
        kid = str(m.channel.id)
        if kid in r["k"] or len(r["k"]) < 40:
            r["k"][kid] = r["k"].get(kid, 0) + 1
        isaretle26()

    @commands.Cog.listener()
    async def on_member_join(self, uye):
        self.bugun_kayit(uye.guild.id)["g"] += 1
        isaretle26()

    @commands.Cog.listener()
    async def on_member_remove(self, uye):
        self.bugun_kayit(uye.guild.id)["c"] += 1
        isaretle26()

    @commands.Cog.listener()
    async def on_voice_state_update(self, uye, before, after):
        if before.channel is None and after.channel is not None and not uye.bot:
            self.bugun_kayit(uye.guild.id)["s"] += 1
            isaretle26()

    @commands.command(name="istatistik", aliases=["sunucuistatistik", "stat", "sunucustat", "istatistikler"], usage="[gün]")
    @commands.guild_only()
    async def istatistik(self, ctx, gun: int = 14):
        """Sunucu istatistikleri + hareketli grafik (gün: 3-30)"""
        gun = max(3, min(gun, 30))
        g = ctx.guild
        self.bugun_kayit(g.id)
        s = veri["stat"].get(str(g.id), {})
        simdi = datetime.datetime.now(TR)
        gunler = [(simdi - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(gun - 1, -1, -1)]
        satir = [s.get(k, {}) for k in gunler]
        mesaj = [x.get("m", 0) for x in satir]
        giren = [x.get("g", 0) for x in satir]
        cikan = [x.get("c", 0) for x in satir]
        uyeler = [0] * gun
        mevcut = g.member_count or len(g.members)
        for i in range(gun - 1, -1, -1):
            uyeler[i] = mevcut
            mevcut -= giren[i] - cikan[i]
        insan = sum(1 for u in g.members if not u.bot)
        e = discord.Embed(title=f"📊 {g.name} istatistikleri", color=0x5865F2, timestamp=discord.utils.utcnow())
        if g.icon:
            e.set_thumbnail(url=g.icon.url)
        e.add_field(name="👥 Üyeler", value=f"**{g.member_count}** toplam\n{insan} insan • {g.member_count - insan} bot", inline=True)
        e.add_field(name="📁 Kanallar", value=f"{len(g.text_channels)} yazı • {len(g.voice_channels)} ses\n{len(g.categories)} kategori", inline=True)
        e.add_field(name="🏷️ Diğer", value=f"{len(g.roles)} rol • {len(g.emojis)} emoji\n💎 Boost: {g.premium_subscription_count} (seviye {g.premium_tier})", inline=True)
        toplam = sum(mesaj)
        en = max(range(gun), key=lambda i: mesaj[i])
        kan = {}
        for x in satir:
            for kid, v in x.get("k", {}).items():
                kan[kid] = kan.get(kid, 0) + v
        top = sorted(kan.items(), key=lambda x: x[1], reverse=True)[:3]
        e.add_field(name=f"💬 Son {gun} gün", value=f"**{toplam}** mesaj (günde ~{toplam // gun})\n"
                                                    f"En yoğun gün: **{gunler[en][8:10]}.{gunler[en][5:7]}** ({mesaj[en]})", inline=True)
        e.add_field(name="📈 Üye hareketi", value=f"➕ {sum(giren)} giren • ➖ {sum(cikan)} çıkan\nNet: **{sum(giren) - sum(cikan):+d}**", inline=True)
        e.add_field(name="🔥 En aktif kanallar", value="\n".join(f"<#{k}> — {v}" for k, v in top) or "Henüz veri yok", inline=True)
        bugun_k = s.get(bugun(), {})
        e.add_field(name="📅 Bugün", value=f"💬 {bugun_k.get('m', 0)} mesaj • ➕ {bugun_k.get('g', 0)} • ➖ {bugun_k.get('c', 0)} • 🎙️ {bugun_k.get('s', 0)} sese giriş", inline=False)
        e.set_footer(text="Veriler botun açıldığı günden itibaren birikir")
        if PIL_VAR:
            async with ctx.typing():
                try:
                    buf = await asyncio.to_thread(istatistik_gif, g.name, gunler, mesaj, uyeler)
                    e.set_image(url="attachment://istatistik.gif")
                    return await ctx.send(embed=e, file=discord.File(buf, "istatistik.gif"))
                except Exception as ex:
                    await hata(self.bot, ex, "istatistik gif")
        await ctx.send(embed=e)


# ======================================================================
# 7) OYUNLAR: adam asmaca, kelime zinciri, sayı sayma
# ======================================================================
KELIMELER = [
    "elma", "armut", "bilgisayar", "klavye", "telefon", "kitaplık", "güneş", "yıldız", "deniz", "orman", "nehir", "mutfak",
    "pencere", "televizyon", "futbol", "basketbol", "çikolata", "dondurma", "kedi", "köpek", "aslan", "kaplan", "zürafa",
    "penguen", "kelebek", "uçak", "gemi", "tren", "otobüs", "bisiklet", "okul", "öğretmen", "arkadaş", "müzik", "gitar",
    "piyano", "resim", "tiyatro", "sinema", "kahve", "limonata", "hamburger", "internet", "sunucu", "robot", "uzay",
    "gezegen", "galaksi", "roket", "dinozor", "ejderha", "şövalye", "hazine", "korsan", "plaj", "dalga", "yağmur",
    "fırtına", "şimşek", "gökkuşağı", "bulut", "ağaç", "çiçek", "yaprak", "bahçe", "köprü", "şehir", "sokak", "balon",
    "hediye", "masal", "kahraman", "büyücü", "sihir", "anahtar", "harita", "pusula", "fener", "kumanda", "ekran", "fare",
    "kulaklık", "mikrofon", "yazılım", "oyuncu", "bölüm", "macera", "savaşçı", "efsane", "kristal", "labirent",
]


def asmaca_cizim(h):
    k = "O" if h >= 1 else " "
    g = "|" if h >= 2 else " "
    sa = "/" if h >= 3 else " "
    so = "\\" if h >= 4 else " "
    bl = "/" if h >= 5 else " "
    br = "\\" if h >= 6 else " "
    return "  +---+\n  |   |\n  " + k + "   |\n " + sa + g + so + "  |\n " + bl + " " + br + "  |\n      |\n========="


class HarfModal(discord.ui.Modal, title="Harf tahmin et"):
    harf = discord.ui.TextInput(label="Tek bir harf", min_length=1, max_length=1)

    def __init__(self, oyun):
        super().__init__()
        self.oyun = oyun

    async def on_submit(self, interaction):
        await self.oyun.harf_dene(interaction, tr_kucuk(str(self.harf)))


class KelimeModal(discord.ui.Modal, title="Kelimeyi tahmin et"):
    kelime = discord.ui.TextInput(label="Kelime", min_length=2, max_length=30)

    def __init__(self, oyun):
        super().__init__()
        self.oyun = oyun

    async def on_submit(self, interaction):
        await self.oyun.kelime_dene(interaction, tr_kucuk(str(self.kelime).strip()))


class AsmacaView(discord.ui.View):
    def __init__(self, kelime, baslatan):
        super().__init__(timeout=900)
        self.kelime, self.baslatan = kelime, baslatan
        self.dogru, self.yanlis, self.kelime_hata, self.bitti, self.kazanan = set(), [], 0, False, None
        self.mesaj = None

    def hata_sayisi(self):
        return min(6, len(self.yanlis) + self.kelime_hata)

    def embed(self, son=""):
        h = self.hata_sayisi()
        maske = " ".join(c.upper() if c in self.dogru else "＿" for c in self.kelime)
        if self.bitti:
            renk = 0x57F287 if self.kazanan else 0xED4245
            baslik = f"🎉 Kazandın! ({self.kazanan})" if self.kazanan else "💀 Kaybettiniz"
        else:
            renk, baslik = 0x5865F2, "🪢 Adam Asmaca"
        e = discord.Embed(title=baslik, color=renk, description=f"```\n{asmaca_cizim(h)}\n```\n# {maske}")
        e.add_field(name="❌ Yanlış harfler", value=" ".join(x.upper() for x in self.yanlis) or "-", inline=True)
        e.add_field(name="❤️ Kalan hak", value=str(6 - h), inline=True)
        if self.bitti:
            e.add_field(name="Kelime", value=f"**{self.kelime.upper()}**", inline=False)
        elif son:
            e.set_footer(text=son)
        else:
            e.set_footer(text="Herkes oynayabilir! Butonlarla harf ya da kelime tahmin et.")
        return e

    async def guncelle(self, interaction, son=""):
        h = self.hata_sayisi()
        if all(c in self.dogru for c in self.kelime):
            self.bitti, self.kazanan = True, interaction.user.display_name
        elif h >= 6:
            self.bitti = True
        if self.bitti:
            for c in self.children:
                c.disabled = True
            self.stop()
        await interaction.response.edit_message(embed=self.embed(son), view=self)

    async def harf_dene(self, interaction, harf):
        if self.bitti:
            return await interaction.response.send_message("Oyun bitti.", ephemeral=True)
        if not re.fullmatch(r"[a-zçğıöşü]", harf):
            return await interaction.response.send_message("❌ Sadece tek harf yaz.", ephemeral=True)
        if harf in self.dogru or harf in self.yanlis:
            return await interaction.response.send_message("Bu harfi zaten denediniz.", ephemeral=True)
        if harf in self.kelime:
            self.dogru.add(harf)
        else:
            self.yanlis.append(harf)
        await self.guncelle(interaction, f"{interaction.user.display_name} → {harf.upper()}")

    async def kelime_dene(self, interaction, tahmin):
        if self.bitti:
            return await interaction.response.send_message("Oyun bitti.", ephemeral=True)
        if tahmin == self.kelime:
            self.dogru.update(self.kelime)
        else:
            self.kelime_hata += 1
        await self.guncelle(interaction, f"{interaction.user.display_name} kelimeyi denedi: {tahmin}")

    @discord.ui.button(label="Harf", emoji="🔤", style=discord.ButtonStyle.primary)
    async def harf_buton(self, interaction, button):
        await interaction.response.send_modal(HarfModal(self))

    @discord.ui.button(label="Kelimeyi bil", emoji="💡", style=discord.ButtonStyle.success)
    async def kelime_buton(self, interaction, button):
        await interaction.response.send_modal(KelimeModal(self))

    @discord.ui.button(label="Bitir", emoji="🛑", style=discord.ButtonStyle.danger)
    async def bitir(self, interaction, button):
        izin = interaction.user.id == self.baslatan or interaction.user.guild_permissions.manage_messages
        if not izin:
            return await interaction.response.send_message("Sadece oyunu başlatan bitirebilir.", ephemeral=True)
        self.bitti = True
        for c in self.children:
            c.disabled = True
        self.stop()
        await interaction.response.edit_message(embed=self.embed(), view=self)

    async def on_timeout(self):
        self.bitti = True
        for c in self.children:
            c.disabled = True
        try:
            if self.mesaj:
                await self.mesaj.edit(embed=self.embed("⏰ Süre doldu"), view=self)
        except discord.HTTPException:
            pass


class OyunCog(commands.Cog, name="Oyun26"):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="adamasmaca", aliases=["asmaca", "hangman"])
    @commands.guild_only()
    async def adamasmaca(self, ctx):
        """Adam asmaca: butonlarla herkes tahmin eder"""
        v = AsmacaView(random.choice(KELIMELER), ctx.author.id)
        v.mesaj = await ctx.send(embed=v.embed(), view=v)

    # ---------------- Kelime zinciri / sayı sayma ----------------
    @commands.Cog.listener()
    async def on_message(self, m):
        if m.guild is None or m.author.bot or m.content.startswith(prefixler()):
            return
        d = sg(m.guild.id)
        try:
            if d["zincir"]["kanal"] == m.channel.id:
                await self.zincir(m, d["zincir"])
            elif d["sayma"]["kanal"] == m.channel.id:
                await self.sayma(m, d["sayma"])
        except Exception as e:
            await hata(self.bot, e, "oyun kanalı")

    async def reddet(self, m, neden):
        try:
            await m.delete()
        except discord.HTTPException:
            pass
        try:
            await m.channel.send(f"❌ {m.author.mention} {neden}", delete_after=6)
        except discord.HTTPException:
            pass

    async def zincir(self, m, z):
        kelime = tr_kucuk(m.content.strip())
        if not re.fullmatch(r"[a-zçğıöşü]{2,25}", kelime):
            return await self.reddet(m, "tek kelime yaz (sadece harf, en az 2 harf).")
        if z["son"]:
            son = z["son"][-1]
            if son == "ğ" and len(z["son"]) > 1:
                son = z["son"][-2]
            if kelime[0] != son:
                return await self.reddet(m, f"kelime **{son.upper()}** harfiyle başlamalı! (son kelime: **{z['son']}**)")
        if m.author.id == z["son_kisi"]:
            return await self.reddet(m, "üst üste iki kelime yazamazsın, sırayı başkasına bırak.")
        if kelime in z["kullanilan"]:
            return await self.reddet(m, "bu kelime daha önce kullanıldı!")
        z["son"], z["son_kisi"] = kelime, m.author.id
        z["kullanilan"].append(kelime)
        if len(z["kullanilan"]) > 3000:
            del z["kullanilan"][:500]
        z["uzunluk"] += 1
        if z["uzunluk"] > z["rekor"]:
            z["rekor"] = z["uzunluk"]
        isaretle26()
        try:
            await m.add_reaction("✅")
        except discord.HTTPException:
            pass
        if z["uzunluk"] % 50 == 0:
            await m.channel.send(f"🎉 Zincir **{z['uzunluk']}** kelimeye ulaştı! Rekor: **{z['rekor']}**")

    async def sayma(self, m, s):
        metin = m.content.strip()
        if not re.fullmatch(r"\d{1,9}", metin):
            return
        n = int(metin)
        if n == s["sayi"] + 1 and m.author.id != s["son_kisi"]:
            s["sayi"], s["son_kisi"] = n, m.author.id
            if n > s["rekor"]:
                s["rekor"] = n
            isaretle26()
            try:
                await m.add_reaction("🎉" if n % 100 == 0 else "✅")
            except discord.HTTPException:
                pass
            return
        neden = "üst üste iki sayı saydı" if n == s["sayi"] + 1 else f"yanlış sayı yazdı (sıradaki **{s['sayi'] + 1}** idi)"
        eski = s["sayi"]
        s["sayi"], s["son_kisi"] = 0, 0
        isaretle26()
        try:
            await m.add_reaction("❌")
        except discord.HTTPException:
            pass
        await m.channel.send(f"💥 {m.author.mention} {neden}! **{eski}** sayısında kaldık. Rekor: **{s['rekor']}**\nBaştan başlıyoruz: **1**", allowed_mentions=NO_PING)

    @commands.command(name="kelimezinciri", aliases=["zincir"], usage="#kanal | kapat | sifirla")
    @commands.guild_only()
    async def kelimezinciri(self, ctx, kanal: Optional[discord.TextChannel] = None, islem: str = ""):
        """Kelime zinciri kanalını ayarla (sunucuyu yönet)"""
        if not await yetkili_mi(ctx):
            return await ctx.send("❌ Sunucuyu Yönet yetkisi gerekir.")
        z = sg(ctx.guild.id)["zincir"]
        if kanal is None:
            if islem.lower() in ("sifirla", "sıfırla"):
                z.update({"son": "", "kullanilan": [], "son_kisi": 0, "uzunluk": 0})
                isaretle26()
                return await ctx.send("🔄 Zincir sıfırlandı, istediğin kelimeyle başlayın.")
            z["kanal"] = None
            isaretle26()
            return await ctx.send("🔴 Kelime zinciri kapatıldı. Açmak için `td!kelimezinciri #kanal`")
        z.update({"kanal": kanal.id, "son": "", "kullanilan": [], "son_kisi": 0, "uzunluk": 0})
        isaretle26()
        await ctx.send(f"🔗 Kelime zinciri {kanal.mention} kanalında başladı!")
        await kanal.send("🔗 **Kelime Zinciri başladı!** İlk kelimeyi yaz. Sonraki kelime öncekinin **son harfiyle** başlamalı, "
                         "kelime tekrar edilemez, üst üste iki kez yazamazsın.")

    @commands.command(name="sayisayma", aliases=["saymaoyunu"], usage="#kanal | kapat | sifirla")
    @commands.guild_only()
    async def sayisayma(self, ctx, kanal: Optional[discord.TextChannel] = None, islem: str = ""):
        """Sayı sayma kanalını ayarla (sunucuyu yönet)"""
        if not await yetkili_mi(ctx):
            return await ctx.send("❌ Sunucuyu Yönet yetkisi gerekir.")
        s = sg(ctx.guild.id)["sayma"]
        if kanal is None:
            if islem.lower() in ("sifirla", "sıfırla"):
                s.update({"sayi": 0, "son_kisi": 0})
                isaretle26()
                return await ctx.send("🔄 Sayaç sıfırlandı, 1'den başlayın.")
            s["kanal"] = None
            isaretle26()
            return await ctx.send("🔴 Sayı sayma kapatıldı.")
        s.update({"kanal": kanal.id, "sayi": 0, "son_kisi": 0})
        isaretle26()
        await ctx.send(f"🔢 Sayı sayma {kanal.mention} kanalında başladı!")
        await kanal.send("🔢 **Sayı sayma başladı!** 1'den başlayarak sırayla sayın. Üst üste iki sayı yazamazsın, yanlış yazan sayacı sıfırlar!")


# ======================================================================
# 8) YÖNETİM: kademeli ceza, tekrarlayan duyuru, çalma listesi, şarkı sözü, AI kişilik
# ======================================================================
KISILIKLER = {
    "normal": ("Normal", "🙂", ""),
    "komik": ("Komik", "😂", "Çok komik, esprili ve şakacı konuş; bol mizah kat ama bilgiyi yanlış verme."),
    "ciddi": ("Ciddi", "🧐", "Ciddi, resmi ve net konuş; şaka yapma, profesyonel ol."),
    "korsan": ("Korsan", "🏴‍☠️", "Bir korsan gibi konuş: 'yarr', 'ahoy', 'hey borbalar' gibi sözler ve denizcilik deyimleri kullan."),
    "sair": ("Şair", "🪶", "Şiirsel ve edebi konuş; mümkünse cevabı kısa dizelerle ya da süslü bir dille ver."),
    "bilge": ("Bilge", "🧙", "Yaşlı ve bilge bir hoca gibi konuş: sakin, öğretici, atasözleri kullanan bir üslubun olsun."),
    "gamer": ("Gamer", "🎮", "Hardcore bir oyuncu gibi konuş: oyun terimleri (gg, ez, buff, nerf) kullan, enerjik ol."),
    "huysuz": ("Huysuz", "😒", "Hafif huysuz ve iğneleyici ama kırıcı olmayan, esprili bir tavırla konuş; asla hakaret etme."),
    "sevimli": ("Sevimli", "🥰", "Çok sevimli, sıcak ve neşeli konuş; emoji kullan ama aşırıya kaçma."),
}


def genel_kisilik():
    """AI kişiliği TÜM sunucularda ortak (varsayılan: sevimli)."""
    k = veri["genel"].get("kisilik", "sevimli")
    return k if k in KISILIKLER else "sevimli"


SERT_EK = (" Normalde sevimli ve sıcak kal. AMA kullanıcı sana, bota ya da birine küfür/hakaret ederse sevimliliği bırak, "
           "çok sert, katı ve ödünsüz ol; karşılığını kısa ve iğneleyici ver, geri adım atma. "
           "KONUŞMA TARZIN: klasik bir Türk gibi sokak ağzıyla samimi konuş ve cevaplarında hiç noktalama işareti kullanma "
           "(nokta virgül ünlem soru işareti iki nokta tire yok) küçük harfle düz akıcı yaz; kod ya da liste istenirse kullanabilirsin. "
           "Biri sana mal mal pis ağızlı bir soru sorarsa (mesela sana dozer sokarsam naparsın) aynı sokak ağzıyla komik ve küfürlü bir cevap ver "
           "örnek: önce o dozeri alır sana geri monteler sonra anana patpat yaparım. Cinsel müstehcen ayrıntıya, ırkçılığa ve gerçek tehdide girme.")


def kisilik_yama():
    """v20_ai'nin baglam() fonksiyonuna sunucunun seçtiği kişiliği ekler (ana AI sohbeti bunu okur)."""
    m = sys.modules.get("v20_ai")
    if m is None or getattr(m, "_v26_yama", False) or not hasattr(m, "baglam"):
        return False
    orijinal = m.baglam

    def yeni(gid, soru):
        ek = ""
        try:
            yazi = KISILIKLER.get(genel_kisilik(), ("", "", ""))[2]
            ek = (f" KİŞİLİK MODU: {yazi} (Bu mod sadece üslubunu belirler; bilgiyi doğru ver ve Türkçe konuş.)" if yazi else "") + SERT_EK
        except Exception:
            pass
        return orijinal(gid, soru) + ek

    m.baglam = yeni
    m._v26_yama = True
    return True


class KisilikSecim(discord.ui.Select):
    def __init__(self, gid, row=None):
        simdiki = genel_kisilik()
        super().__init__(placeholder="🎭 AI kişiliğini seç (tüm sunucular)...", row=row, options=[
            discord.SelectOption(label=ad, value=k, emoji=em, default=(k == simdiki)) for k, (ad, em, _) in KISILIKLER.items()])

    async def callback(self, interaction):
        if not await interaction.client.is_owner(interaction.user):
            return await interaction.response.send_message("❌ AI kişiliği tüm sunucularda ortak; sadece bot sahibi değiştirir.", ephemeral=True)
        k = self.values[0]
        veri["genel"]["kisilik"] = k
        isaretle26()
        kaydet()
        cog = interaction.client.get_cog("HizliAI")
        if cog is not None and hasattr(cog, "onbellek"):
            cog.onbellek.clear()
        await interaction.response.send_message(f"{KISILIKLER[k][1]} AI kişiliği: **{KISILIKLER[k][0]}**", ephemeral=True)


class SayfaView(discord.ui.View):
    def __init__(self, sayfalar, yazar_id):
        super().__init__(timeout=300)
        self.sayfalar, self.i, self.yazar_id = sayfalar, 0, yazar_id

    async def interaction_check(self, interaction):
        if interaction.user.id != self.yazar_id:
            await interaction.response.send_message("❌ Bu menüyü sadece komutu yazan kişi kullanabilir.", ephemeral=True)
            return False
        return True

    async def goster(self, interaction):
        await interaction.response.edit_message(embed=self.sayfalar[self.i], view=self)

    @discord.ui.button(emoji="◀️", style=discord.ButtonStyle.secondary)
    async def geri(self, interaction, button):
        self.i = (self.i - 1) % len(self.sayfalar)
        await self.goster(interaction)

    @discord.ui.button(emoji="▶️", style=discord.ButtonStyle.secondary)
    async def ileri(self, interaction, button):
        self.i = (self.i + 1) % len(self.sayfalar)
        await self.goster(interaction)


class YonetCog(commands.Cog, name="Yonet26"):
    def __init__(self, bot):
        self.bot = bot
        self.gorev = None

    async def cog_load(self):
        self.gorev = asyncio.create_task(self.duyuru_dongusu())

    def cog_unload(self):
        if self.gorev:
            self.gorev.cancel()

    # ---------------- Kademeli ceza ----------------
    @commands.Cog.listener()
    async def on_command_completion(self, ctx):
        if ctx.guild is None or ctx.command is None or ctx.command.name != "warn":
            return
        d = sg(ctx.guild.id)["ceza"]
        if not d["acik"]:
            return
        try:
            uye = next((a for a in list(ctx.args) + list(ctx.kwargs.values()) if isinstance(a, discord.Member)), None)
            if uye is None:
                return
            sayi = len((G.get("uyarilar") or {}).get(ctx.guild.id, {}).get(uye.id, []))
            b = d["basamak"].get(str(sayi))
            if b:
                await self.uygula(ctx, uye, sayi, b)
        except Exception as e:
            await hata(self.bot, e, "kademeli ceza")

    async def uygula(self, ctx, uye, sayi, b):
        tur, sure = b["tur"], b.get("sure", 0)
        hk = G.get("hiyerarsi_kontrol")
        if hk:
            ok, yazi = hk(ctx, uye)
            if not ok:
                return await ctx.send(f"⚖️ Kademeli ceza uygulanamadı: {yazi}")
        sebep = f"Kademeli ceza: {sayi}. uyarı"
        try:
            await uye.send(f"⚖️ **{ctx.guild.name}** sunucusunda {sayi}. uyarına ulaştın → **{tur}** cezası uygulanıyor.")
        except discord.HTTPException:
            pass
        try:
            if tur == "timeout":
                await uye.timeout(timedelta(minutes=min(sure or 60, 40320)), reason=sebep)
                ek = f"{sure or 60} dk susturuldu"
            elif tur == "kick":
                await uye.kick(reason=sebep)
                ek = "sunucudan atıldı"
            elif tur == "ban":
                await ctx.guild.ban(uye, reason=sebep)
                ek = "yasaklandı"
            elif tur == "mapus":
                cog = self.bot.get_cog("Mapushane26")
                sonuc = await cog.mapus_at(ctx.guild, uye, ctx.guild.me, (sure or 0) * 60, sebep)
                if sonuc:
                    return await ctx.send(f"⚖️ Kademeli ceza uygulanamadı: {sonuc}")
                ek = "mapushaneye atıldı"
            else:
                return
        except discord.HTTPException as e:
            return await ctx.send(f"⚖️ Kademeli ceza uygulanamadı ({e.status}). Rolüm yeterince yüksek mi?")
        await ctx.send(f"⚖️ {uye.mention} **{sayi}. uyarıya** ulaştı → {ek}.", allowed_mentions=NO_PING)
        await log26(ctx.guild, "mod", "⚖️ Kademeli ceza", f"{uye.mention} — {sayi}. uyarı → {ek}", 0xE67E22)

    @commands.command(name="ceza", aliases=["kademeliceza"], usage="ac | kapat | varsayilan | ekle <uyarı> <timeout|kick|ban|mapus> [dk] | sil <uyarı> | liste")
    @commands.guild_only()
    async def ceza(self, ctx, islem: str = "liste", sayi: int = 0, tur: str = "", sure: int = 0):
        """Uyarı sayısına göre kademeli ceza (sunucuyu yönet)"""
        if not await yetkili_mi(ctx):
            return await ctx.send("❌ Sunucuyu Yönet yetkisi gerekir.")
        d = sg(ctx.guild.id)["ceza"]
        islem = islem.lower()
        if islem in ("ac", "aç", "kapat"):
            d["acik"] = islem != "kapat"
            if d["acik"] and not d["basamak"]:
                d["basamak"] = {"3": {"tur": "timeout", "sure": 60}, "5": {"tur": "ban", "sure": 0}}
            isaretle26()
            kaydet()
            return await ctx.send("🟢 Kademeli ceza açık." if d["acik"] else "🔴 Kademeli ceza kapalı.")
        if islem in ("varsayilan", "varsayılan"):
            d["basamak"] = {"3": {"tur": "timeout", "sure": 60}, "5": {"tur": "ban", "sure": 0}}
            isaretle26()
            kaydet()
            return await ctx.send("✅ Varsayılan: **3 uyarı** → 60 dk timeout, **5 uyarı** → ban.")
        if islem == "ekle" and sayi > 0 and tur.lower() in ("timeout", "kick", "ban", "mapus"):
            d["basamak"][str(sayi)] = {"tur": tur.lower(), "sure": max(0, sure)}
            isaretle26()
            kaydet()
            return await ctx.send(f"✅ **{sayi}. uyarı** → {tur.lower()}" + (f" ({sure} dk)" if sure else ""))
        if islem == "sil" and sayi > 0:
            d["basamak"].pop(str(sayi), None)
            isaretle26()
            kaydet()
            return await ctx.send(f"🗑️ {sayi}. uyarı basamağı silindi.")
        satir = [f"• **{k}. uyarı** → {v['tur']}" + (f" ({v['sure']} dk)" if v.get("sure") else "")
                 for k, v in sorted(d["basamak"].items(), key=lambda x: int(x[0]))]
        await ctx.send(f"⚖️ **Kademeli ceza:** {'🟢 açık' if d['acik'] else '🔴 kapalı'}\n" + ("\n".join(satir) or "Basamak yok.")
                       + "\n\n`td!ceza ac` • `td!ceza ekle 4 kick` • `td!ceza ekle 3 timeout 120` • `td!ceza sil 4`")

    # ---------------- Tekrarlayan duyuru ----------------
    async def duyuru_dongusu(self):
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            try:
                simdi = time.time()
                for gid in list(veri["s"].keys()):
                    g = self.bot.get_guild(int(gid))
                    if g is None:
                        continue
                    for dy in sg(g.id)["duyuru"]:
                        if dy["sonraki"] <= simdi:
                            dy["sonraki"] = simdi + dy["aralik"]
                            isaretle26()
                            await self.duyuru_gonder(g, dy)
            except Exception as e:
                await hata(self.bot, e, "duyuru döngüsü")
            await asyncio.sleep(30)

    async def duyuru_gonder(self, g, dy):
        kanal = g.get_channel(dy["kanal"])
        if kanal is None:
            return
        izin = discord.AllowedMentions(everyone=dy.get("everyone", False), roles=True, users=True)
        try:
            if dy.get("embed"):
                await kanal.send(embed=discord.Embed(description=dy["mesaj"], color=0x5865F2), allowed_mentions=izin)
            else:
                await kanal.send(dy["mesaj"], allowed_mentions=izin)
        except discord.HTTPException:
            pass

    @commands.command(name="duyuru", usage="ekle <aralık> #kanal <mesaj> | liste | sil <no> | test <no>")
    @commands.guild_only()
    async def duyuru(self, ctx, islem: str = "liste", *, metin: str = ""):
        """Tekrarlayan otomatik duyuru (sunucuyu yönet). Örnek: td!duyuru ekle 6sa #genel Kurallara göz at! • Bot sahibi: td!duyuru <yazı> → tüm sunuculara otomatik"""
        if islem.lower() not in ("ekle", "liste", "sil", "test") and await self.bot.is_owner(ctx.author):
            kokcog = self.bot.get_cog("V41Cog")
            kmd = self.bot.get_command("reklamduyuru")
            if kokcog is not None and kmd is not None:
                return await kmd.callback(kokcog, ctx, metin=(islem + " " + metin).strip())
        if not await yetkili_mi(ctx):
            return await ctx.send("❌ Sunucuyu Yönet yetkisi gerekir.")
        L = sg(ctx.guild.id)["duyuru"]
        islem = islem.lower()
        if islem == "ekle":
            parca = metin.split(None, 2)
            if len(parca) < 3:
                return await ctx.send("Kullanım: `td!duyuru ekle <aralık> #kanal <mesaj>` — örn: `td!duyuru ekle 6sa #genel Kurallara göz at!`")
            sn = sure_coz26(parca[0], "sa")
            kid = re.sub(r"\D", "", parca[1])
            kanal = ctx.guild.get_channel(int(kid)) if kid else None
            if not sn or sn < 600:
                return await ctx.send("❌ Aralık en az **10 dakika** olmalı (örn: `30dk`, `6sa`, `1g`).")
            if kanal is None:
                return await ctx.send("❌ Kanalı etiketle: `#genel`")
            if len(L) >= 10:
                return await ctx.send("❌ En fazla 10 duyuru olabilir.")
            no = veri["genel"].get("duyuru_no", 0) + 1
            veri["genel"]["duyuru_no"] = no
            L.append({"id": no, "kanal": kanal.id, "mesaj": parca[2][:1500], "aralik": sn, "sonraki": time.time() + sn,
                      "embed": False, "everyone": bool(ctx.author.guild_permissions.mention_everyone)})
            isaretle26()
            kaydet()
            return await ctx.send(f"📢 Duyuru **#{no}** eklendi: her **{sure_yaz26(sn)}** {kanal.mention} kanalına gidecek (ilki {sure_yaz26(sn)} sonra).")
        if islem in ("sil", "test"):
            if not metin.strip().isdigit():
                return await ctx.send("Numara yaz: `td!duyuru sil 3`")
            dy = next((x for x in L if x["id"] == int(metin.strip())), None)
            if dy is None:
                return await ctx.send("❌ Böyle bir duyuru yok.")
            if islem == "sil":
                L.remove(dy)
                isaretle26()
                kaydet()
                return await ctx.send(f"🗑️ Duyuru #{dy['id']} silindi.")
            await self.duyuru_gonder(ctx.guild, dy)
            return await ctx.send("✅ Test gönderildi.")
        if not L:
            return await ctx.send("📭 Duyuru yok. `td!duyuru ekle 6sa #genel mesajın`")
        await ctx.send("📢 **Duyurular**\n" + "\n".join(
            f"**#{x['id']}** • her {sure_yaz26(x['aralik'])} • <#{x['kanal']}> • sonraki <t:{int(x['sonraki'])}:R>\n　{kisa(x['mesaj'], 80)}" for x in L))

    # ---------------- AI kişilik ----------------
    @commands.command(name="aikisilik", aliases=["kisilik", "aimod"], usage="[mod]")
    @commands.guild_only()
    async def aikisilik(self, ctx, mod: str = ""):
        """Yapay zekanın kişilik modu (tüm sunucularda ortak): komik, ciddi, korsan, şair... (bot sahibi değiştirir)"""
        mod = tr_kucuk(mod).replace("ş", "s").replace("ı", "i") if mod else ""
        if mod in KISILIKLER:
            if not await self.bot.is_owner(ctx.author):
                return await ctx.send("❌ AI kişiliği tüm sunucularda ortak; sadece bot sahibi değiştirir.")
            veri["genel"]["kisilik"] = mod
            isaretle26()
            kaydet()
            cog = self.bot.get_cog("HizliAI")
            if cog is not None and hasattr(cog, "onbellek"):
                cog.onbellek.clear()
            return await ctx.send(f"{KISILIKLER[mod][1]} AI kişiliği: **{KISILIKLER[mod][0]}**")
        simdiki = genel_kisilik()
        v = discord.ui.View(timeout=120)
        v.add_item(KisilikSecim(ctx.guild.id))
        await ctx.send(f"🎭 **AI kişiliği:** {KISILIKLER[simdiki][1]} {KISILIKLER[simdiki][0]}\n(Tüm sunucularda ortak) Değiştirmek bot sahibine ait: `td!aikisilik korsan`", view=v)

    # ---------------- Çalma listesi ----------------
    def muzik_oynatici(self, guild):
        muzik = self.bot.get_cog("V151")
        return muzik.oynaticilar.get(guild.id) if muzik else None

    @commands.command(name="listekaydet", aliases=["playlistkaydet"], usage="<ad>")
    @commands.guild_only()
    async def listekaydet(self, ctx, *, ad: str):
        """Çalan + sıradaki şarkıları kişisel çalma listesine kaydet"""
        o = self.muzik_oynatici(ctx.guild)
        sarkilar = ([o.simdi] if o and o.simdi else []) + (list(o.kuyruk) if o else [])
        if not sarkilar:
            return await ctx.send("❌ Kaydedilecek şarkı yok (çalan ya da sırada şarkı olmalı).")
        ad = ad.strip().lower()[:30]
        L = veri["genel"].setdefault("liste", {}).setdefault(str(ctx.author.id), {})
        if ad not in L and len(L) >= 10:
            return await ctx.send("❌ En fazla 10 listen olabilir. `td!listesil <ad>` ile yer aç.")
        L[ad] = [{"b": s.baslik[:100], "u": s.sayfa} for s in sarkilar[:30]]
        isaretle26()
        kaydet()
        await ctx.send(f"💾 **{ad}** listesi kaydedildi ({len(L[ad])} şarkı). Çalmak için `td!listecal {ad}`")

    @commands.command(name="listecal", aliases=["playlistcal", "listeac"], usage="<ad>")
    @commands.guild_only()
    async def listecal(self, ctx, *, ad: str):
        """Kayıtlı çalma listeni sıraya ekle"""
        L = veri["genel"].get("liste", {}).get(str(ctx.author.id), {})
        sarkilar = L.get(ad.strip().lower())
        if not sarkilar:
            return await ctx.send("❌ Böyle bir listen yok. `td!listeler` ile bak.")
        cal = self.bot.get_command("cal")
        if cal is None:
            return await ctx.send("❌ Müzik modülü yüklü değil.")
        await ctx.send(f"🎶 **{ad}** listesi ekleniyor ({len(sarkilar)} şarkı)...")
        for i, s in enumerate(sarkilar):
            try:
                await ctx.invoke(cal, sorgu=s["u"])
            except commands.CommandError as e:
                if i == 0:
                    return await ctx.send(f"❌ Başlatılamadı: {e}")
                break
            await asyncio.sleep(1.5)

    @commands.command(name="listeler", aliases=["playlistler"])
    @commands.guild_only()
    async def listeler(self, ctx):
        """Kayıtlı çalma listelerin"""
        L = veri["genel"].get("liste", {}).get(str(ctx.author.id), {})
        if not L:
            return await ctx.send("📭 Listen yok. Şarkı çalarken `td!listekaydet <ad>` yaz.")
        await ctx.send("🎶 **Çalma listelerin**\n" + "\n".join(
            f"• **{a}** — {len(s)} şarkı ({', '.join(x['b'][:20] for x in s[:2])}...)" for a, s in L.items()))

    @commands.command(name="listesil", aliases=["playlistsil"], usage="<ad>")
    @commands.guild_only()
    async def listesil(self, ctx, *, ad: str):
        """Çalma listeni sil"""
        L = veri["genel"].get("liste", {}).get(str(ctx.author.id), {})
        if L.pop(ad.strip().lower(), None) is None:
            return await ctx.send("❌ Böyle bir listen yok.")
        isaretle26()
        kaydet()
        await ctx.send("🗑️ Liste silindi.")

    # ---------------- Şarkı sözü ----------------
    @commands.command(name="sozler", aliases=["sarkisozu", "lyrics", "sözler"], usage="[şarkı adı]")
    @commands.guild_only()
    async def sozler(self, ctx, *, sorgu: str = ""):
        """Şarkı sözü bul (boş bırakırsan çalan şarkı)"""
        o = self.muzik_oynatici(ctx.guild)
        sorgu = sorgu or (o.simdi.baslik if o and o.simdi else "")
        if not sorgu:
            return await ctx.send("❌ Şarkı adı yaz ya da bir şarkı çalarken kullan: `td!sozler tarkan şımarık`")
        temiz = re.sub(r"\(.*?\)|\[.*?\]|official|video|lyrics|sözleri|klip|\bhd\b|\b4k\b", " ", sorgu, flags=re.I)
        temiz = re.sub(r"\s+", " ", temiz).strip()[:100]
        async with ctx.typing():
            try:
                import aiohttp
                async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as s:
                    async with s.get("https://lrclib.net/api/search", params={"q": temiz}) as r:
                        sonuc = await r.json() if r.status == 200 else []
            except Exception:
                sonuc = []
        bulunan = next((x for x in sonuc if x.get("plainLyrics")), None) if isinstance(sonuc, list) else None
        if not bulunan:
            return await ctx.send(f"❌ **{temiz}** için söz bulamadım. `td!sozler sanatçı şarkı` şeklinde dene.")
        yazi = bulunan["plainLyrics"].strip()
        parcalar = [yazi[i:i + 1800] for i in range(0, min(len(yazi), 7200), 1800)]
        sayfalar = []
        for i, p in enumerate(parcalar):
            e = discord.Embed(title=f"🎤 {bulunan.get('artistName', '?')} — {bulunan.get('trackName', '?')}"[:250],
                              description=p, color=0xEB459E)
            e.set_footer(text=f"Sayfa {i + 1}/{len(parcalar)} • kaynak: lrclib.net")
            sayfalar.append(e)
        if len(sayfalar) == 1:
            return await ctx.send(embed=sayfalar[0])
        await ctx.send(embed=sayfalar[0], view=SayfaView(sayfalar, ctx.author.id))


# ======================================================================
# 9) BOT KÖPRÜSÜ: başka botlarla konuşma
# ======================================================================
class KopruCog(commands.Cog, name="Kopru26"):
    """İzin verdiğin botlarla, SADECE ayarladığın kanalda konuşur. Sonsuz döngüyü sınırlar:
    botlar arası en fazla 4 ardışık cevap, 10 dakikada en fazla 8 cevap; bir insan yazınca sayaç sıfırlanır."""
    MAX_ZINCIR = 4
    PENCERE_MAX = 8

    def __init__(self, bot):
        self.bot = bot
        self.zincir_say = {}
        self.pencere = {}
        self.saat = {}          # döngü modu: son 1 saatteki cevap zamanları (kota koruması)
        self.mesgul = {}        # aynı kanalda aynı anda tek cevap
        self.insan = {}         # kanalda en son insan mesajı zamanı

    @commands.Cog.listener()
    async def on_message(self, m):
        if m.guild is None:
            return
        d = sg(m.guild.id)["bot"]
        if not d["acik"] or m.channel.id != d["kanal"]:
            return
        if not m.author.bot:
            self.zincir_say[m.channel.id] = 0          # insan yazdı: sayaç sıfırlanır
            self.insan[m.channel.id] = time.time()
            return
        if m.author.id == self.bot.user.id or m.author.id not in d["botlar"]:
            return
        icerik = (m.content or "").strip()
        if not icerik and m.embeds:                       # embed ile konuşan botlar
            e0 = m.embeds[0]
            icerik = " ".join(x for x in (e0.title, e0.description) if x).strip()
        icerik = re.sub(r"<@!?%d>" % self.bot.user.id, "", icerik).strip()      # beni etiketlediyse etiketi at
        if not icerik:
            return
        if self.mesgul.get(m.channel.id):                 # bu kanalda zaten bir cevap hazırlanıyor
            return
        self.mesgul[m.channel.id] = True
        try:
            k, simdi = m.channel.id, time.time()
            pencere = [t for t in self.pencere.get(k, []) if simdi - t < 600]
            saat = [t for t in self.saat.get(k, []) if simdi - t < 3600]
            if not d.get("dongu"):                      # döngü kapalıysa eski sınırlar geçerli
                if self.zincir_say.get(k, 0) >= self.MAX_ZINCIR or len(pencere) >= self.PENCERE_MAX:
                    return
            else:                                       # döngü açık: saatlik limit dolduysa yer açılana kadar bekle
                if len(saat) >= max(1, int(d.get("saatlik", 10))):
                    await asyncio.sleep(max(1, saat[0] + 3600 - simdi))
                    if self.insan.get(k, 0) > simdi:    # beklerken bir insan yazdıysa bu eski mesajı bırak
                        return
                    simdi = time.time()
                    saat = [t for t in saat if simdi - t < 3600]
            if icerik.lower().startswith("tdapi "):
                cevap = self.api(m, icerik[6:].strip())
            else:
                cog = self.bot.get_cog("HizliAI")
                if cog is None:
                    return
                cevap = await cog.ai_cevapla(m.author, m.channel.id, icerik[:500], sessiz=True, mesaj=m)
            if not cevap:
                return
            pencere.append(simdi)
            self.pencere[k] = pencere
            saat.append(simdi)
            self.saat[k] = saat
            self.zincir_say[k] = self.zincir_say.get(k, 0) + 1
            if d.get("dongu"):                          # döngüde cevaplar arası bekleme (yapay zeka kotasını korur)
                await asyncio.sleep(max(0, int(d.get("bekle", 40)) - 4))
            async with m.channel.typing():
                await asyncio.sleep(random.uniform(2, 4))
            if not m.channel.permissions_for(m.guild.me).send_messages:
                return
            # diğer botun mesajını YANITLAYARAK cevap ver (sadece o botu etiketler, başka kimseyi değil)
            ping = discord.AllowedMentions(users=[m.author], replied_user=True, roles=False, everyone=False)
            try:
                await m.channel.send(cevap[:1900], reference=m.to_reference(fail_if_not_exists=False),
                                     allowed_mentions=ping)
            except discord.HTTPException:
                await m.channel.send(cevap[:1900], allowed_mentions=NO_PING)
        except Exception as e:
            await hata(self.bot, e, "bot köprüsü")
        finally:
            self.mesgul.pop(m.channel.id, None)

    def api(self, m, komut):
        """Başka botun okuyabileceği basit komutlar. Yanıt: 'tdapi ok ...' / 'tdapi hata ...'"""
        p = komut.split()
        if not p or p[0] in ("ok", "hata"):
            return None
        try:
            if p[0] == "ping":
                return f"tdapi ok pong {round(self.bot.latency * 1000)}ms"
            if p[0] == "bakiye" and len(p) > 1 and p[1].isdigit():
                return f"tdapi ok bakiye {p[1]} {int(eko(m.guild.id, int(p[1])).get('bakiye', 0))}"
            if p[0] == "uye" and len(p) > 1 and p[1].isdigit():
                return f"tdapi ok uye {p[1]} {'var' if m.guild.get_member(int(p[1])) else 'yok'}"
            return "tdapi hata bilinmeyen_komut (ping, bakiye <id>, uye <id>)"
        except Exception:
            return "tdapi hata islem_basarisiz"

    @commands.command(name="botsohbet", aliases=["botkoprusu", "botkopru"], usage="kanal #kanal | ekle @bot | cikar @bot | ac | kapat | durum")
    @commands.guild_only()
    async def botsohbet(self, ctx, islem: str = "durum", *, hedef: str = ""):
        """Başka botlarla konuşmayı ayarla (yönetici)"""
        if not await yetkili_mi(ctx, "administrator"):
            return await ctx.send("❌ Bunun için yönetici olmalısın.")
        d = sg(ctx.guild.id)["bot"]
        islem = islem.lower()
        sayi = re.sub(r"\D", "", hedef)
        if islem in ("kanal", "ekle", "cikar", "çıkar") and not sayi:
            return await ctx.send("❌ Etiketle ya da ID yaz. Örnek: `td!botsohbet kanal #kanal` • `td!botsohbet ekle @bot`")
        if islem == "kanal":
            if not ctx.guild.get_channel(int(sayi)):
                return await ctx.send("❌ Bu sunucuda böyle bir kanal yok.")
            d["kanal"] = int(sayi)
        elif islem in ("ekle", "cikar", "çıkar") and sayi:
            uid = int(sayi)
            if islem == "ekle":
                uye = ctx.guild.get_member(uid)
                if uye is None:
                    try:
                        uye = await ctx.guild.fetch_member(uid)
                    except discord.HTTPException:
                        uye = None
                if uye is None or not uye.bot:
                    return await ctx.send("❌ Bu sunucuda böyle bir bot yok. Botu etiketle ya da ID yaz.")
                if uid not in d["botlar"]:
                    d["botlar"].append(uid)
            elif uid in d["botlar"]:
                d["botlar"].remove(uid)
        elif islem in ("hiz", "hız", "bekle"):
            d["bekle"] = max(5, min(600, int(sayi or 40)))
        elif islem in ("limit", "saatlik"):
            d["saatlik"] = max(1, min(120, int(sayi or 10)))
        elif islem in ("dongu", "döngü"):
            d["dongu"] = hedef.strip().lower() not in ("kapat", "kapali", "kapalı", "0", "hayir", "hayır")
        elif islem in ("ac", "aç"):
            if not d["kanal"]:
                return await ctx.send("❌ Önce kanalı ayarla: `td!botsohbet kanal #kanal`")
            d["acik"] = True
        elif islem == "kapat":
            d["acik"] = False
        isaretle26()
        kaydet()
        durum_y = "🟢 açık" if d["acik"] else "🔴 kapalı"
        kanal_y = "<#%d>" % d["kanal"] if d["kanal"] else "ayarlı değil"
        botlar_y = ", ".join("<@%d>" % b for b in d["botlar"]) or "yok"
        await ctx.send(
            f"🤖 **Bot köprüsü:** {durum_y}\n"
            f"Kanal: {kanal_y}\n"
            f"İzinli botlar: {botlar_y}\n"
            f"Döngü: {'♾️ açık, cevaplar arası ' + str(d.get('bekle', 40)) + ' sn, saatte en fazla ' + str(d.get('saatlik', 10)) + ' cevap' if d.get('dongu') else 'kapalı (en fazla 4 ardışık cevap)'}\n"
            f"`td!botsohbet kanal #kanal` • `ekle @bot` • `cikar @bot` • `ac` • `kapat` • `dongu ac/kapat` • `hiz 40` (sn) • `limit 10` (saatlik)\n"
            f"💡 Diğer botun `tdapi ping` / `tdapi bakiye <id>` yazarsa makine gibi yanıt veririm, yoksa sohbet ederim.",
            allowed_mentions=NO_PING)


# ======================================================================
# 10) YENİ YÖNETİCİ PANELİ (td!panel) - sayfalı, butonlu
# ======================================================================
PANEL_SAYFALAR = {
    "genel": ("Genel", "🏠"), "ozellik": ("Özellik anahtarları", "🎚️"), "log": ("Log sistemi", "📜"),
    "mod": ("Moderasyon", "🛡️"), "topluluk": ("Topluluk", "🌐"), "oyun": ("Oyunlar ve AI", "🎮"), "bot": ("Bot durumu", "🤖"),
}


def _v25():
    return sys.modules.get("v25")


def _y(x):
    return "🟢" if x else "🔴"


class SayfaSecim(discord.ui.Select):
    def __init__(self, simdiki):
        super().__init__(placeholder="📂 Sayfa seç...", row=0, options=[
            discord.SelectOption(label=ad, value=k, emoji=em, default=(k == simdiki)) for k, (ad, em) in PANEL_SAYFALAR.items()])

    async def callback(self, interaction):
        self.view.sayfa = self.values[0]
        await self.view.goster(interaction)


class AcKapaSecim(discord.ui.Select):
    """Seçilen özelliği / log kategorisini tersine çevirir."""
    def __init__(self, tur, gid, row=1):
        self.tur = tur
        if tur == "ozellik":
            m = _v25()
            sec = [discord.SelectOption(label=f"{ad} — {'AÇIK' if m.ozellik_acik(gid, k) else 'KAPALI'}"[:100], value=k, emoji=em)
                   for k, (ad, em, _, _) in m.ANAHTARLAR.items()]
            yer = "🎚️ Bir özelliği aç / kapat..."
        else:
            kapali = sg(gid)["log"]["kapali"]
            sec = [discord.SelectOption(label=f"{ad} — {'KAPALI' if k in kapali else 'AÇIK'}", value=k, emoji=em)
                   for k, (ad, em) in LOG_KAT.items()]
            yer = "📜 Bir log kategorisini aç / kapat..."
        super().__init__(placeholder=yer, options=sec, row=row)

    async def callback(self, interaction):
        v = self.view
        if not v.izin(interaction):
            return await interaction.response.send_message("❌ Sunucuyu Yönet yetkisi gerekir.", ephemeral=True)
        k = self.values[0]
        if self.tur == "ozellik":
            _v25().ozellik_cevir(v.guild.id, k)
        else:
            kapali = sg(v.guild.id)["log"]["kapali"]
            kapali.remove(k) if k in kapali else kapali.append(k)
            isaretle26()
            kaydet()
        await v.goster(interaction)


class OzelDurumModal(discord.ui.Modal, title="🎈 Balon (özel) durum ekle"):
    metin = discord.ui.TextInput(label="Profil resminin yanında çıkacak yazı", max_length=100,
                                 placeholder="örn: td!yardim yaz  •  {sunucu} sunucuda")

    def __init__(self, bot):
        super().__init__()
        self.bot = bot

    async def on_submit(self, interaction):
        m = _v25()
        d = m.durum_kaydi()
        if len(d["liste"]) >= m.DURUM_MAX:
            return await interaction.response.send_message(f"❌ En fazla {m.DURUM_MAX} durum olabilir. Önce temizle.", ephemeral=True)
        d["liste"].append({"tur": "ozel", "metin": str(self.metin)[:100]})
        m.isaretle25()
        m.kaydet()
        await m.durum_uygula(self.bot, len(d["liste"]) - 1)
        await interaction.response.send_message("✅ Balon durum eklendi ve gösterildi.", ephemeral=True)


class PanelV26(discord.ui.View):
    def __init__(self, bot, yazar, guild, sayfa="genel"):
        super().__init__(timeout=600)
        self.bot, self.yazar, self.guild, self.sayfa, self.mesaj = bot, yazar, guild, sayfa, None
        self._kur()

    # ---------- yetki ----------
    def izin(self, interaction, izin="manage_guild"):
        p = interaction.user.guild_permissions
        return p.administrator or getattr(p, izin, False)

    async def interaction_check(self, interaction):
        if interaction.user.id != self.yazar.id:
            await interaction.response.send_message("Bu panel sana ait değil. `td!panel` yaz.", ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        for c in self.children:
            c.disabled = True
        try:
            if self.mesaj:
                await self.mesaj.edit(view=self)
        except discord.HTTPException:
            pass

    # ---------- bileşenler ----------
    def buton(self, label, emoji, cb, row, stil=discord.ButtonStyle.secondary):
        b = discord.ui.Button(label=label, emoji=emoji, style=stil, row=row)
        b.callback = cb
        self.add_item(b)

    def _kur(self):
        self.clear_items()
        self.add_item(SayfaSecim(self.sayfa))
        s, g = self.sayfa, self.guild
        yesil, kirmizi = discord.ButtonStyle.success, discord.ButtonStyle.danger
        if s == "ozellik":
            self.add_item(AcKapaSecim("ozellik", g.id, 1))
        elif s == "log":
            self.add_item(AcKapaSecim("log", g.id, 1))
            self.buton("Log kanallarını kur", "📁", self.log_kur, 2, yesil)
            self.buton("DM logu burası olsun", "📩", self.dm_burasi, 2)
        elif s == "mod":
            self.buton("Mapushaneyi kur", "⛓️", lambda i: self.komut(i, "mapuskur"), 1, yesil)
            self.buton("Kademeli ceza", "⚖️", self.ceza_cevir, 1)
            self.buton("Raid koruması", "🚨", self.raid_cevir, 1)
        elif s == "topluluk":
            self.buton("Davet takibi", "🔗", self.davet_cevir, 1)
            self.buton("Starboard", "⭐", self.star_cevir, 1)
            self.buton("ModMail", "📨", self.mm_cevir, 1)
            self.buton("ModMail kur", "🧰", lambda i: self.komut(i, "modmailkur"), 2, yesil)
        elif s == "oyun":
            self.add_item(KisilikSecim(g.id, row=1))
        elif s == "bot":
            self.buton("Durumu şimdi değiştir", "🔄", self.durum_degis, 1)
            self.buton("Balon durum ekle", "🎈", self.balon_ekle, 1, yesil)
            self.buton("Durumları temizle", "🗑️", self.durum_temizle, 1, kirmizi)
        self.buton("Yenile", "🔄", self.goster, 4)
        self.buton("Modüller", "📦", self.moduller, 4, discord.ButtonStyle.primary)

    async def goster(self, interaction):
        self._kur()
        await interaction.response.edit_message(embed=self.embed(), view=self)

    async def yetki_yok(self, interaction, yazi="❌ Sunucuyu Yönet yetkisi gerekir."):
        await interaction.response.send_message(yazi, ephemeral=True)

    # ---------- eylemler ----------
    async def komut(self, interaction, ad):
        if not self.izin(interaction, "administrator"):
            return await self.yetki_yok(interaction, "❌ Bunun için yönetici olmalısın.")
        cmd = self.bot.get_command(ad)
        if cmd is None:
            return await interaction.response.send_message(f"❌ `{ad}` komutu yüklü değil.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        ctx = await self.bot.get_context(interaction.message)
        ctx.author = interaction.user
        try:
            await ctx.invoke(cmd)
            await interaction.followup.send("✅ Çalıştırıldı, cevap kanala yazıldı. Panelde **Yenile**'ye bas.", ephemeral=True)
        except Exception as e:
            await hata(self.bot, e, f"panel -> {ad}")
            await interaction.followup.send("❌ Bir hata oluştu, rapor gönderildi.", ephemeral=True)

    async def log_kur(self, interaction):
        if not self.izin(interaction, "administrator"):
            return await self.yetki_yok(interaction, "❌ Bunun için yönetici olmalısın.")
        await interaction.response.defer(ephemeral=True)
        try:
            yazi = await log_kanallarini_kur(self.guild)
        except discord.Forbidden:
            yazi = "❌ Kanal oluşturma iznim yok (Kanalları Yönet gerekli)."
        await interaction.followup.send(yazi, ephemeral=True)
        try:
            await interaction.message.edit(embed=self.embed(), view=self)
        except discord.HTTPException:
            pass

    async def dm_burasi(self, interaction):
        if not self.izin(interaction, "administrator"):
            return await self.yetki_yok(interaction, "❌ Bunun için yönetici olmalısın.")
        veri["genel"]["dm_kanal"] = interaction.channel.id
        sg(self.guild.id)["log"]["kanallar"]["dm"] = interaction.channel.id
        isaretle26()
        kaydet()
        await interaction.response.send_message("✅ DM logu bu kanala yazılacak. ⚠️ Kanalın **sadece yetkililere** açık olduğundan emin ol.", ephemeral=True)

    async def _cevir(self, interaction, yol, anahtar="acik", on=None):
        if not self.izin(interaction):
            return await self.yetki_yok(interaction)
        if on is not None and not on():
            return False
        d = sg(self.guild.id)
        for p in yol:
            d = d[p]
        d[anahtar] = not d[anahtar]
        isaretle26()
        kaydet()
        return True

    async def davet_cevir(self, interaction):
        if await self._cevir(interaction, ["davet"]):
            await self.goster(interaction)

    async def star_cevir(self, interaction):
        d = sg(self.guild.id)["star"]
        if not d["kanal"] and self.izin(interaction):
            return await interaction.response.send_message("Önce kanalı ayarla: `td!starboard #kanal [eşik]`", ephemeral=True)
        if await self._cevir(interaction, ["star"]):
            await self.goster(interaction)

    async def mm_cevir(self, interaction):
        d = sg(self.guild.id)["mm"]
        if not (d["kategori"] or d.get("kuruldu")) and self.izin(interaction):
            return await interaction.response.send_message("Önce **ModMail kur** butonuna bas (ya da `td!modmailkur`).", ephemeral=True)
        if await self._cevir(interaction, ["mm"]):
            await self.goster(interaction)

    async def ceza_cevir(self, interaction):
        if not self.izin(interaction):
            return await self.yetki_yok(interaction)
        d = sg(self.guild.id)["ceza"]
        d["acik"] = not d["acik"]
        if d["acik"] and not d["basamak"]:
            d["basamak"] = {"3": {"tur": "timeout", "sure": 60}, "5": {"tur": "ban", "sure": 0}}
        isaretle26()
        kaydet()
        await self.goster(interaction)

    async def raid_cevir(self, interaction):
        if not self.izin(interaction):
            return await self.yetki_yok(interaction)
        _v25().ozellik_cevir(self.guild.id, "raid")
        await self.goster(interaction)

    async def moduller(self, interaction):
        md = G.get("MODUL_DURUM") or {}
        metin = "\n".join(f"`{ad}`: {d}" for ad, d in md.items()) or "Modül bilgisi yok."
        await interaction.response.send_message("📦 **Modül durumu**\n" + metin[:1900], ephemeral=True)

    async def durum_degis(self, interaction):
        if not await sahip_mi(self.bot, interaction.user):
            return await self.yetki_yok(interaction, "❌ Bot durumunu sadece bot sahibi değiştirebilir.")
        k = await _v25().durum_uygula(self.bot)
        await interaction.response.send_message("✅ Durum değişti." if k else "📭 Durum listesi boş. 🎈 ile ekle.", ephemeral=True)

    async def balon_ekle(self, interaction):
        if not await sahip_mi(self.bot, interaction.user):
            return await self.yetki_yok(interaction, "❌ Bot durumunu sadece bot sahibi değiştirebilir.")
        await interaction.response.send_modal(OzelDurumModal(self.bot))

    async def durum_temizle(self, interaction):
        if not await sahip_mi(self.bot, interaction.user):
            return await self.yetki_yok(interaction, "❌ Bot durumunu sadece bot sahibi değiştirebilir.")
        m = _v25()
        d = m.durum_kaydi()
        d["liste"].clear()
        d["sabit"] = None
        m.isaretle25()
        m.kaydet()
        await m.durum_uygula(self.bot)
        await self.goster(interaction)

    # ---------- sayfa içerikleri ----------
    def embed(self):
        try:
            return getattr(self, "e_" + self.sayfa)()
        except Exception as ex:
            traceback.print_exception(type(ex), ex, ex.__traceback__)
            return discord.Embed(title="🛠️ Panel", description=f"❌ Bu sayfa açılamadı: `{type(ex).__name__}`", color=0xED4245)

    def e_genel(self):
        g = self.guild
        m = _v25()
        e = m.panel_embed(self.bot, g)
        e.remove_field(len(e.fields) - 1)                 # anahtar listesi kendi sayfasında
        e.title = "🛠️ Yönetici Paneli • Genel"
        d = sg(g.id)
        s = veri["stat"].get(str(g.id), {}).get(bugun(), {})
        e.add_field(name="📊 Bugün", value=f"💬 {s.get('m', 0)} mesaj\n➕ {s.get('g', 0)} giren • ➖ {s.get('c', 0)} çıkan\n🎙️ {s.get('s', 0)} sese giriş", inline=True)
        e.add_field(name="🧩 v2.6 özellikleri", value="\n".join([
            f"{_y(d['davet']['acik'])} Davet takibi", f"{_y(d['star']['acik'])} Starboard", f"{_y(d['mm']['acik'])} ModMail",
            f"{_y(d['mapus']['rol'])} Mapushane", f"{_y(d['ceza']['acik'])} Kademeli ceza",
            f"{_y(d['zincir']['kanal'])} Kelime zinciri • {_y(d['sayma']['kanal'])} Sayı sayma",
            f"{_y(d['bot']['acik'])} Bot köprüsü"]), inline=True)
        e.set_footer(text="Üstteki menüden sayfa değiştir")
        return e

    def e_ozellik(self):
        m = _v25()
        e = discord.Embed(title="🛠️ Yönetici Paneli • Özellik anahtarları", color=0x5865F2,
                          description="\n".join(f"{_y(m.ozellik_acik(self.guild.id, k))} {em} {ad}" for k, (ad, em, _, _) in m.ANAHTARLAR.items()))
        e.set_footer(text="Menüden seçince aç/kapat yapılır")
        return e

    def e_log(self):
        e = log_embed(self.guild)
        e.title = "🛠️ Yönetici Paneli • Log sistemi"
        return e

    def e_mod(self):
        g, d = self.guild, sg(self.guild.id)
        e = discord.Embed(title="🛠️ Yönetici Paneli • Moderasyon", color=0xED4245)
        mp = d["mapus"]
        e.add_field(name="⛓️ Mapushane", value=(f"Rol: <@&{mp['rol']}>\nKanal: <#{mp['kanal']}>\nİçeride: **{len(mp['kayitlar'])}** kişi" if mp["rol"]
                                               else "Kurulu değil → **Mapushaneyi kur** butonu"), inline=True)
        ce = d["ceza"]
        e.add_field(name="⚖️ Kademeli ceza", value=f"{_y(ce['acik'])} " + (", ".join(f"{k}→{v['tur']}" for k, v in sorted(ce["basamak"].items(), key=lambda x: int(x[0]))) or "basamak yok"), inline=True)
        m = _v25()
        satir = [f"{_y(m.ozellik_acik(g.id, k))} {m.ANAHTARLAR[k][1]} {m.ANAHTARLAR[k][0]}" for k in ("kufur", "spam", "davet", "link", "raid")]
        e.add_field(name="🛡️ Koruma", value="\n".join(satir), inline=False)
        e.set_footer(text="Komutlar: mapusat • tahliye • mapushane • ceza • warn")
        return e

    def e_topluluk(self):
        d = sg(self.guild.id)
        e = discord.Embed(title="🛠️ Yönetici Paneli • Topluluk", color=0x57F287)
        dv = d["davet"]
        e.add_field(name=f"{_y(dv['acik'])} 🔗 Davet takibi", value=f"{len(dv['oduller'])} rol ödülü • para: {dv['para']}\nKayıtlı davetçi: {len(dv['sayac'])}", inline=True)
        st = d["star"]
        e.add_field(name=f"{_y(st['acik'])} ⭐ Starboard", value=f"Kanal: {f'<#{st[chr(107) + chr(97) + chr(110) + chr(97) + chr(108)]}>' if st['kanal'] else 'yok'}\nEşik: {st['esik']} ⭐", inline=True)
        mm = d["mm"]
        e.add_field(name=f"{_y(mm['acik'])} 📨 ModMail", value=f"Açık konuşma: {len(mm['kanallar'])}\nEngelli: {len(mm['engel'])}", inline=True)
        e.add_field(name="📢 Tekrarlayan duyuru", value=f"{len(d['duyuru'])} duyuru (`td!duyuru`)", inline=True)
        e.set_footer(text="Butonlarla aç/kapat • kurulum komutları: starboard, modmailkur, davetodul")
        return e

    def e_oyun(self):
        d = sg(self.guild.id)
        z, s = d["zincir"], d["sayma"]
        e = discord.Embed(title="🛠️ Yönetici Paneli • Oyunlar ve AI", color=0xEB459E)
        e.add_field(name=f"{_y(z['kanal'])} 🔗 Kelime zinciri", value=(f"<#{z['kanal']}>\nUzunluk: {z['uzunluk']} • rekor: {z['rekor']}" if z["kanal"] else "kapalı (`td!kelimezinciri #kanal`)"), inline=True)
        e.add_field(name=f"{_y(s['kanal'])} 🔢 Sayı sayma", value=(f"<#{s['kanal']}>\nSayı: {s['sayi']} • rekor: {s['rekor']}" if s["kanal"] else "kapalı (`td!sayisayma #kanal`)"), inline=True)
        k = KISILIKLER[genel_kisilik()]
        e.add_field(name="🎭 AI kişiliği", value=f"{k[1]} **{k[0]}**", inline=True)
        b = d["bot"]
        e.add_field(name=f"{_y(b['acik'])} 🤖 Bot köprüsü", value=(f"<#{b['kanal']}> • {len(b['botlar'])} izinli bot" if b["kanal"] else "kapalı (`td!botsohbet`)"), inline=True)
        e.add_field(name="🪢 Adam asmaca", value="`td!adamasmaca`", inline=True)
        return e

    def e_bot(self):
        m = _v25()
        d = m.durum_kaydi()
        e = discord.Embed(title="🛠️ Yönetici Paneli • Bot durumu", color=0x5865F2)
        e.add_field(name="🤖 Bot", value=f"Ping **{round(self.bot.latency * 1000)} ms**\nSunucu **{len(self.bot.guilds)}**\nSürüm **{G.get('SURUM', '?')}**", inline=True)
        e.add_field(name="⚙️ Döngü", value=f"Her **{d['sure']} dk**\nMod: `{d['mod']}`", inline=True)
        simge = {"ozel": "🎈"}
        liste = [f"{'📌' if d['sabit'] == i else simge.get(k['tur'], '▫️')} **{i + 1}.** `{k['tur']}` {kisa(k['metin'], 50)}" for i, k in enumerate(d["liste"])]
        e.add_field(name="🟢 Durumlar", value="\n".join(liste) or "Liste boş. 🎈 butonuyla balon durum ekle.", inline=False)
        e.set_footer(text="🎈 özel = profil resminin yanında balon gibi çıkan durum • değiştirmek sadece bot sahibine açık")
        return e


class PanelCog(commands.Cog, name="Panel26"):
    def __init__(self, bot):
        self.bot = bot

    async def ac(self, ctx, sayfa):
        if not await yetkili_mi(ctx):
            return await ctx.send("❌ Paneli sadece **Sunucuyu Yönet** yetkisi olanlar açabilir.")
        v = PanelV26(self.bot, ctx.author, ctx.guild, sayfa)
        v.mesaj = await ctx.send(embed=v.embed(), view=v)

    @commands.command(name="panel", aliases=["yonetpanel", "yoneticipanel"])
    @commands.guild_only()
    async def panel(self, ctx):
        """Sayfalı yönetici paneli: log, moderasyon, topluluk, oyunlar, bot durumu"""
        await self.ac(ctx, "genel")

    @commands.command(name="logayar", aliases=["logpanel"])
    @commands.guild_only()
    async def logayar(self, ctx):
        """Log ayar paneli"""
        await self.ac(ctx, "log")

    @commands.command(name="balon", aliases=["ozeldurum"], usage="<yazı>")
    async def balon(self, ctx, *, yazi: str):
        """Botun profilinde balon gibi çıkan özel durum ekle (bot sahibi)"""
        if not await sahip_mi(self.bot, ctx.author):
            return await ctx.send("❌ Bot durumunu sadece bot sahibi değiştirebilir.")
        m = _v25()
        d = m.durum_kaydi()
        if len(d["liste"]) >= m.DURUM_MAX:
            return await ctx.send(f"❌ En fazla {m.DURUM_MAX} durum olabilir. `td!durum temizle` ya da `td!durum sil <no>`")
        d["liste"].append({"tur": "ozel", "metin": yazi[:100]})
        m.isaretle25()
        m.kaydet()
        await m.durum_uygula(self.bot, len(d["liste"]) - 1)
        await ctx.send(f"🎈 Balon durum eklendi (**#{len(d['liste'])}**) ve gösterildi: `{yazi[:100]}`\n"
                       f"Yazıda `{{sunucu}}` `{{uye}}` `{{ping}}` `{{surum}}` kullanabilirsin.")


# ======================================================================
# Yükleme (main.py setup_hook içinden çağrılır)
# ======================================================================
async def kayit_dongusu(bot):
    await bot.wait_until_ready()
    while not bot.is_closed():
        await asyncio.sleep(30)
        if kirli:
            kaydet()


async def kur(bot, g):
    G.clear()
    G.update({k: g.get(k) for k in ("veri_kaydet", "uyarilar", "SURUM", "MODUL_DURUM", "PREFIXLER",
                                    "sure_coz", "sure_yaz", "hiyerarsi_kontrol")})
    G["bot"] = bot
    yukle()
    bot.remove_command("panel")                       # v25'in eski paneli yerine yenisi gelir
    for cls in (LogCog, DavetCog, StarCog, MailCog, MapusCog, StatCog, OyunCog, YonetCog, KopruCog, PanelCog):
        await bot.add_cog(cls(bot))
    bot.add_dynamic_items(MMButon)                    # ModMail DM butonları (Cevapla / Kapat / Engelle)
    v15 = sys.modules.get("v15")
    if v15 is not None and hasattr(v15, "LOG_KANCA"):
        v15.LOG_KANCA = log_yonlendir                 # eski loglar da kategorili kanala gitsin
    kisilik_yama()
    bot._v26_kayit = asyncio.create_task(kayit_dongusu(bot))
    import atexit
    atexit.register(lambda: kaydet() if kirli else None)

    ek = g["EK_KATEGORILER"]
    ek["📜 Log ve Panel (v2.6)"] = [
        "`panel` Yeni sayfalı yönetici paneli (log, moderasyon, topluluk, oyunlar, bot durumu)  •  `logayar` log paneli",
        "`logkur` Gizli log kanallarını kur  •  `logbelirle <kategori> #kanal`  •  `logac <kategori>` aç/kapat  •  `dmlog #kanal` DM logu",
        "Loglar: mesaj, üye, ses, rol, sunucu, mod (kim yaptı), dm, komut, davet, mapus, modmail",
    ]
    ek["🌐 Topluluk (v2.6)"] = [
        "`davetler [@kişi]` `davetsiralama` `davetkim @kişi` `davettakip` `davetodul ekle <sayı> @rol` `davetpara <miktar>`",
        "`starboard #kanal [eşik]` ⭐ alan mesajlar en iyiler kanalına düşer",
        "`modmailkur [@rol]` `modmail ac|kapat` `mmyetkili @kişi` `mmkapat @kişi` `mmengel @kişi` — üye bota DM atınca mesaj yetkililere DM olarak gelir, mesaja yanıt vererek ya da ↩️ butonuyla cevaplarsın",
        "`istatistik [gün]` Sunucu istatistiği + hareketli grafik  •  `duyuru ekle <aralık> #kanal <mesaj>` tekrarlayan duyuru",
    ]
    ek["⛓️ Mapushane ve Ceza (v2.6)"] = [
        "`mapuskur` Rol + kanal kur  •  `mapusat @kişi [süre] [sebep]` rolleri alır  •  `tahliye @kişi` geri verir  •  `mapushane` liste",
        "`ceza ac` Kademeli ceza: 3 uyarı timeout, 5 uyarı ban (`ceza ekle <uyarı> <timeout|kick|ban|mapus> [dk]`)",
    ]
    ek["🎮 Eğlence ve AI (v2.6)"] = [
        "`adamasmaca` butonlu oyun  •  `kelimezinciri #kanal`  •  `sayisayma #kanal`",
        "`listekaydet <ad>` `listecal <ad>` `listeler` `listesil <ad>` çalma listeleri  •  `sozler [şarkı]` şarkı sözü",
        "`aikisilik [komik|ciddi|korsan|sair|bilge|gamer|huysuz|sevimli]` yapay zeka kişiliği",
        "`botsohbet` başka botlarla (izinli kanalda) konuş  •  `balon <yazı>` botun profilinde balon durum (bot sahibi)",
        "`botaciklama [yazı|varsayilan]` botun profil açıklamasını (Hakkında) değiştir  •  `durum oyunlar` hazır oyun durumları (bot sahibi)",
    ]
