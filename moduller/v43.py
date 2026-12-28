# -*- coding: utf-8 -*-
"""
THEDLAX BOT v43 - Otomatik ödüller

Artık komut yazmak gerekmez: kullanıcı herhangi bir sunucuda mesaj yazınca süresi dolmuş ödüller kendiliğinden yatar.
- td!gunluk (24 saat)           - td!haftalik (7 gün)
- td!premiumgunluk (PREMIUM)    - td!premiumaylik (Max/Ultra aylık altın)
Manuel komutlar yine çalışır (aynı bekleme süresini paylaşır, çift ödül yok).
Bildirim: varsayılan 🎁 tepkisi; kişi `td!otoodul bildirim dm|tepki|sessiz` ile değiştirebilir, `td!otoodul kapat` ile tamamen kapatabilir.
"""
import os
import sys
import json
import time
import random
import asyncio

import discord
from discord.ext import commands

DOSYA = "veri_v43.json"
DURUM = {"kirli": False}
veri = {"kapali": [], "mod": {}, "son": {}}       # kapali: otomatik ödülü kapatanlar, mod: {uid: "dm"|"sessiz"}, son: {uid: {...}}
KONTROL_ARA = 300                                 # aynı kişi için en fazla 5 dakikada bir kontrol
_SON_KONTROL = {}


def yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            v = json.load(f)
        for k in veri:
            if k in v and isinstance(v[k], type(veri[k])):
                veri[k] = v[k]
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        print(f"v43 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v43 verisi kaydedilemedi: {e!r}")


async def kaydet_dongusu():
    while True:
        await asyncio.sleep(60)
        if DURUM["kirli"]:
            kaydet()


def m(ad):
    return sys.modules[ad]


def para(n):
    return f"{int(n):,}".replace(",", ".")


# ---------------------------------------------------------------- ödül mantığı (komutlarla aynı kurallar, aynı alanlar)
def gunluk_al(uid):
    v15 = m("v15")
    e = v15.eko(0, uid)
    simdi = time.time()
    if simdi - e["gunluk"] < 86400:
        return None
    miktar = random.randint(200, 400)
    onceki = e["gunluk"]
    e["seri"] = (e.get("seri", 0) + 1) if onceki and simdi - onceki < 172800 else 1
    bonus = int(miktar * min(e["seri"] - 1, 10) * 0.10)
    miktar += bonus
    e["bakiye"] += miktar
    e["gunluk"] = simdi
    v15.isaretle()
    return f"🎁 Günlük **+{para(miktar)} 🪙**" + (f" (🔥 {e['seri']}. gün serisi)" if e["seri"] > 1 else "")


def haftalik_al(gid, uid):
    v15, v20, v36 = m("v15"), m("v20"), m("v36")
    e = v15.eko(0, uid)
    simdi = time.time()
    if simdi - e.get("haftalik", 0) < v36.HAFTALIK_BEKLEME:
        return None
    miktar = random.randint(2000, 4000)
    prem = v20.vip_mi(gid, uid)
    if prem:
        miktar = int(miktar * 1.5)
    e["bakiye"] += miktar
    e["haftalik"] = simdi
    v15.isaretle()
    return f"📅 Haftalık **+{para(miktar)} 🪙**" + (" (💎 PREMIUM +%50)" if prem else "")


async def premium_gunluk_al(message):
    v15, v20 = m("v15"), m("v20")
    gid, uid = message.guild.id, message.author.id
    if not v20.vip_mi(gid, uid):
        return None
    d = v20.veri["gunluk"].setdefault("global", {})
    simdi = time.time()
    kayit = d.get(str(uid), 0)
    if isinstance(kayit, dict):
        son, seri = kayit.get("son", 0), kayit.get("seri", 0)
    else:
        son, seri = kayit, (1 if kayit else 0)
    if simdi - son < v20.VIP_GUNLUK_SURE:
        return None
    seri = seri + 1 if (son and simdi - son <= v20.VIP_GUNLUK_SURE * 2) else 1
    d[str(uid)] = {"son": simdi, "seri": seri}
    v20.isaretle20()
    b = v20.KADEMELER[v20.kademe_al(gid, uid)]
    carpan = 1 + v20.VIP_SERI_BONUS * (min(seri, v20.VIP_SERI_MAX) - 1)
    miktar = int(v20.VIP_GUNLUK_PARA * b["gunluk"] * carpan)
    xp = int(v20.VIP_GUNLUK_XP * b["gunluk"] * carpan)
    v20.eko_ekle(gid, uid, miktar)
    if xp:
        await v15.xp_ekle(message.guild, message.author, xp, message.channel)
    return f"{b['emoji']} PREMIUM günlük **+{para(miktar)} 🪙 +{xp} XP**" + (f" (🔥 {seri}. gün serisi)" if seri > 1 else "")


def premium_aylik_al(bot, gid, uid):
    v20, v36 = m("v20"), m("v36")
    if not v20.vip_mi(gid, uid):
        return None
    if time.time() - v20.veri["aylik"].get(str(uid), 0) < v36.AYLIK_BEKLEME:
        return None
    cog = bot.get_cog("V36")
    if cog is None:
        return None
    ok, _ = cog.aylik_ver(uid, gid)
    if not ok:
        return None
    miktar = v20.KADEMELER[v20.kademe_al(gid, uid)].get("aylik", 0)
    return f"💎 PREMIUM aylık **+{para(miktar)} 🪙**"


async def otomatik_dagit(bot, message):
    """Süresi dolmuş tüm ödülleri yatırır, verilen kalemlerin listesini döner."""
    gid, uid = message.guild.id, message.author.id
    kalemler = []
    for hesap in (lambda: gunluk_al(uid), lambda: haftalik_al(gid, uid), lambda: premium_aylik_al(bot, gid, uid)):
        try:
            k = hesap()
        except Exception as e:
            print(f"v43 ödül hatası: {e!r}")
            continue
        if k:
            kalemler.append(k)
    try:
        k = await premium_gunluk_al(message)
        if k:
            kalemler.append(k)
    except Exception as e:
        print(f"v43 premium günlük hatası: {e!r}")
    return kalemler


class V43Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot or message.guild is None:
            return
        uid = message.author.id
        simdi = time.time()
        if simdi - _SON_KONTROL.get(uid, 0) < KONTROL_ARA or uid in veri["kapali"]:
            return
        _SON_KONTROL[uid] = simdi
        if len(_SON_KONTROL) > 5000:
            for k in [k for k, t in _SON_KONTROL.items() if simdi - t > KONTROL_ARA]:
                _SON_KONTROL.pop(k, None)
        kalemler = await otomatik_dagit(self.bot, message)
        if not kalemler:
            return
        veri["son"][str(uid)] = {"zaman": int(simdi), "kalem": kalemler}
        DURUM["kirli"] = True
        mod = veri["mod"].get(str(uid), "tepki")
        if mod == "dm":
            try:
                await message.author.send("🎁 **Otomatik ödüllerin yattı:**\n" + "\n".join(kalemler) + "\n_Kapatmak için: td!otoodul kapat_")
                return
            except (discord.Forbidden, discord.HTTPException):
                pass                                    # DM kapalıysa tepkiye düş
        if mod != "sessiz":
            try:
                await message.add_reaction("🎁")
            except (discord.Forbidden, discord.HTTPException):
                pass

    @commands.command(name="otoodul", aliases=["otomatikodul", "otoödül"], usage="[ac | kapat | bildirim tepki|dm|sessiz]")
    async def otoodul(self, ctx, islem: str = "", secim: str = ""):
        """🎁 Otomatik ödüller: günlük/haftalık/PREMIUM ödüllerin mesaj yazınca kendiliğinden yatması"""
        uid = ctx.author.id
        islem = islem.lower()
        if islem in ("ac", "aç", "on"):
            if uid in veri["kapali"]:
                veri["kapali"].remove(uid)
            kaydet()
        elif islem in ("kapat", "off"):
            if uid not in veri["kapali"]:
                veri["kapali"].append(uid)
            kaydet()
        elif islem == "bildirim":
            if secim.lower() not in ("tepki", "dm", "sessiz"):
                return await ctx.send("Kullanım: `td!otoodul bildirim tepki` • `dm` • `sessiz`")
            veri["mod"][str(uid)] = secim.lower()
            kaydet()
        acik = uid not in veri["kapali"]
        son = veri["son"].get(str(uid))
        yazi = (f"🎁 Otomatik ödül: **{'açık' if acik else 'kapalı'}** • Bildirim: **{veri['mod'].get(str(uid), 'tepki')}**\n"
                "Mesaj yazınca günlük, haftalık ve (PREMIUM'sa) PREMIUM günlük/aylık ödüllerin kendiliğinden yatar.\n"
                "`td!otoodul kapat` • `ac` • `bildirim tepki|dm|sessiz`")
        if son:
            yazi += f"\n\n**Son otomatik ödül** <t:{son['zaman']}:R>:\n" + "\n".join(son["kalem"])
        await ctx.send(yazi)


async def kur(bot, g):
    yukle()
    await bot.add_cog(V43Cog(bot))
    bot._v43_kayit = asyncio.create_task(kaydet_dongusu())
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🎁 Otomatik Ödüller (v4.3)"] = [
            "Artık komut yazmana gerek yok: **mesaj yazınca** günlük, haftalık ve PREMIUM günlük/aylık ödüllerin kendiliğinden yatar (🎁 tepkisi gelir)",
            "`otoodul [ac|kapat|bildirim tepki|dm|sessiz]` Otomatik ödül ayarların ve son ödülün",
        ]
