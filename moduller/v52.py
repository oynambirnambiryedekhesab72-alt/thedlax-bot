# -*- coding: utf-8 -*-
"""
THEDLAX BOT v5.0 - 🎄 Yılbaşı: 1 Ocak 00:00 yılsonu hediyesi (DM, butonla 10.000 Dlax Coin) +
25 Aralık–1 Ocak arası sohbet aktifken otomatik mini etkinlikler (geyik avı, kartopu savaşı, hediye kutuları,
kardan adam, Noel kelimesi, altın yağmuru). Veri: veri_v52.json
"""
import os
import sys
import json
import time
import random
import asyncio
import datetime
from collections import defaultdict, deque

import discord
from discord.ext import commands

DOSYA = "veri_v52.json"
TR = datetime.timezone(datetime.timedelta(hours=3))
DURUM = {"kirli": False}
veri = {"hediye": {"yil": 0, "gonderildi": False, "alan": [], "gonderilen": 0}, "son": 0}

HEDIYE = 10_000
HEDIYE_ZAMAN = datetime.datetime(2027, 1, 1, 0, 0, tzinfo=TR)
HEDIYE_SON = datetime.datetime(2027, 1, 15, 0, 0, tzinfo=TR)
OLAY_BAS = datetime.datetime(2026, 12, 25, 0, 0, tzinfo=TR)
OLAY_BIT = datetime.datetime(2027, 1, 1, 0, 0, tzinfo=TR)
ARA = (40 * 60, 80 * 60)
SAAT = (10, 24)
AKTIF_PENCERE, AKTIF_MIN = 300, 3
KANAL_YAZAR = defaultdict(lambda: deque(maxlen=60))      # kanal_id -> (zaman, uid)
KELIMELER = ["kardanadam", "yılbaşı", "noel", "hediye", "çam", "kar tanesi", "şömine", "mandalina", "dilek", "geyik"]


def m(ad):
    return sys.modules[ad]


def para(n):
    return f"{int(n):,}".replace(",", ".")


def isaretle():
    DURUM["kirli"] = True


def carpan():
    try:
        return m("v47").carpan()
    except Exception:
        return 1.0


def ver(uid, n):
    m("v15").eko_ekle(0, int(uid), int(n))
    m("v15").isaretle()


def simdi():
    return datetime.datetime.now(TR)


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
        print(f"v52 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v52 verisi kaydedilemedi: {e!r}")


async def kaydet_dongusu():
    while True:
        await asyncio.sleep(60)
        if DURUM["kirli"]:
            kaydet()


# ======================================================================= yılsonu hediyesi
class HediyeView(discord.ui.View):
    """Kalıcı buton: bot yeniden başlasa da çalışır."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="ALMAK İÇİN DOKUN", emoji="🎁", style=discord.ButtonStyle.success, custom_id="v52:hediye")
    async def al(self, interaction, button):
        h = veri["hediye"]
        uid = interaction.user.id
        if simdi() < HEDIYE_ZAMAN:
            return await interaction.response.send_message("⏳ Hediye 1 Ocak 00:00'da açılır.", ephemeral=True)
        if simdi() > HEDIYE_SON:
            return await interaction.response.send_message("⌛ Hediyenin süresi doldu.", ephemeral=True)
        if uid in h["alan"]:
            return await interaction.response.send_message("🎁 Hediyeni zaten aldın!", ephemeral=True)
        h["alan"].append(uid)
        ver(uid, HEDIYE)
        isaretle()
        kaydet()
        e = discord.Embed(title="🎉 Yılsonu hediyen cüzdanında!", color=0xFFCC00,
                          description=f"**+{para(HEDIYE)} 🪙 Dlax Coin** hesabına eklendi. Mutlu yıllar! 🥳\nHarcamak için `td!dukkan`")
        try:
            await interaction.response.edit_message(embed=e, view=None)
        except discord.HTTPException:
            await interaction.response.send_message(embed=e, ephemeral=True)


def hediye_embed():
    return discord.Embed(title="🎁 Yılsonu hediyesi!", color=0xFFCC00,
                         description=f"Mutlu yıllar! Sana yılsonu hediyesi: **{para(HEDIYE)} Dlax Coin!** 🪙\nAşağıdaki butona dokunarak al. (15 Ocak'a kadar geçerli)")


def tum_kullanicilar():
    ids = set()
    try:
        ids.update(int(u) for u in m("v15").eko_tum())
    except Exception:
        pass
    try:
        ids.update(int(u) for u in m("v15").xp_tum())
    except Exception:
        pass
    return sorted(ids)


async def hediye_gonder(bot, hedefler):
    giden = veri["hediye"].setdefault("giden", [])
    atla = set(giden)
    n = len(giden)
    for uid in hedefler:
        if uid in atla:
            continue
        try:
            u = bot.get_user(uid) or await bot.fetch_user(uid)
            if u.bot:
                continue
            try:
                if m("v53").kapali(uid, hediye_embed()):
                    continue
            except Exception:
                pass
            await u.send(embed=hediye_embed(), view=HediyeView())
            n += 1
            giden.append(uid)
            isaretle()
            kaydet()
        except (discord.Forbidden, discord.NotFound):
            pass
        except discord.HTTPException:
            await asyncio.sleep(5)
        await asyncio.sleep(1.2)
        if n % 50 == 0:
            veri["hediye"]["gonderilen"] = n
            isaretle()
    return n


# ======================================================================= mini etkinlikler
def aktif_mi(ch):
    t = time.time() - AKTIF_PENCERE
    return len({u for z, u in KANAL_YAZAR[ch.id] if z > t})


class GeyikView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
        self.avlayan, self.mesaj = [], None

    @discord.ui.button(label="Avla!", emoji="🦌", style=discord.ButtonStyle.success)
    async def avla(self, interaction, button):
        if interaction.user.id in [u for u, _ in self.avlayan]:
            return await interaction.response.send_message("Zaten avladın!", ephemeral=True)
        if len(self.avlayan) >= 3:
            return await interaction.response.send_message("😢 Geyiği başkaları yakaladı.", ephemeral=True)
        odul = int([5000, 3000, 1500][len(self.avlayan)] * carpan())
        self.avlayan.append((interaction.user.id, odul))
        ver(interaction.user.id, odul)
        satir = "\n".join(f"{['🥇', '🥈', '🥉'][i]} <@{u}> **+{para(o)} 🪙**" for i, (u, o) in enumerate(self.avlayan))
        e = discord.Embed(title="🦌 Geyik avı", color=0xFFCC00, description="Vahşi bir geyik göründü! İlk 3 avcı ödül alır.\n" + satir)
        if len(self.avlayan) >= 3:
            self.stop()
            await interaction.response.edit_message(embed=e, view=None)
        else:
            await interaction.response.edit_message(embed=e, view=self)

    async def on_timeout(self):
        if self.mesaj:
            try:
                await self.mesaj.edit(view=None)
            except discord.HTTPException:
                pass


class KartopuView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=75)
        self.puan = {"mavi": defaultdict(int), "kirmizi": defaultdict(int)}
        self.son, self.mesaj = {}, None

    def toplam(self, t):
        return sum(self.puan[t].values())

    async def at(self, interaction, takim):
        u = interaction.user.id
        if u in self.puan["mavi" if takim == "kirmizi" else "kirmizi"]:
            return await interaction.response.send_message("Sen zaten diğer takımdasın!", ephemeral=True)
        if time.time() - self.son.get(u, 0) < 1.5:
            return await interaction.response.send_message("⏳ Çok hızlısın, kartopu hazırlanıyor.", ephemeral=True)
        self.son[u] = time.time()
        self.puan[takim][u] += 1
        await interaction.response.send_message("❄️ Kartopu atıldı!", ephemeral=True)

    @discord.ui.button(label="Mavi takım", emoji="🔵", style=discord.ButtonStyle.primary)
    async def mavi(self, interaction, button):
        await self.at(interaction, "mavi")

    @discord.ui.button(label="Kırmızı takım", emoji="🔴", style=discord.ButtonStyle.danger)
    async def kirmizi(self, interaction, button):
        await self.at(interaction, "kirmizi")

    async def on_timeout(self):
        if not self.mesaj:
            return
        a, b = self.toplam("mavi"), self.toplam("kirmizi")
        if a == b:
            yazi = f"🤝 Berabere! ({a}-{b})"
            kazanan = None
        else:
            kazanan = "mavi" if a > b else "kirmizi"
            yazi = f"🏆 **{'Mavi' if kazanan == 'mavi' else 'Kırmızı'} takım** kazandı! ({a}-{b})"
        c = carpan()
        for t in ("mavi", "kirmizi"):
            for u, n in self.puan[t].items():
                ver(u, int(min(4000, 300 + n * 120) * c) if t == kazanan else int(150 * c))
        try:
            await self.mesaj.edit(embed=discord.Embed(title="❄️ Kartopu savaşı bitti", color=0xFFCC00,
                                                     description=yazi + "\nKazanan takıma kartopu başına ödül, diğerlerine teselli ödülü yattı."), view=None)
        except discord.HTTPException:
            pass


class KutuView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=45)
        self.alan, self.mesaj = {}, None
        self.odul = [0] * 5
        self.odul[random.randrange(5)] = 1
        for i in range(5):
            b = discord.ui.Button(label=f"Kutu {i + 1}", emoji="🎁", style=discord.ButtonStyle.secondary)
            b.callback = self.ac_fn(i)
            self.add_item(b)

    def ac_fn(self, i):
        async def cb(interaction):
            if interaction.user.id in self.alan:
                return await interaction.response.send_message("Sadece bir kutu açabilirsin!", ephemeral=True)
            buyuk = self.odul[i] == 1
            n = int((random.randint(3000, 6000) if buyuk else random.randint(200, 900)) * carpan())
            self.alan[interaction.user.id] = n
            ver(interaction.user.id, n)
            await interaction.response.send_message(("🎉 **BÜYÜK İKRAMİYE!** " if buyuk else "🎁 ") + f"**+{para(n)} 🪙**", ephemeral=True)
        return cb

    async def on_timeout(self):
        if self.mesaj:
            try:
                await self.mesaj.edit(embed=discord.Embed(title="🎁 Hediye kutuları kapandı", color=0xFFCC00,
                                                         description=f"{len(self.alan)} kişi kutu açtı."), view=None)
            except discord.HTTPException:
                pass


class KardanAdamView(discord.ui.View):
    HEDEF = 25

    def __init__(self):
        super().__init__(timeout=90)
        self.yapan, self.mesaj, self.bitti = defaultdict(int), None, False

    @discord.ui.button(label="Kar topla", emoji="⛄", style=discord.ButtonStyle.primary)
    async def topla(self, interaction, button):
        if self.bitti:
            return await interaction.response.send_message("Kardan adam hazır!", ephemeral=True)
        self.yapan[interaction.user.id] += 1
        n = sum(self.yapan.values())
        if n >= self.HEDEF:
            self.bitti = True
            self.stop()
            c = carpan()
            for u in self.yapan:
                ver(u, int(1500 * c))
            return await interaction.response.edit_message(embed=discord.Embed(title="⛄ Kardan adam tamamlandı!", color=0xFFCC00,
                                                           description=f"{len(self.yapan)} kişi birlikte yaptı, herkese **+{para(int(1500 * c))} 🪙**!"), view=None)
        await interaction.response.edit_message(embed=self.embed(n), view=self)

    def embed(self, n):
        bar = "⬜" * int(n / self.HEDEF * 10) + "⬛" * (10 - int(n / self.HEDEF * 10))
        return discord.Embed(title="⛄ Kardan adam yapalım!", color=0xFFCC00,
                             description=f"{bar} **{n}/{self.HEDEF}** kar topu\nHerkes butona bassın, 90 saniyede tamamlanırsa **hepsi ödül alır!**")

    async def on_timeout(self):
        if self.mesaj and not self.bitti:
            self.bitti = True
            try:
                await self.mesaj.edit(embed=discord.Embed(title="⛄ Kardan adam erimiş…", color=0xFFCC00,
                                                         description="Yeterli kar toplanamadı, bir dahaki sefere!"), view=None)
            except discord.HTTPException:
                pass


async def kelime_olayi(bot, ch):
    kelime = random.choice(KELIMELER)
    gizli = " ".join(kelime.upper())
    msg = await ch.send(embed=discord.Embed(title="🎄 Noel kelimesi", color=0xFFCC00,
                                            description=f"İlk yazan kazanır: **{gizli}**\n(harfleri birleştirip yaz, 40 sn)"))

    def kontrol(x):
        return x.channel.id == ch.id and not x.author.bot and x.content.strip().lower() == kelime

    try:
        x = await bot.wait_for("message", check=kontrol, timeout=40)
    except asyncio.TimeoutError:
        return await msg.edit(embed=discord.Embed(title="🎄 Noel kelimesini kimse bilemedi", color=0xFFCC00,
                                                 description=f"Kelime: **{kelime}**"))
    n = int(2500 * carpan())
    ver(x.author.id, n)
    await ch.send(f"🎄 {x.author.mention} bildi! **+{para(n)} 🪙**", allowed_mentions=discord.AllowedMentions.none())


class BossView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=90)
        self.can, self.hasar, self.son, self.mesaj = 30, defaultdict(int), {}, None

    def embed(self, sonuc=""):
        dolu = max(0, self.can) // 3
        return discord.Embed(title="👹 Buz Devi saldırıyor!", color=0xFFCC00,
                             description=sonuc or f"Can: {'🟥' * dolu}{'⬛' * (10 - dolu)} **{self.can}/30**\nHep birlikte 90 saniyede devirin!")

    @discord.ui.button(label="Saldır", emoji="⚔️", style=discord.ButtonStyle.danger)
    async def saldir(self, interaction, button):
        u = interaction.user.id
        if self.can <= 0:
            return await interaction.response.send_message("Dev çoktan devrildi.", ephemeral=True)
        if time.time() - self.son.get(u, 0) < 2:
            return await interaction.response.send_message("⏳ Nefeslen!", ephemeral=True)
        self.son[u] = time.time()
        self.can -= 1
        self.hasar[u] += 1
        if self.can > 0:
            return await interaction.response.edit_message(embed=self.embed(), view=self)
        self.stop()
        satir = []
        for uid, h in sorted(self.hasar.items(), key=lambda x: -x[1]):
            odul = int(30000 * h / 30 * carpan())
            ver(uid, odul)
            satir.append(f"<@{uid}> **+{para(odul)} 🪙**")
        await interaction.response.edit_message(embed=self.embed("🏆 Dev devrildi!\n" + "\n".join(satir[:15])), view=None)

    async def on_timeout(self):
        if self.mesaj and self.can > 0:
            try:
                await self.mesaj.edit(embed=self.embed("🌨️ Dev kaçtı..."), view=None)
            except discord.HTTPException:
                pass


async def olay_baslat(bot, ch, tur=None):
    tur = tur or random.choice(["geyik", "kartopu", "kutu", "kardan", "kelime", "yagmur", "boss"])
    try:
        if tur == "yagmur":
            await m("v47").olay_gonder(ch, "yagmur")
        elif tur == "kelime":
            await kelime_olayi(bot, ch)
        elif tur == "geyik":
            v = GeyikView()
            v.mesaj = await ch.send(embed=discord.Embed(title="🦌 Geyik avı", color=0xFFCC00, description="Vahşi bir geyik göründü! **İlk 3 avcı** ödül alır. (60 sn)"), view=v)
        elif tur == "kartopu":
            v = KartopuView()
            v.mesaj = await ch.send(embed=discord.Embed(title="❄️ Kartopu savaşı!", color=0xFFCC00,
                                                         description="Takımını seç ve kartopu at! 75 saniye sonra kazanan takım ödül alır.\n(Bir takım seçince değiştiremezsin)"), view=v)
        elif tur == "kutu":
            v = KutuView()
            v.mesaj = await ch.send(embed=discord.Embed(title="🎁 Hediye kutuları!", color=0xFFCC00,
                                                         description="5 kutudan birinde **büyük ikramiye** var! Birini seç. (45 sn)"), view=v)
        elif tur == "boss":
            v = BossView()
            v.mesaj = await ch.send(embed=v.embed(), view=v)
        elif tur == "kardan":
            v = KardanAdamView()
            v.mesaj = await ch.send(embed=v.embed(0), view=v)
        return True
    except (discord.Forbidden, discord.HTTPException) as e:
        print(f"v52 olay gönderilemedi: {e!r}")
        return False


async def dongu(bot):
    await bot.wait_until_ready()
    while True:
        try:
            z = simdi()
            h = veri["hediye"]
            if z >= HEDIYE_ZAMAN and not h.get("bitti") and z < HEDIYE_SON:
                h["gonderildi"], h["yil"] = True, 2027
                isaretle()
                kaydet()
                n = await hediye_gonder(bot, tum_kullanicilar())
                h["gonderilen"], h["bitti"] = n, True
                isaretle()
                kaydet()
                print(f"v52: yılsonu hediyesi {n} kişiye gönderildi")
            if OLAY_BAS <= z < OLAY_BIT and SAAT[0] <= z.hour < SAAT[1] and time.time() >= veri["son"]:
                adaylar = [c for g in bot.guilds for c in g.text_channels if aktif_mi(c) >= AKTIF_MIN]
                if adaylar:
                    random.shuffle(adaylar)
                    secilen, gorulen = [], set()
                    for c in adaylar:
                        if c.guild.id not in gorulen and len(secilen) < 3:
                            secilen.append(c)
                            gorulen.add(c.guild.id)
                    tur = random.choice(["geyik", "kartopu", "kutu", "kardan", "kelime", "yagmur", "boss"])
                    for c in secilen[:1 if tur == "yagmur" else 3]:   # altın yağmuru tek sunucuda
                        await olay_baslat(bot, c, tur)
                        await asyncio.sleep(2)
                    veri["son"] = time.time() + random.uniform(*ARA)
                    isaretle()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"v52 döngü hatası: {e!r}")
        await asyncio.sleep(60)


class V52Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, mesaj):
        if mesaj.author.bot or mesaj.guild is None:
            return
        KANAL_YAZAR[mesaj.channel.id].append((time.time(), mesaj.author.id))

    @commands.command(name="yilbasitest", usage="[geyik|kartopu|kutu|kardan|kelime|yagmur|boss]")
    @commands.is_owner()
    async def yilbasitest(self, ctx, tur: str = ""):
        """🎄 (Bot sahibi) Yılbaşı mini etkinliklerinden birini bu kanalda hemen başlat (test)"""
        await olay_baslat(self.bot, ctx.channel, tur or None)

    @commands.command(name="hediyetest")
    @commands.is_owner()
    async def hediyetest(self, ctx):
        """🎁 (Bot sahibi) Yılsonu hediye DM'ini sana gönderir (test, butonu 1 Ocak'a kadar çalışmaz)"""
        await ctx.author.send(embed=hediye_embed(), view=HediyeView())
        await ctx.send("📩 DM gönderildi. Buton 1 Ocak 00:00'a kadar '⏳ açılmadı' der.")

    @commands.command(name="yilbasi", aliases=["yılbaşı"])
    async def yilbasi(self, ctx):
        """🎄 Yılbaşı etkinliği ve yılsonu hediyesi ne zaman?"""
        z = simdi()
        if z < OLAY_BAS:
            return await ctx.send(f"🎄 Yılbaşı etkinlikleri <t:{int(OLAY_BAS.timestamp())}:R> başlıyor: geyik avı, kartopu savaşı, hediye kutuları ve altın yağmurları!\n"
                                  f"🎁 1 Ocak 00:00'da herkese DM ile **{para(HEDIYE)} 🪙** yılsonu hediyesi gelecek.")
        if z < OLAY_BIT:
            return await ctx.send(f"🎄 Yılbaşı etkinlikleri sürüyor! Sohbet ederken kanalda mini oyunlar çıkabilir.\n🎁 Yılsonu hediyesi <t:{int(HEDIYE_ZAMAN.timestamp())}:R> DM'e gelecek.")
        await ctx.send("🎁 Yılsonu hediyesi DM'ine gönderildi. Almadıysan DM'ini kontrol et (15 Ocak'a kadar).")


async def kur(bot, g):
    yukle()
    bot.add_view(HediyeView())
    await bot.add_cog(V52Cog(bot))
    bot._v52_kayit = asyncio.create_task(kaydet_dongusu())
    bot._v52_dongu = asyncio.create_task(dongu(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🎄 Yılbaşı (v5.0)"] = [
            "`yilbasi` Etkinlik ve hediye bilgisi  •  `yilbasitest [tür]` (sahip) Mini etkinlik dene  •  `hediyetest` (sahip) Hediye DM'ini dene",
        ]
