# -*- coding: utf-8 -*-
"""
THEDLAX BOT v5.0 - Sosyal: klan (+haftalık klan savaşı), wordle, turnuva, sunucu ligi, vitrin, takvim, bildirim tercihleri, menü.
Hepsi global. Otomatik ödül dağıtımı (klan/sunucu ligi) sadece td!otoolay ac iken. Veri: veri_v53.json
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

DOSYA = "veri_v53.json"
TR = datetime.timezone(datetime.timedelta(hours=3))
DURUM = {"kirli": False}
veri = {"klan": {}, "uye": {}, "klan_hafta": "", "wordle": {}, "turnuva": None, "sl_hafta": "", "bildirim": {}}

KLAN_KUR, KLAN_MAX_AD, KLAN_ODUL = 25_000, 20, [30_000, 20_000, 10_000]
WORDLE_ODUL = [3000, 2400, 1800, 1200, 800, 500]
TURNUVA_MIN, TURNUVA_BEKLEME = 4, 300
SL_ODUL = [3000, 2000, 1000]
KELIMELER = ("kalem kitap masa araba ekran sabah akşam bulut deniz orman kapı pazar çiçek bahar kumru tavuk balık "
             "limon çilek kavun sepet dünya güneş yıldız saray köprü şehir tarla hayat umut sevgi siyah beyaz "
             "gölge kuzey güney kemer nehir bebek yatak ceket çanta hafta dalga ağaç").split()
KELIMELER = [k for k in KELIMELER if len(k) == 5]
BILDIRIM_TURLERI = {"gorev": "Günlük görevler", "sezon": "Sezon", "hediye": "Hediyeler", "lig": "Haftalık lig"}


def m(ad):
    return sys.modules[ad]


def para(n):
    return f"{int(n):,}".replace(",", ".")


def simdi():
    return datetime.datetime.now(TR)


def hafta():
    t = simdi().isocalendar()
    return f"{t[0]}-W{t[1]:02d}"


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
    n = int(n)
    if n < 0 or bak(uid) < n:
        return False
    m("v15").eko_ekle(0, int(uid), -n)
    m("v15").isaretle()
    return True


def kucuk(s):
    return s.replace("İ", "i").replace("I", "ı").lower()


def yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            v = json.load(f)
        for k in veri:
            if k in v and (type(v[k]) is type(veri[k]) or veri[k] in (None, "")):
                veri[k] = v[k]
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        print(f"v53 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v53 verisi kaydedilemedi: {e!r}")


async def kaydet_dongusu():
    while True:
        await asyncio.sleep(60)
        if DURUM["kirli"]:
            kaydet()


# ======================================================================= bildirim tercihleri
def kapali(uid, embed):
    """DM gönderenler çağırır: kullanıcı bu türü kapattıysa True."""
    try:
        k = veri["bildirim"].get(str(uid))
        if not k:
            return False
        baslik = (getattr(embed, "title", "") or "").lower()
        for tur, anahtar in (("gorev", "görev"), ("sezon", "sezon"), ("hediye", "hediye"), ("lig", "lig")):
            if tur in k and anahtar in baslik:
                return True
    except Exception:
        pass
    return False


# ======================================================================= klan
def klan_anahtar(ad):
    return kucuk(ad.strip())


def klan_of(uid):
    k = veri["uye"].get(str(uid))
    return (k, veri["klan"].get(k)) if k else (None, None)


def klan_kapasite(c):
    return 10 + 5 * c["seviye"] + KLAN_EK_UYE[premium_kademe(c["lider"])]   # premium lidere ek yer


def klan_puan(c):
    try:
        pu = m("v48").veri["lig"]["puan"]
        return sum(pu.get(str(u), 0) for u in c["uyeler"])
    except Exception:
        return 0


def klan_embed(c):
    e = discord.Embed(title=f"🛡️ {c['ad']}", color=0xFFCC00,
                      description=f"👑 Lider: <@{c['lider']}>\n👥 Üye: **{len(c['uyeler'])}/{klan_kapasite(c)}** • ⭐ Seviye: **{c['seviye']}**\n"
                                  f"💰 Kasa: **{para(c['kasa'])} 🪙** • ⚔️ Haftalık puan: **{klan_puan(c)}**")
    e.add_field(name="Üyeler", value=" ".join(f"<@{u}>" for u in c["uyeler"][:25]) or "-", inline=False)
    e.set_footer(text="td!klan bagis <miktar> • td!klan savas • td!klan liste")
    return e


async def klan_haftasi(bot):
    h = hafta()
    if veri["klan_hafta"] == h:
        return
    ilk = veri["klan_hafta"] == ""
    veri["klan_hafta"] = h
    isaretle()
    if ilk or not oto_acik():
        return
    sira = sorted(veri["klan"].values(), key=lambda c: -klan_puan(c))[:3]
    for i, c in enumerate(sira):
        if klan_puan(c) > 0:
            c["kasa"] += KLAN_ODUL[i]
    isaretle()


# ======================================================================= turnuva
async def turnuva_bitir(bot):
    t = veri["turnuva"]
    veri["turnuva"] = None
    isaretle()
    if t is None:
        return
    k = t["katilan"]
    ch = bot.get_channel(t["kanal"])
    if len(k) < TURNUVA_MIN:
        for u in k:
            ver(u, t["ucret"])
        if ch:
            await ch.send(f"🏟️ Turnuva iptal: en az {TURNUVA_MIN} kişi gerekiyordu. Ücretler iade edildi.")
        return
    havuz = int(len(k) * t["ucret"] * 0.9) + t["ek"]
    oyuncular = k[:]
    random.shuffle(oyuncular)
    tur, yazi, elenen = 1, [], []
    while len(oyuncular) > 1:
        sonraki, satir = [], []
        for i in range(0, len(oyuncular) - 1, 2):
            a, b = oyuncular[i], oyuncular[i + 1]
            kz = random.choice((a, b))
            sonraki.append(kz)
            elenen.append(b if kz == a else a)
            satir.append(f"<@{a}> ⚔️ <@{b}> → **<@{kz}>**")
        if len(oyuncular) % 2:
            sonraki.append(oyuncular[-1])
            satir.append(f"<@{oyuncular[-1]}> bay geçti")
        yazi.append(f"**Tur {tur}**\n" + "\n".join(satir))
        oyuncular, tur = sonraki, tur + 1
    sampiyon = oyuncular[0]
    ikinci = elenen[-1]
    ucuncu = elenen[-2] if len(elenen) > 1 else None
    pay = [(sampiyon, 0.5), (ikinci, 0.3)] + ([(ucuncu, 0.2)] if ucuncu else [])
    for u, o in pay:
        ver(u, int(havuz * o))
    if ch:
        e = discord.Embed(title="🏆 Turnuva bitti!", color=0xFFCC00,
                          description=f"🥇 <@{sampiyon}> **+{para(havuz * 0.5)} 🪙**\n🥈 <@{ikinci}> **+{para(havuz * 0.3)} 🪙**"
                                      + (f"\n🥉 <@{ucuncu}> **+{para(havuz * 0.2)} 🪙**" if ucuncu else "") + f"\n\nToplam havuz: {para(havuz)} 🪙")
        await ch.send(embed=e)
        for p in yazi[-2:]:
            await ch.send(p[:1900], allowed_mentions=discord.AllowedMentions.none())


# ======================================================================= sunucu ligi
def sunucu_puani(bot):
    sonuc = []
    for g in bot.guilds:
        try:
            msg = m("v50").gv(g.id)["msg"]
        except Exception:
            continue
        top = sum(msg.values())
        if top:
            sonuc.append((top / max(1, g.member_count or 1) ** 0.5, top, g))
    return sorted(sonuc, key=lambda x: -x[0])


async def sunucu_ligi_haftasi(bot):
    h = hafta()
    if veri["sl_hafta"] == h:
        return
    ilk = veri["sl_hafta"] == ""
    onceki_hafta = veri["sl_hafta"]
    veri["sl_hafta"] = h
    isaretle()
    if ilk or not oto_acik():
        return
    sonuc = []
    for g in bot.guilds:
        try:
            o = m("v50").gv(g.id).get("onceki")
        except Exception:
            continue
        if o and o["hafta"] == onceki_hafta:
            sonuc.append((sum(o["msg"].values()) / max(1, g.member_count or 1) ** 0.5, g, o))
    for i, (_, g, o) in enumerate(sorted(sonuc, key=lambda x: -x[0])[:3]):
        for u, n in o["msg"].items():
            if n >= 10:
                ver(int(u), SL_ODUL[i])


async def dongu(bot):
    await bot.wait_until_ready()
    while True:
        try:
            await klan_haftasi(bot)
            await sunucu_ligi_haftasi(bot)
            t = veri["turnuva"]
            if t and t["bitis"] <= time.time():
                await turnuva_bitir(bot)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"v53 döngü hatası: {e!r}")
        await asyncio.sleep(30)


class V53Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # ---------------- klan
    @commands.command(name="klan", usage="[kur <ad> | katil <ad> | ayril | bagis <miktar> | savas | liste | seviye | at @kişi]")
    async def klan(self, ctx, islem: str = "", *, arg: str = ""):
        """🛡️ Klan: kur, katıl, ortak kasa, haftalık klan savaşı"""
        uid = str(ctx.author.id)
        key, c = klan_of(uid)
        islem = islem.lower()
        if islem == "kur":
            ad = arg.strip()
            if c:
                return await ctx.send("❌ Zaten bir klandasın.")
            if not 3 <= len(ad) <= KLAN_MAX_AD or klan_anahtar(ad) in veri["klan"]:
                return await ctx.send(f"❌ Klan adı 3-{KLAN_MAX_AD} harf olmalı ve başkasında olmamalı.")
            if not al(uid, tdv(KLAN_KUR)):
                return await ctx.send(f"❌ Klan kurmak **{para(tdv(KLAN_KUR))} 🪙** (TDV dahil).")
            veri["klan"][klan_anahtar(ad)] = {"ad": ad, "lider": ctx.author.id, "uyeler": [ctx.author.id], "kasa": 0, "seviye": 1, "kurulus": int(time.time())}
            veri["uye"][uid] = klan_anahtar(ad)
            isaretle()
            return await ctx.send(f"🛡️ **{ad}** klanı kuruldu (%10 TDV dahil)! Arkadaşların `td!klan katil {ad}` yazsın.")
        if islem == "katil":
            hedef = veri["klan"].get(klan_anahtar(arg))
            if c:
                return await ctx.send("❌ Önce klanından ayrıl.")
            if hedef is None:
                return await ctx.send("❌ Böyle bir klan yok. `td!klan liste`")
            if len(hedef["uyeler"]) >= klan_kapasite(hedef):
                return await ctx.send("❌ Klan dolu.")
            hedef["uyeler"].append(ctx.author.id)
            veri["uye"][uid] = klan_anahtar(hedef["ad"])
            isaretle()
            return await ctx.send(f"✅ **{hedef['ad']}** klanına katıldın!")
        if c is None and islem not in ("liste", "savas"):
            return await ctx.send("🛡️ Klanın yok. `td!klan kur <ad>` (25.000 🪙) ya da `td!klan katil <ad>` • `td!klan liste`")
        if islem == "ayril":
            c["uyeler"].remove(ctx.author.id)
            veri["uye"].pop(uid, None)
            if c["lider"] == ctx.author.id:
                if c["uyeler"]:
                    c["lider"] = c["uyeler"][0]
                else:
                    veri["klan"].pop(key, None)
            isaretle()
            return await ctx.send("👋 Klandan ayrıldın.")
        if islem == "bagis":
            try:
                n = int(arg)
            except ValueError:
                return await ctx.send("❌ `td!klan bagis <miktar>`")
            if n < 100 or not al(uid, n):
                return await ctx.send("❌ En az 100 🪙 ve yeterli altın gerekir.")
            c["kasa"] += n
            isaretle()
            return await ctx.send(f"💰 Klan kasasına **{para(n)} 🪙** bağışladın. Kasa: {para(c['kasa'])}")
        if islem == "seviye":
            if c["lider"] != ctx.author.id:
                return await ctx.send("❌ Sadece lider.")
            bedel = 50_000 * c["seviye"]
            if c["kasa"] < bedel:
                return await ctx.send(f"❌ Seviye atlamak için kasada **{para(bedel)} 🪙** olmalı (şu an {para(c['kasa'])}).")
            c["kasa"] -= bedel
            c["seviye"] += 1
            isaretle()
            return await ctx.send(f"⭐ Klan **{c['seviye']}. seviye** oldu! Kapasite: {klan_kapasite(c)}")
        if islem == "at":
            if c["lider"] != ctx.author.id:
                return await ctx.send("❌ Sadece lider.")
            try:
                h = await commands.MemberConverter().convert(ctx, arg)
            except commands.BadArgument:
                return await ctx.send("❌ Kişiyi etiketle.")
            if h.id not in c["uyeler"] or h.id == ctx.author.id:
                return await ctx.send("❌ Geçersiz kişi.")
            c["uyeler"].remove(h.id)
            veri["uye"].pop(str(h.id), None)
            isaretle()
            return await ctx.send(f"🚪 {h.mention} klandan çıkarıldı.", allowed_mentions=discord.AllowedMentions.none())
        if islem == "liste" or islem == "savas":
            sira = sorted(veri["klan"].values(), key=lambda x: -klan_puan(x))[:10]
            satir = [f"**{i + 1}.** {x['ad']} — ⚔️ {klan_puan(x)} puan • 👥 {len(x['uyeler'])} • ⭐ {x['seviye']}" for i, x in enumerate(sira)]
            e = discord.Embed(title="⚔️ Haftalık klan savaşı", color=0xFFCC00, description="\n".join(satir) or "_Henüz klan yok_")
            e.set_footer(text="Puan = üyelerin haftalık lig puanları • Pazartesi ilk 3'e kasa ödülü")
            return await ctx.send(embed=e)
        await ctx.send(embed=klan_embed(c), allowed_mentions=discord.AllowedMentions.none())

    # ---------------- wordle
    @commands.command(name="wordle", usage="[5 harfli tahmin]")
    async def wordle(self, ctx, tahmin: str = ""):
        """🟩 Günlük kelime: 6 hakta 5 harfli kelimeyi bul (az tahmin = çok altın)"""
        gun = simdi().date()
        sir = random.Random(f"w{gun}").choice(KELIMELER)
        w = veri["wordle"].setdefault(str(ctx.author.id), {"gun": "", "t": [], "bitti": False})
        if w["gun"] != str(gun):
            w.update(gun=str(gun), t=[], bitti=False)
        if not tahmin:
            satir = "\n".join(self.cizim(t, sir) for t in w["t"]) or "_Henüz tahmin yok_"
            return await ctx.send(f"🟩 **Wordle** {len(w['t'])}/6 • `td!wordle <5 harf>`\n{satir}")
        tahmin = kucuk(tahmin)
        if w["bitti"]:
            return await ctx.send("Bugünkü oyunun bitti, yarın yeni kelime! 🌅")
        if len(tahmin) != 5 or not tahmin.isalpha():
            return await ctx.send("❌ 5 harfli bir kelime yaz.")
        w["t"].append(tahmin)
        isaretle()
        satir = "\n".join(self.cizim(t, sir) for t in w["t"])
        if tahmin == sir:
            w["bitti"] = True
            n = WORDLE_ODUL[len(w["t"]) - 1]
            ver(ctx.author.id, n)
            return await ctx.send(f"{satir}\n🎉 **Bildin!** {len(w['t'])}. tahminde • **+{para(n)} 🪙**")
        if len(w["t"]) >= 6:
            w["bitti"] = True
            return await ctx.send(f"{satir}\n😢 Bilemedin. Kelime: **{sir}**")
        await ctx.send(f"{satir}\nKalan hak: {6 - len(w['t'])}")

    @staticmethod
    def cizim(t, sir):
        sonuc = ["⬛"] * 5
        kalan = list(sir)
        for i in range(5):
            if t[i] == sir[i]:
                sonuc[i] = "🟩"
                kalan[i] = None
        for i in range(5):
            if sonuc[i] != "🟩" and t[i] in kalan:
                sonuc[i] = "🟨"
                kalan[kalan.index(t[i])] = None
        return "".join(sonuc) + f" `{t.upper()}`"

    # ---------------- turnuva
    @commands.command(name="turnuva", usage="ac <ücret> [dakika] | katil | iptal")
    @commands.guild_only()
    async def turnuva(self, ctx, islem: str = "", ucret: int = 500, dk: int = 5):
        """🏟️ Turnuva: ücret öde, eleme usulü, ilk 3'e havuz (sunucu yöneticisi açar)"""
        t = veri["turnuva"]
        islem = islem.lower()
        if islem == "ac":
            if not ctx.author.guild_permissions.manage_guild:
                return await ctx.send("❌ Turnuvayı sunucu yöneticisi açar.")
            if t:
                return await ctx.send("❌ Zaten açık bir turnuva var.")
            if not 100 <= ucret <= 50_000 or not 1 <= dk <= 60:
                return await ctx.send("❌ Ücret 100–50.000 🪙, süre 1–60 dk.")
            veri["turnuva"] = {"kanal": ctx.channel.id, "ucret": ucret, "bitis": time.time() + dk * 60, "katilan": [], "ek": 0}
            isaretle()
            return await ctx.send(f"🏟️ **Turnuva açıldı!** Katılım: **{para(ucret)} 🪙** • `td!turnuva katil` • kayıt <t:{int(time.time() + dk * 60)}:R> kapanır (en az {TURNUVA_MIN} kişi). Havuzun %90'ı ilk 3'e!")
        if islem == "katil":
            if not t:
                return await ctx.send("🏟️ Açık turnuva yok.")
            if ctx.author.id in t["katilan"]:
                return await ctx.send("Zaten kayıtlısın.")
            if len(t["katilan"]) >= 32:
                return await ctx.send("❌ Turnuva dolu (32).")
            if not al(ctx.author.id, t["ucret"]):
                return await ctx.send("❌ Yetersiz altın.")
            t["katilan"].append(ctx.author.id)
            isaretle()
            return await ctx.send(f"✅ Kayıt tamam! Katılımcı: **{len(t['katilan'])}**")
        if islem == "iptal":
            if not t or not ctx.author.guild_permissions.manage_guild:
                return await ctx.send("❌ İptal edilecek turnuva yok ya da yetkin yok.")
            t["bitis"] = 0
            t["katilan"] = t["katilan"] if len(t["katilan"]) < TURNUVA_MIN else t["katilan"][:0]
            for u in list(t["katilan"]):
                ver(u, t["ucret"])
            return await ctx.send("🏟️ Turnuva iptal edildi, ücretler iade edilecek.")
        if t:
            return await ctx.send(f"🏟️ Açık turnuva: ücret **{para(t['ucret'])} 🪙**, katılımcı **{len(t['katilan'])}**, kayıt <t:{int(t['bitis'])}:R> kapanır • `td!turnuva katil`")
        await ctx.send("🏟️ `td!turnuva ac <ücret> [dakika]` (yönetici) • `td!turnuva katil`")

    # ---------------- sunucu ligi
    @commands.command(name="sunuculigi", aliases=["sunucusiralamasi"])
    async def sunuculigi(self, ctx):
        """🌐 Sunucular arası haftalık lig: üye başına aktifliğe göre"""
        sira = sunucu_puani(self.bot)[:10]
        satir = [f"**{i + 1}.** {g.name[:30]} — {top} mesaj • 👥 {g.member_count}" for i, (_, top, g) in enumerate(sira)]
        e = discord.Embed(title="🌐 Sunucu ligi (bu hafta)", color=0xFFCC00, description="\n".join(satir) or "_Henüz veri yok_")
        e.set_footer(text="Puan = mesaj / √üye sayısı (küçük sunucular da şansı yakalar) • İlk 3 sunucunun aktif üyelerine ödül")
        await ctx.send(embed=e)

    # ---------------- vitrin
    @commands.command(name="vitrin", usage="[@kişi]")
    async def vitrin(self, ctx, uye: discord.Member = None):
        """🏅 Başarım ve rozet vitrinin"""
        uye = uye or ctx.author
        try:
            v48 = m("v48")
            alinan = v48.veri["basarim"].get(str(uye.id), [])
            ad = {b["id"]: b for b in v48.BASARIMLAR}
            son = [ad[i] for i in alinan if i in ad][-10:]
        except Exception:
            alinan, son = [], []
        try:
            xp = m("v15").xp_tum().get(str(uye.id), [0])[0]
            sev = m("v15").seviye_hesapla(xp)[0]
            servet = bak(uye.id)
        except Exception:
            sev, servet = 0, 0
        _, c = klan_of(uye.id)
        e = discord.Embed(title=f"🏅 {uye.display_name} vitrini", color=0xFFCC00,
                          description=f"⭐ Seviye **{sev}** • 💰 **{para(servet)} 🪙**" + (f" • 🛡️ **{c['ad']}**" if c else "") + f"\n🏆 Başarım: **{len(alinan)}/50**")
        e.add_field(name="Son kazanılanlar", value="\n".join(f"{b['emoji']} {b['ad']}" for b in son) or "_Henüz yok_ — `td!basarilar`", inline=False)
        e.set_thumbnail(url=uye.display_avatar.url)
        await ctx.send(embed=e)

    # ---------------- takvim
    @commands.command(name="takvim", aliases=["etkinlikler2", "yaklasan"])
    async def takvim(self, ctx):
        """📅 Yaklaşan kampanya, sezon ve etkinlik tarihleri"""
        z = simdi()
        gun_say = (datetime.date(z.year + (z.month == 12), z.month % 12 + 1, 1) - datetime.date(z.year, z.month, 1)).days
        sezon_son = datetime.datetime(z.year + (z.month == 12), z.month % 12 + 1, 1, tzinfo=TR)
        pzt = (z + datetime.timedelta(days=(7 - z.weekday()))).replace(hour=0, minute=0, second=0, microsecond=0)
        olaylar = [
            ("🏆 Haftalık lig biter", pzt),
            ("🎰 Loto çekilişi", z.replace(hour=21, minute=0, second=0, microsecond=0) if z.hour < 21 else (z + datetime.timedelta(days=1)).replace(hour=21, minute=0, second=0, microsecond=0)),
            ("🏁 Sezon biter (ödüller dağıtılır)", sezon_son),
            ("🏷️ Yılbaşı kampanyası %50", datetime.datetime(2026, 12, 20, tzinfo=TR)),
            ("🎄 Yılbaşı mini etkinlikleri", datetime.datetime(2026, 12, 25, tzinfo=TR)),
            ("🎁 Yılsonu hediyesi (10.000 🪙)", datetime.datetime(2027, 1, 1, tzinfo=TR)),
        ]
        olaylar = sorted((o for o in olaylar if o[1] > z), key=lambda x: x[1])
        e = discord.Embed(title="📅 Yaklaşan olaylar", color=0xFFCC00,
                          description="\n".join(f"**{a}** — <t:{int(t.timestamp())}:R> (<t:{int(t.timestamp())}:d>)" for a, t in olaylar[:8]))
        await ctx.send(embed=e)

    # ---------------- bildirim tercihleri
    @commands.command(name="bildirim", aliases=["bildirimler"], usage="[gorev|sezon|hediye|lig] [ac|kapat]")
    async def bildirim(self, ctx, tur: str = "", durum: str = ""):
        """🔔 DM bildirim tercihlerin: görev, sezon, hediye, lig DM'lerini aç/kapat"""
        k = veri["bildirim"].setdefault(str(ctx.author.id), [])
        tur = tur.lower()
        if tur in BILDIRIM_TURLERI and durum.lower() in ("ac", "aç", "kapat"):
            if durum.lower() == "kapat" and tur not in k:
                k.append(tur)
            elif durum.lower() != "kapat" and tur in k:
                k.remove(tur)
            isaretle()
        satir = [f"{'🔕' if t in k else '🔔'} `{t}` — {a}: **{'KAPALI' if t in k else 'açık'}**" for t, a in BILDIRIM_TURLERI.items()]
        await ctx.send("🔔 **DM bildirimlerin**\n" + "\n".join(satir) + "\nDeğiştir: `td!bildirim <tür> ac|kapat`")


async def kur(bot, g):
    yukle()
    await bot.add_cog(V53Cog(bot))
    bot._v53_kayit = asyncio.create_task(kaydet_dongusu())
    bot._v53_dongu = asyncio.create_task(dongu(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🛡️ Klan & Sosyal (v5.0)"] = [
            "`klan [kur|katil|bagis|seviye|savas|liste]` Klan sistemi  •  `sunuculigi` Sunucular arası lig  •  `vitrin [@kişi]` Rozet vitrini",
            "`wordle [kelime]` Günlük kelime  •  `turnuva ac|katil` Eleme turnuvası  •  `takvim` Yaklaşan olaylar",
            "`bildirim [tür] ac|kapat` DM tercihleri",
        ]
