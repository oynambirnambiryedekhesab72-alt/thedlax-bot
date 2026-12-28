# -*- coding: utf-8 -*-
"""
THEDLAX BOT v5.0 - 🏆 Boss, Keşif, Günün Sorusu, Haftalık Lig, 50 Başarım, Referans (hepsi tüm sunucularda ortak)

• td!boss / otomatik boss: butona basıp saldır, boss ölünce hasara göre ödül paylaşılır.
• td!kesif: 1/4/8 saatlik sefere çık, süre dolunca td!kesif ile ganimeti al.
• td!lig: haftalık puan yarışı (mesaj/komut), pazartesi 00:00'da ilk 10'a ödül.
• td!basarilar: 50 yeni başarım, hepsi altın verir.
• td!referans @kişi: seni sunucuya kim getirdi? Yeni üye aktif olunca ikisi de ödül alır.

Otomatik olaylar (boss çıkması) sadece td!otoolay ac ile açıkken çalışır, kapalıyken gizli test yapılır.
Veri: veri_v48.json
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

DOSYA = "veri_v48.json"
TR = datetime.timezone(datetime.timedelta(hours=3))
DURUM = {"kirli": False}
G = {}
veri = {"say": {}, "basarim": {}, "kesif": {}, "gs": {}, "lig": {"hafta": "", "puan": {}, "gecen": []},
        "ref": {}, "son": {"boss": 0}, "ses": {}}

LIG_ODUL = [20_000, 12_000, 8_000, 5_000, 4_000, 3_000, 2_500, 2_000, 1_500, 1_000]
LIG_GUNLUK_MAX = 300            # kişi başı günlük en fazla lig puanı (spam kasılamaz)
KESIF = {1: ((300, 900), "1 saat"), 4: ((1500, 4000), "4 saat"), 8: ((3500, 9000), "8 saat")}
REF_ODUL_VEREN, REF_ODUL_ALAN, REF_MIN_MESAJ, REF_MIN_HESAP_GUN, REF_AYLIK_MAX = 2000, 1000, 20, 14, 10
BOSS_ARA = (6 * 3600, 10 * 3600)
BOSS_SAAT = (10, 24)
BOSS_ISIM = ["🐉 Altın Ejderi", "👹 Define Bekçisi", "🦂 Çöl Akrebi", "🦈 Derin Köpekbalığı", "🧌 Mağara Devi", "🐺 Gece Kurdu"]

bekleme_lig = {}                # {uid: (gun, puan)}


def m(ad):
    return sys.modules[ad]


def bugun():
    return datetime.datetime.now(TR).strftime("%Y-%m-%d")


def hafta_anahtari():
    t = datetime.datetime.now(TR).isocalendar()
    return f"{t[0]}-W{t[1]:02d}"


def para(n):
    return f"{int(n):,}".replace(",", ".")


def isaretle():
    DURUM["kirli"] = True


def yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            v = json.load(f)
        for k in veri:
            if isinstance(v.get(k), dict) or (k == "lig" and isinstance(v.get(k), dict)):
                veri[k].update(v[k])
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        print(f"v48 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v48 verisi kaydedilemedi: {e!r}")


async def kaydet_dongusu():
    while True:
        await asyncio.sleep(60)
        if DURUM["kirli"]:
            kaydet()


def oto_acik():
    try:
        return bool(m("v47").veri["son"].get("oto"))
    except Exception:
        return False


def carpan():
    try:
        return m("v47").carpan()
    except Exception:
        return 1.0


def prem(uid):
    try:
        return m("v45").kaz_carpan(uid)
    except Exception:
        return 1.0


def ver(uid, n):
    m("v15").eko_ekle(0, int(uid), int(n))
    m("v15").isaretle()


def say(uid, tur, n=1):
    """Başarım sayaçları (diğer modüller de çağırır)."""
    s = veri["say"].setdefault(str(uid), {})
    s[tur] = s.get(tur, 0) + n
    isaretle()


# ======================================================================= 50 BAŞARIM
# aile: (ad, sayaç anahtarı, eşikler, emoji)
AILELER = [
    ("Sohbet Ustası", "msg", [100, 500, 1000, 5000, 10000, 25000], "💬"),
    ("Komut Meraklısı", "cmd", [50, 250, 1000, 5000], "⌨️"),
    ("Ses Kahramanı (dk)", "ses", [60, 300, 1200, 6000], "🔊"),
    ("Yapay Zeka Dostu", "ai", [10, 50, 250, 1000], "🤖"),
    ("Seviye Avcısı", "seviye", [5, 10, 25, 50, 75, 100], "⭐"),
    ("Servet", "servet", [10_000, 50_000, 250_000, 1_000_000, 5_000_000], "💰"),
    ("Alışverişkolik", "harcanan", [5_000, 25_000, 100_000, 500_000], "🛒"),
    ("Seri Katili (gün)", "seri", [3, 7, 14, 30, 60, 100], "🔥"),
    ("Yağmur Toplayıcı", "yagmur", [1, 5, 20], "🪙"),
    ("Hazine Avcısı", "hazine", [1, 5, 20], "🗺️"),
    ("Kasa Açıcı", "kasa", [1, 7, 30], "🎁"),
    ("Boss Avcısı", "boss", [10, 100], "⚔️"),
]
BASARIMLAR = []
for ad, anahtar, esikler, emoji in AILELER:
    for i, e in enumerate(esikler):
        BASARIMLAR.append({"id": f"{anahtar}{e}", "ad": f"{ad} {i + 1}", "k": anahtar, "e": e, "emoji": emoji,
                           "odul": min(25_000, 500 * 2 ** i)})


def sayac(uid, anahtar):
    s = veri["say"].get(str(uid), {})
    try:
        if anahtar == "seviye":
            return m("v15").seviye_hesapla(m("v15").xp_tum().get(str(uid), [0])[0])[0]
        if anahtar == "servet":
            return int(m("v15").eko(0, uid)["bakiye"])
        if anahtar == "harcanan":
            return int(m("v45").env(uid)["harcanan"])
        if anahtar == "seri":
            return int(m("v47").veri["seri"].get(str(uid), {}).get("n", 0))
    except Exception:
        return 0
    return s.get(anahtar, 0)


def basarim_kontrol(uid):
    """Yeni kazanılan başarımları ödüllendirir, liste döner."""
    alinan = veri["basarim"].setdefault(str(uid), [])
    yeni = []
    for b in BASARIMLAR:
        if b["id"] not in alinan and sayac(uid, b["k"]) >= b["e"]:
            alinan.append(b["id"])
            ver(uid, b["odul"])
            yeni.append(b)
    if yeni:
        isaretle()
    return yeni


# ======================================================================= BOSS
class BossView(discord.ui.View):
    def __init__(self, ad, hp):
        super().__init__(timeout=1200)
        self.ad, self.hp, self.maxhp = ad, hp, hp
        self.hasar, self.son, self.bitti, self.mesaj = {}, {}, False, None

    def embed(self, son_yazi=""):
        yuzde = max(0, self.hp) / self.maxhp
        bar = "🟥" * int(yuzde * 10) + "⬛" * (10 - int(yuzde * 10))
        ust = sorted(self.hasar.items(), key=lambda x: -x[1])[:3]
        e = discord.Embed(title=f"⚔️ BOSS: {self.ad}", color=0xFFCC00,
                          description=f"{bar} **{max(0, self.hp):,}/{self.maxhp:,}** HP".replace(",", ".")
                                      + "\nButona bas ve saldır! (15 sn'de bir)\n"
                                      + ("\n".join(f"{['🥇', '🥈', '🥉'][i]} <@{u}> — {d} hasar" for i, (u, d) in enumerate(ust)) or "_Henüz saldıran yok_")
                                      + (f"\n\n{son_yazi}" if son_yazi else ""))
        e.set_footer(text="Boss ölünce hasarına göre ödül paylaşılır • 20 dakika süren var")
        return e

    @discord.ui.button(label="Saldır!", emoji="⚔️", style=discord.ButtonStyle.danger)
    async def saldir(self, interaction, button):
        if self.bitti:
            return await interaction.response.send_message("Boss zaten bitti.", ephemeral=True)
        uid = interaction.user.id
        simdi = time.time()
        if simdi - self.son.get(uid, 0) < 15:
            return await interaction.response.send_message(f"⏳ {int(15 - (simdi - self.son.get(uid, 0)))} sn sonra tekrar saldırabilirsin.", ephemeral=True)
        self.son[uid] = simdi
        d = random.randint(40, 140)
        kritik = random.random() < 0.15
        if kritik:
            d *= 2
        self.hp -= d
        self.hasar[uid] = self.hasar.get(uid, 0) + d
        say(uid, "boss")
        if self.hp <= 0:
            self.bitti = True
            self.stop()
            yazi = await self.bitir(uid)
            return await interaction.response.edit_message(embed=self.embed(yazi), view=None)
        await interaction.response.edit_message(embed=self.embed(f"{interaction.user.mention} **{d}** hasar vurdu!" + (" 💥 KRİTİK!" if kritik else "")), view=self)

    async def bitir(self, oldurten):
        c = carpan()
        havuz = min(20_000, 3_000 + 300 * len(self.hasar))
        toplam = sum(self.hasar.values())
        for u, d in self.hasar.items():
            n = int(max(300, havuz * d / toplam) * c)
            if u == oldurten:
                n += int(1000 * c)
            ver(u, n)
        return f"🏆 Boss yenildi! Son vuruş: <@{oldurten}> (+bonus). **{len(self.hasar)} savaşçıya** toplam **{para(int(havuz * c))} 🪙** paylaşıldı."

    async def on_timeout(self):
        if self.bitti or self.mesaj is None:
            return
        self.bitti = True
        for u in self.hasar:
            ver(u, 100)
        try:
            await self.mesaj.edit(embed=discord.Embed(title=f"💨 {self.ad} kaçtı!", color=0xFFCC00,
                                                       description=f"Boss yenilmeden kaçtı. {len(self.hasar)} savaşçıya 100 🪙 teselli."), view=None)
        except discord.HTTPException:
            pass


async def boss_cikar(ch):
    v = BossView(random.choice(BOSS_ISIM), random.randint(2500, 5000))
    try:
        v.mesaj = await ch.send(embed=v.embed(), view=v)
        return True
    except (discord.Forbidden, discord.HTTPException) as e:
        print(f"v48 boss gönderilemedi: {e!r}")
        return False


async def boss_dongusu(bot):
    await bot.wait_until_ready()
    if not veri["son"]["boss"]:
        veri["son"]["boss"] = time.time() + random.uniform(*BOSS_ARA)
    while True:
        try:
            await asyncio.sleep(120)
            saat = datetime.datetime.now(TR).hour
            if not oto_acik() or time.time() < veri["son"]["boss"] or not (BOSS_SAAT[0] <= saat < BOSS_SAAT[1]):
                continue
            adaylar = [c for c in (m("v47").aktif_kanal(g) for g in bot.guilds) if c is not None]
            if adaylar:
                await boss_cikar(random.choice(adaylar))
            veri["son"]["boss"] = time.time() + random.uniform(*BOSS_ARA)
            isaretle()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"v48 boss döngüsü hatası: {e!r}")


# ======================================================================= LİG
def lig_puan(uid, n=1):
    gun = bugun()
    g, p = bekleme_lig.get(uid, (gun, 0))
    if g != gun:
        g, p = gun, 0
    if p >= LIG_GUNLUK_MAX:
        return
    bekleme_lig[uid] = (g, p + n)
    pu = veri["lig"]["puan"]
    pu[str(uid)] = pu.get(str(uid), 0) + n
    isaretle()


async def lig_bitir(bot):
    """Hafta değişince ilk 10'a ödül verir ve puanları sıfırlar."""
    lig = veri["lig"]
    ilk = sorted(lig["puan"].items(), key=lambda x: -x[1])[:10]
    gecen = []
    for i, (u, p) in enumerate(ilk):
        if p <= 0:
            continue
        n = LIG_ODUL[i]
        ver(u, n)
        gecen.append([u, p, n])
        if oto_acik():
            try:
                await m("v45").dm_gonder(int(u), discord.Embed(title="🏆 Haftalık lig sonuçlandı!", color=0xFFCC00,
                                          description=f"**{i + 1}.** oldun! Puan: **{p}** • Ödül: **+{para(n)} 🪙**\nYeni hafta başladı: `td!lig`"), sessiz=True)
                await asyncio.sleep(1.5)
            except Exception:
                pass
    lig["gecen"], lig["puan"], lig["hafta"] = gecen, {}, hafta_anahtari()
    bekleme_lig.clear()
    isaretle()
    kaydet()


async def lig_dongusu(bot):
    await bot.wait_until_ready()
    while True:
        try:
            if veri["lig"]["hafta"] == "":
                veri["lig"]["hafta"] = hafta_anahtari()
                isaretle()
            elif veri["lig"]["hafta"] != hafta_anahtari():
                await lig_bitir(bot)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"v48 lig hatası: {e!r}")
        await asyncio.sleep(300)


# ======================================================================= REFERANS
def ref_kontrol(uid):
    """Bekleyen referansı, yeni üye yeterince aktif olunca öder. (veren_id, ödül) ya da None."""
    r = veri["ref"].get(str(uid))
    if not r or r.get("odendi"):
        return None
    if veri["say"].get(str(uid), {}).get("msg", 0) < REF_MIN_MESAJ:
        return None
    r["odendi"] = True
    ver(r["veren"], REF_ODUL_VEREN)
    ver(uid, REF_ODUL_ALAN)
    isaretle()
    return r["veren"], REF_ODUL_VEREN


def ref_ay_sayisi(veren):
    ay = datetime.datetime.now(TR).strftime("%Y-%m")
    return sum(1 for r in veri["ref"].values() if r["veren"] == veren and r.get("ay") == ay)


class V48Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.ses = {}

    @commands.Cog.listener()
    async def on_message(self, mesaj):
        if mesaj.author.bot or mesaj.guild is None:
            return
        uid = mesaj.author.id
        say(uid, "msg")
        lig_puan(uid)
        s = veri["say"][str(uid)]["msg"]
        if str(uid) in veri["ref"] and not veri["ref"][str(uid)].get("odendi") and s >= REF_MIN_MESAJ:
            sonuc = ref_kontrol(uid)
            if sonuc and oto_acik():
                try:
                    await mesaj.channel.send(f"🤝 Referans tamamlandı! <@{sonuc[0]}> **+{para(REF_ODUL_VEREN)} 🪙**, {mesaj.author.mention} **+{para(REF_ODUL_ALAN)} 🪙** kazandı.")
                except discord.HTTPException:
                    pass
        if s % 25 == 0:
            yeni = basarim_kontrol(uid)
            if yeni and oto_acik():
                try:
                    await mesaj.reply("🏅 **Yeni başarım:** " + ", ".join(f"{b['emoji']} {b['ad']} (+{para(b['odul'])} 🪙)" for b in yeni)
                                      + "\n`td!basarilar`", mention_author=False)
                except discord.HTTPException:
                    pass

    @commands.Cog.listener()
    async def on_command_completion(self, ctx):
        if ctx.author.bot or ctx.guild is None:
            return
        say(ctx.author.id, "cmd")
        lig_puan(ctx.author.id)

    @commands.Cog.listener()
    async def on_voice_state_update(self, uye, once, sonra):
        if uye.bot:
            return
        simdi = time.time()
        if sonra.channel is not None and once.channel is None:
            self.ses[uye.id] = simdi
        elif sonra.channel is None and uye.id in self.ses:
            dk = int((simdi - self.ses.pop(uye.id)) // 60)
            if 0 < dk <= 360:
                say(uye.id, "ses", dk)

    # ---- boss
    @commands.command(name="boss", aliases=["bosscagir"])
    @commands.is_owner()
    async def boss(self, ctx):
        """⚔️ (Bot sahibi) Bu kanala hemen boss çıkar (test). Otomatik boss: td!otoolay ac"""
        await boss_cikar(ctx.channel)

    # ---- keşif
    @commands.command(name="kesif", aliases=["keşif", "sefer"], usage="[1|4|8]")
    async def kesif(self, ctx, saat: int = 0):
        """🧭 Keşif seferi: 1/4/8 saatlik sefere çık, süre dolunca ganimeti al"""
        uid = str(ctx.author.id)
        k = veri["kesif"].get(uid)
        simdi = time.time()
        if k:
            if k["bitis"] > simdi:
                return await ctx.send(f"🧭 Seferin sürüyor, dönüş: <t:{int(k['bitis'])}:R>")
            aralik = KESIF[k["saat"]][0]
            n = int(random.randint(*aralik) * carpan() * prem(ctx.author.id))
            ver(ctx.author.id, n)
            veri["kesif"].pop(uid, None)
            say(ctx.author.id, "kesif")
            isaretle()
            return await ctx.send(f"🧭 {ctx.author.mention} seferden döndü ve **{para(n)} 🪙** ganimet getirdi! Yeni sefer için `td!kesif <1|4|8>`.", allowed_mentions=discord.AllowedMentions.none())
        if saat not in KESIF:
            satir = " • ".join(f"**{h}** saat: {para(a[0])}–{para(a[1])} 🪙" for h, (a, _) in KESIF.items())
            return await ctx.send(f"🧭 Sefere çık: `td!kesif <1|4|8>` (saat)\n{satir}\nSüre dolunca tekrar `td!kesif` yaz, ganimeti alırsın.")
        veri["kesif"][uid] = {"saat": saat, "bitis": simdi + saat * 3600}
        isaretle()
        await ctx.send(f"🧭 **{KESIF[saat][1]}** sürecek sefere çıktın! Dönüş: <t:{int(simdi + saat * 3600)}:R>. Dönünce `td!kesif` yaz.")

    # ---- lig
    @commands.command(name="lig", aliases=["haftaliklig"])
    async def lig(self, ctx):
        """🏆 Haftalık lig: mesaj ve komutla puan topla, pazartesi 00:00'da ilk 10'a ödül"""
        pu = veri["lig"]["puan"]
        ilk = sorted(pu.items(), key=lambda x: -x[1])[:10]
        sen = pu.get(str(ctx.author.id), 0)
        sira = next((i for i, (u, _) in enumerate(sorted(pu.items(), key=lambda x: -x[1]), 1) if u == str(ctx.author.id)), None)
        satir = [f"{(['🥇', '🥈', '🥉'] + [f'**{i}.**' for i in range(4, 11)])[i]} <@{u}> — {p} puan • {para(LIG_ODUL[i])} 🪙" for i, (u, p) in enumerate(ilk)]
        e = discord.Embed(title="🏆 Haftalık lig", description="\n".join(satir) or "_Bu hafta henüz puan yok_", color=0xFFCC00)
        e.add_field(name="Senin durumun", value=f"**{sen}** puan" + (f" • **{sira}.** sıra" if sira else ""), inline=False)
        if veri["lig"]["gecen"]:
            e.add_field(name="Geçen hafta", value="\n".join(f"{i + 1}. <@{u}> — {p} puan" for i, (u, p, _) in enumerate(veri["lig"]["gecen"][:3])), inline=False)
        e.set_footer(text=f"Mesaj ve komut = 1 puan (günlük en fazla {LIG_GUNLUK_MAX}) • Hafta pazartesi 00:00'da biter")
        await ctx.send(embed=e, allowed_mentions=discord.AllowedMentions.none())

    # ---- başarımlar
    @commands.command(name="basarilar", aliases=["basarim50", "basarimlistesi"])
    async def basarilar(self, ctx):
        """🏅 50 yeni başarım: ilerlemen ve ödüller"""
        yeni = basarim_kontrol(ctx.author.id)
        alinan = set(veri["basarim"].get(str(ctx.author.id), []))
        e = discord.Embed(title=f"🏅 Başarımlar ({len(alinan)}/{len(BASARIMLAR)})", color=0xFFCC00)
        for ad, anahtar, esikler, emoji in AILELER:
            v = sayac(ctx.author.id, anahtar)
            satir = []
            for b in (x for x in BASARIMLAR if x["k"] == anahtar):
                satir.append(("✅" if b["id"] in alinan else "⬜") + f" {para(b['e'])}(+{para(b['odul'])})")
            e.add_field(name=f"{emoji} {ad}: {para(v)}", value=" ".join(satir), inline=False)
        if yeni:
            e.description = "🎉 Yeni: " + ", ".join(f"{b['ad']} +{para(b['odul'])} 🪙" for b in yeni)
        await ctx.send(embed=e)

    # ---- referans
    @commands.command(name="referans", aliases=["beniKimGetirdi", "getiren"], usage="@kişi")
    async def referans(self, ctx, uye: discord.Member = None):
        """🤝 Seni sunucuya kim getirdi? Aktif olunca ikiniz de altın kazanırsınız"""
        if uye is None:
            return await ctx.send(f"🤝 `td!referans @kişi`: seni getiren kişiyi yaz. {REF_MIN_MESAJ} mesaj yazınca **sen +{para(REF_ODUL_ALAN)} 🪙**, **o +{para(REF_ODUL_VEREN)} 🪙** kazanır.")
        a = ctx.author
        if uye.bot or uye.id == a.id:
            return await ctx.send("❌ Geçersiz kişi.")
        if str(a.id) in veri["ref"]:
            return await ctx.send("ℹ️ Zaten bir referans verdin.")
        hesap_gun = (discord.utils.utcnow() - a.created_at).days
        katilim = (discord.utils.utcnow() - a.joined_at).days if a.joined_at else 999
        if hesap_gun < REF_MIN_HESAP_GUN:
            return await ctx.send(f"❌ Hesabın en az {REF_MIN_HESAP_GUN} günlük olmalı.")
        if katilim > 7:
            return await ctx.send("❌ Referans sadece sunucuya katıldıktan sonraki ilk 7 gün içinde verilebilir.")
        if ref_ay_sayisi(uye.id) >= REF_AYLIK_MAX:
            return await ctx.send("❌ Bu kişi bu ay en fazla referans sayısına ulaştı.")
        if any(str(uye.id) == u and r["veren"] == a.id for u, r in veri["ref"].items()):
            return await ctx.send("❌ Karşılıklı referans verilemez.")
        veri["ref"][str(a.id)] = {"veren": uye.id, "ay": datetime.datetime.now(TR).strftime("%Y-%m"), "odendi": False}
        isaretle()
        await ctx.send(f"✅ Kaydedildi! {a.mention} **{REF_MIN_MESAJ} mesaj** yazınca {uye.mention} ve sen ödül alacaksınız.", allowed_mentions=discord.AllowedMentions.none())


async def kur(bot, g):
    yukle()
    G["bot"] = bot
    await bot.add_cog(V48Cog(bot))
    bot._v48_kayit = asyncio.create_task(kaydet_dongusu())
    bot._v48_boss = asyncio.create_task(boss_dongusu(bot))
    bot._v48_lig = asyncio.create_task(lig_dongusu(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🏆 Boss, Lig, Başarım (v5.0)"] = [
            "`boss` (sahip) boss çıkar, otomatik de çıkar  •  `kesif <1|4|8>` Süreli sefer, dönünce `kesif` ile ganimet",
            "`lig` Haftalık puan yarışı, pazartesi ilk 10'a ödül",
            "`basarilar` 50 yeni başarım ve ödülleri  •  `referans @kişi` Seni kim getirdi? İkiniz de ödül alır",
        ]
