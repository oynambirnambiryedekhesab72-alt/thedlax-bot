# -*- coding: utf-8 -*-
"""
THEDLAX BOT v5.0 - 💹 Ekonomi+: ode (vergili transfer), loto, çiftlik, borsa, kredi, servet vergisi, ekonomipanel
Hepsi global cüzdanla çalışır (tüm sunucularda ortak). Otomatik duyuru/vergi sadece td!otoolay ac iken.
Veri: veri_v49.json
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

DOSYA = "veri_v49.json"
TR = datetime.timezone(datetime.timedelta(hours=3))
DURUM = {"kirli": False}
veri = {"loto": {"pot": 0, "bilet": {}, "gun": "", "son": None}, "ciftlik": {}, "borsa": {"fiyat": {}, "gecmis": {}, "son": 0},
        "port": {}, "kredi": {}, "ode": {}, "yakilan": 0, "vergi_hafta": ""}

ODE_VERGI, ODE_GUNLUK, ODE_MIN = 0.02, 250_000, 10
LOTO_BILET, LOTO_GUNLUK, LOTO_TABAN, LOTO_SAAT = 500, 20, 5_000, 21
KREDI_MAX, KREDI_FAIZ, KREDI_GUN = 20_000, 0.10, 7
VERGI_ESIK, VERGI_ORAN = 2_000_000, 0.01
MAHSULLER = {          # ad: (tohum, getiri, saat, emoji)
    "bugday": (200, 330, 2, "🌾"),
    "misir": (1000, 1800, 6, "🌽"),
    "cilek": (5000, 9800, 12, "🍓"),
    "kavun": (20000, 41000, 24, "🍈"),
}
TARLA = 3
HISSELER = {"DLAX": 400, "KRYP": 150, "ALTN": 900, "MEME": 60, "ROBO": 1200}
BORSA_ARA = 1800


def m(ad):
    return sys.modules[ad]


def para(n):
    return f"{int(n):,}".replace(",", ".")


def bugun():
    return datetime.datetime.now(TR).strftime("%Y-%m-%d")


def isaretle():
    DURUM["kirli"] = True


def oto_acik():
    try:
        return bool(m("v47").veri["son"].get("oto"))
    except Exception:
        return False


def bak(uid):
    return int(m("v15").eko(0, int(uid))["bakiye"])


def ver(uid, n):
    m("v15").eko_ekle(0, int(uid), int(n))
    m("v15").isaretle()


def al(uid, n):
    """Cüzdandan n düşer. Yetmiyorsa False."""
    n = int(n)
    if n < 0 or bak(uid) < n:
        return False
    m("v15").eko_ekle(0, int(uid), -n)
    m("v15").isaretle()
    return True


def yak(n):
    veri["yakilan"] += int(n)
    isaretle()


def yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            v = json.load(f)
        for k in veri:
            if k in v and type(v[k]) is type(veri[k]):
                veri[k] = v[k]
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        print(f"v49 verisi okunamadı: {e!r}")
    b = veri["borsa"]
    for s, f in HISSELER.items():
        b["fiyat"].setdefault(s, f)
        b["gecmis"].setdefault(s, f)


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v49 verisi kaydedilemedi: {e!r}")


async def kaydet_dongusu():
    while True:
        await asyncio.sleep(60)
        if DURUM["kirli"]:
            kaydet()


# ======================================================================= BORSA
def borsa_guncelle():
    b = veri["borsa"]
    if not b["son"]:
        b["son"] = time.time()
        isaretle()
        return
    adim = min(48, int((time.time() - b["son"]) // BORSA_ARA))
    if adim <= 0:
        return
    for _ in range(adim):
        for s, taban in HISSELER.items():
            f = b["fiyat"][s]
            b["gecmis"][s] = f
            # ortalamaya dönen rastgele yürüyüş (%-8..+8), taban fiyatın 0,25x–4x aralığında
            sapma = random.uniform(-0.08, 0.08) + (taban - f) / taban * 0.03
            b["fiyat"][s] = int(min(taban * 4, max(taban * 0.25, f * (1 + sapma))))
    b["son"] += (time.time() - b["son"]) // BORSA_ARA * BORSA_ARA
    isaretle()


# ======================================================================= LOTO
async def loto_cek(bot):
    l = veri["loto"]
    biletler = l["bilet"]
    toplam = sum(biletler.values())
    l["gun"] = bugun()
    if toplam <= 0:
        isaretle()
        return
    kazanan = random.choices(list(biletler), weights=list(biletler.values()))[0]
    odul = int(l["pot"] * 0.9)
    yak(l["pot"] - odul)
    ver(kazanan, odul)
    l["son"] = {"uid": kazanan, "odul": odul, "bilet": toplam, "gun": bugun()}
    l["pot"], l["bilet"] = 0, {}
    isaretle()
    if oto_acik():
        try:
            u = bot.get_user(int(kazanan)) or await bot.fetch_user(int(kazanan))
            await u.send(f"🎰 **Loto'yu sen kazandın!** +**{para(odul)} 🪙**")
        except Exception:
            pass


# ======================================================================= KREDİ / VERGİ
async def kredi_tahsil(bot):
    simdi = time.time()
    for uid, k in list(veri["kredi"].items()):
        if k["vade"] > simdi:
            continue
        borc = k["borc"]
        alinan = min(bak(uid), borc)
        if alinan:
            al(uid, alinan)
        kalan = borc - alinan
        veri["kredi"].pop(uid)
        isaretle()
        if kalan > 0:
            veri.setdefault("batik", {})[uid] = veri.get("batik", {}).get(uid, 0) + kalan


def vergi_kes():
    n = 0
    for uid, e in list(m("v15").eko_tum().items()):
        b = int(e.get("bakiye", 0))
        if b > VERGI_ESIK:
            v = int((b - VERGI_ESIK) * VERGI_ORAN)
            if v > 0 and al(uid, v):
                yak(v)
                n += v
    return n


async def dongu(bot):
    await bot.wait_until_ready()
    while True:
        try:
            borsa_guncelle()
            l = veri["loto"]
            simdi = datetime.datetime.now(TR)
            if simdi.hour >= LOTO_SAAT and l["gun"] != bugun():
                await loto_cek(bot)
            await kredi_tahsil(bot)
            hafta = f"{simdi.isocalendar()[0]}-W{simdi.isocalendar()[1]:02d}"
            if oto_acik() and simdi.weekday() == 0 and veri["vergi_hafta"] != hafta:
                veri["vergi_hafta"] = hafta
                vergi_kes()
                isaretle()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"v49 döngü hatası: {e!r}")
        await asyncio.sleep(120)


class V49Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # ---- ödeme
    @commands.command(name="ode", aliases=["parayolla", "ödeme"], usage="@kişi <miktar>")
    @commands.guild_only()
    async def ode(self, ctx, uye: discord.Member, miktar: int):
        """💸 Başkasına altın gönder (%2 vergi yakılır, günlük 250.000 sınır)"""
        if uye.bot or uye.id == ctx.author.id:
            return await ctx.send("❌ Geçersiz kişi.")
        if miktar < ODE_MIN:
            return await ctx.send(f"❌ En az {ODE_MIN} 🪙 gönderebilirsin.")
        g = veri["ode"].setdefault(str(ctx.author.id), {"gun": "", "n": 0})
        if g["gun"] != bugun():
            g["gun"], g["n"] = bugun(), 0
        if g["n"] + miktar > ODE_GUNLUK:
            return await ctx.send(f"❌ Günlük gönderme sınırı {para(ODE_GUNLUK)} 🪙 (bugün kalan: {para(ODE_GUNLUK - g['n'])}).")
        if not al(ctx.author.id, miktar):
            return await ctx.send("❌ Yetersiz altın.")
        vergi = max(1, int(miktar * ODE_VERGI))
        ver(uye.id, miktar - vergi)
        yak(vergi)
        g["n"] += miktar
        isaretle()
        await ctx.send(f"💸 {ctx.author.mention} → {uye.mention}: **{para(miktar - vergi)} 🪙** gönderildi (vergi: {para(vergi)}).",
                       allowed_mentions=discord.AllowedMentions.none())

    # ---- loto
    @commands.command(name="loto", aliases=["piyango"], usage="[bilet sayısı]")
    async def loto(self, ctx, adet: int = 0):
        """🎰 Günlük loto: bilet 500 🪙, her gün 21:00'de çekiliş, havuzun %90'ı kazanana"""
        l = veri["loto"]
        uid = str(ctx.author.id)
        if adet <= 0:
            sen = l["bilet"].get(uid, 0)
            son = l["son"]
            yazi = f"\nSon çekiliş: <@{son['uid']}> **{para(son['odul'])} 🪙** kazandı." if son else ""
            return await ctx.send(f"🎰 **Loto** • Havuz: **{para(l['pot'] or LOTO_TABAN)} 🪙** • Toplam bilet: {sum(l['bilet'].values())} • Senin biletin: {sen}\n"
                                  f"Bilet al: `td!loto <1-{LOTO_GUNLUK}>` ({LOTO_BILET} 🪙) • Çekiliş her gün {LOTO_SAAT}:00 (TR){yazi}",
                                  allowed_mentions=discord.AllowedMentions.none())
        sen = l["bilet"].get(uid, 0)
        if sen + adet > LOTO_GUNLUK:
            return await ctx.send(f"❌ Kişi başı günlük en fazla {LOTO_GUNLUK} bilet.")
        if not al(ctx.author.id, tdv(adet * LOTO_BILET)):
            return await ctx.send("❌ Yetersiz altın.")
        l["bilet"][uid] = sen + adet
        l["pot"] += adet * LOTO_BILET
        if l["pot"] == adet * LOTO_BILET:
            l["pot"] += LOTO_TABAN
        isaretle()
        await ctx.send(f"🎟️ **{adet} bilet** aldın, %10 TDV dahil (toplam {sen + adet}). Havuz: **{para(l['pot'])} 🪙**")

    @commands.command(name="lotocek")
    @commands.is_owner()
    async def lotocek(self, ctx):
        """🎰 (Bot sahibi) Lotoyu hemen çek (test)"""
        await loto_cek(self.bot)
        await ctx.send(f"Çekildi: {veri['loto']['son']}")

    # ---- çiftlik
    @commands.command(name="ciftlik", aliases=["çiftlik", "farm"], usage="[ek <ürün> | hasat]")
    async def ciftlik(self, ctx, islem: str = "", urun: str = ""):
        """🌾 Çiftlik: tohum ek, süre dolunca hasat et, kâr et (3 tarla)"""
        uid = str(ctx.author.id)
        t = veri["ciftlik"].setdefault(uid, [])
        simdi = time.time()
        islem = islem.lower()
        if islem == "ek":
            if urun not in MAHSULLER:
                return await ctx.send("❌ Ürünler: " + ", ".join(MAHSULLER))
            if len(t) >= TARLA:
                return await ctx.send(f"❌ {TARLA} tarlan da dolu. Hasat için `td!ciftlik hasat`.")
            tohum, getiri, saat, emoji = MAHSULLER[urun]
            if not al(ctx.author.id, tdv(tohum)):
                return await ctx.send(f"❌ Tohum {para(tdv(tohum))} 🪙 (TDV dahil), yetersiz altın.")
            t.append({"u": urun, "bitis": simdi + saat * 3600})
            isaretle()
            return await ctx.send(f"{emoji} **{urun}** ekildi (%10 TDV dahil: {para(tdv(tohum))} 🪙)! Hasat: <t:{int(simdi + saat * 3600)}:R>")
        if islem == "hasat":
            hazir = [x for x in t if x["bitis"] <= simdi]
            if not hazir:
                return await ctx.send("🌱 Henüz hasat edilecek bir şey yok.")
            kazanc = 0
            for x in hazir:
                kazanc += MAHSULLER[x["u"]][1]
                t.remove(x)
            try:
                kazanc = int(kazanc * m("v47").carpan() * m("v45").kaz_carpan(ctx.author.id))
            except Exception:
                pass
            ver(ctx.author.id, kazanc)
            isaretle()
            return await ctx.send(f"🧺 **{len(hazir)} tarlayı** hasat ettin: **+{para(kazanc)} 🪙**")
        satir = [f"{MAHSULLER[x['u']][3]} {x['u']} — " + ("✅ hazır" if x["bitis"] <= simdi else f"<t:{int(x['bitis'])}:R>") for x in t]
        fiyat = "\n".join(f"{e} `{a}`: {para(c)} → {para(g)} 🪙 • {s} saat" for a, (c, g, s, e) in MAHSULLER.items())
        await ctx.send(f"🌾 **Çiftliğin** ({len(t)}/{TARLA})\n" + ("\n".join(satir) or "_Tarlaların boş_") + f"\n\n{fiyat}\n`td!ciftlik ek <ürün>` • `td!ciftlik hasat`")

    # ---- borsa
    @commands.command(name="borsa", aliases=["hisse"], usage="[al|sat <sembol> <adet>]")
    async def borsa(self, ctx, islem: str = "", sembol: str = "", adet: int = 0):
        """💹 Borsa: 5 hisse, fiyatlar 30 dakikada bir değişir (al/sat %1 komisyon)"""
        borsa_guncelle()
        b = veri["borsa"]
        uid = str(ctx.author.id)
        p = veri["port"].setdefault(uid, {})
        islem, sembol = islem.lower(), sembol.upper()
        if islem in ("al", "sat"):
            if sembol not in b["fiyat"] or adet < 1:
                return await ctx.send("❌ Kullanım: `td!borsa al|sat <sembol> <adet>`")
            f = b["fiyat"][sembol]
            if islem == "al":
                toplam = int(f * adet * 1.01)
                if not al(ctx.author.id, toplam):
                    return await ctx.send(f"❌ Gerekli: **{para(toplam)} 🪙**")
                yak(toplam - f * adet)
                p[sembol] = p.get(sembol, 0) + adet
                isaretle()
                return await ctx.send(f"📈 **{adet} {sembol}** aldın ({para(f)}/adet, komisyon dahil {para(toplam)} 🪙).")
            if p.get(sembol, 0) < adet:
                return await ctx.send("❌ O kadar hissen yok.")
            net = int(f * adet * 0.99)
            p[sembol] -= adet
            if p[sembol] <= 0:
                p.pop(sembol)
            ver(ctx.author.id, net)
            yak(f * adet - net)
            isaretle()
            return await ctx.send(f"📉 **{adet} {sembol}** sattın: **+{para(net)} 🪙**")
        satir = []
        for s, f in b["fiyat"].items():
            eski = b["gecmis"][s]
            yon = "🟢▲" if f > eski else ("🔴▼" if f < eski else "⚪▬")
            satir.append(f"{yon} `{s}` **{para(f)} 🪙** ({(f - eski) / eski * 100:+.1f}%) • sende: {p.get(s, 0)}")
        deger = sum(b["fiyat"][s] * n for s, n in p.items())
        await ctx.send("💹 **Borsa**\n" + "\n".join(satir) + f"\nPortföy değerin: **{para(deger)} 🪙**\n`td!borsa al|sat <sembol> <adet>` • Yenileme: <t:{int(b['son'] + BORSA_ARA)}:R>")

    # ---- kredi
    @commands.command(name="kredi", aliases=["borc"], usage="[al <miktar> | ode]")
    async def kredi(self, ctx, islem: str = "", miktar: int = 0):
        """🏦 Kredi: en fazla 20.000 🪙, %10 faiz, 7 gün vade"""
        uid = str(ctx.author.id)
        k = veri["kredi"].get(uid)
        islem = islem.lower()
        if islem == "al":
            if k:
                return await ctx.send("❌ Önce mevcut borcunu öde: `td!kredi ode`")
            if veri.get("batik", {}).get(uid, 0) > 0:
                return await ctx.send(f"❌ Ödenmemiş eski borcun var: {para(veri['batik'][uid])} 🪙 (`td!kredi ode`)")
            if not 1_000 <= miktar <= KREDI_MAX:
                return await ctx.send(f"❌ Miktar 1.000 – {para(KREDI_MAX)} arasında olmalı.")
            borc = int(miktar * (1 + KREDI_FAIZ))
            veri["kredi"][uid] = {"borc": borc, "vade": time.time() + KREDI_GUN * 86400}
            ver(ctx.author.id, miktar)
            isaretle()
            return await ctx.send(f"🏦 **{para(miktar)} 🪙** kredi aldın. Geri ödeme: **{para(borc)} 🪙** • Vade: <t:{int(time.time() + KREDI_GUN * 86400)}:R>. Vade dolunca cüzdanından otomatik çekilir.")
        if islem == "ode":
            batik = veri.get("batik", {}).get(uid, 0)
            if k:
                if not al(ctx.author.id, k["borc"]):
                    return await ctx.send(f"❌ Borcun **{para(k['borc'])} 🪙**, yetersiz altın.")
                veri["kredi"].pop(uid)
                isaretle()
                return await ctx.send("✅ Borcunu ödedin, kredi kapandı.")
            if batik:
                n = min(batik, bak(ctx.author.id))
                if n <= 0 or not al(ctx.author.id, n):
                    return await ctx.send("❌ Ödeyecek altının yok.")
                veri["batik"][uid] = batik - n
                if veri["batik"][uid] <= 0:
                    veri["batik"].pop(uid)
                isaretle()
                return await ctx.send(f"✅ Eski borçtan **{para(n)} 🪙** ödedin.")
            return await ctx.send("Borcun yok.")
        if k:
            return await ctx.send(f"🏦 Borcun: **{para(k['borc'])} 🪙** • Vade: <t:{int(k['vade'])}:R> • `td!kredi ode`")
        await ctx.send(f"🏦 Kredi: `td!kredi al <1.000-{para(KREDI_MAX)}>` • %{int(KREDI_FAIZ * 100)} faiz • {KREDI_GUN} gün vade. Vade dolunca cüzdandan otomatik çekilir, yetmezse borç kalır ve yeni kredi alamazsın.")

    # ---- yönetici panel
    @commands.command(name="ekonomipanel", aliases=["ekopanel"])
    @commands.is_owner()
    async def ekonomipanel(self, ctx):
        """📊 (Bot sahibi) Ekonomi özeti: toplam altın, zenginler, yakılan altın, krediler"""
        tum = m("v15").eko_tum()
        bakiyeler = sorted(((int(e.get("bakiye", 0)), u) for u, e in tum.items()), reverse=True)
        toplam = sum(b for b, _ in bakiyeler)
        ilk = "\n".join(f"{i + 1}. <@{u}> {para(b)}" for i, (b, u) in enumerate(bakiyeler[:5]))
        kredi = sum(k["borc"] for k in veri["kredi"].values())
        e = discord.Embed(title="📊 Ekonomi paneli", color=0xFFCC00)
        e.add_field(name="Dolaşımdaki altın", value=f"{para(toplam)} 🪙 ({len(bakiyeler)} cüzdan)")
        e.add_field(name="Yakılan (vergi/komisyon)", value=f"{para(veri['yakilan'])} 🪙")
        e.add_field(name="Açık kredi", value=f"{len(veri['kredi'])} • {para(kredi)} 🪙")
        e.add_field(name="Loto havuzu", value=f"{para(veri['loto']['pot'])} 🪙")
        e.add_field(name="Servet vergisi", value="AÇIK" if oto_acik() else "KAPALI (otoolay)")
        e.add_field(name="En zengin 5", value=ilk or "-", inline=False)
        await ctx.send(embed=e, allowed_mentions=discord.AllowedMentions.none())


async def kur(bot, g):
    yukle()
    await bot.add_cog(V49Cog(bot))
    bot._v49_kayit = asyncio.create_task(kaydet_dongusu())
    bot._v49_dongu = asyncio.create_task(dongu(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["💹 Ekonomi+ (v5.0)"] = [
            "`ode @kişi <miktar>` Vergili altın gönder  •  `loto [bilet]` Günlük çekiliş  •  `ciftlik` Tohum ek, hasat et",
            "`borsa` 5 hisse al/sat  •  `kredi` Faizli kredi  •  `ekonomipanel` (sahip) Ekonomi özeti",
        ]
