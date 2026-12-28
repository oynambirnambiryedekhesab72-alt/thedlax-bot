# -*- coding: utf-8 -*-
"""
THEDLAX BOT v5.0 - 🛡️ Sunucu yönetimi: yonetim (sağlık), yetkidenetim, rolrapor, olukanal, pasifuye, uyeara,
haftalikrapor, haftaninuyesi, zamanla. Hepsi SADECE OKUR/RAPORLAR (silme, atma yok), yönetici yetkisi ister.
Otomatik haftalık rapor sadece td!otoolay ac iken. Veri: veri_v50.json
"""
import os
import sys
import json
import time
import asyncio
import datetime

import discord
from discord.ext import commands

DOSYA = "veri_v50.json"
TR = datetime.timezone(datetime.timedelta(hours=3))
DURUM = {"kirli": False}
veri = {"g": {}, "zaman": []}
TEHLIKELI = ("administrator", "manage_guild", "manage_roles", "manage_channels", "ban_members", "kick_members",
             "manage_webhooks", "mention_everyone", "manage_messages")


def m(ad):
    return sys.modules[ad]


def isaretle():
    DURUM["kirli"] = True


def oto_acik():
    try:
        return bool(m("v47").veri["son"].get("oto"))
    except Exception:
        return False


def hafta():
    t = datetime.datetime.now(TR).isocalendar()
    return f"{t[0]}-W{t[1]:02d}"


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
        print(f"v50 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v50 verisi kaydedilemedi: {e!r}")


async def kaydet_dongusu():
    while True:
        await asyncio.sleep(60)
        if DURUM["kirli"]:
            kaydet()


def gv(gid):
    g = veri["g"].setdefault(str(gid), {"hafta": hafta(), "msg": {}, "kat": 0, "ayr": 0, "son": {}, "bas": time.time(),
                                         "onceki": None})
    if g["hafta"] != hafta():
        g["onceki"] = {"hafta": g["hafta"], "msg": g["msg"], "kat": g["kat"], "ayr": g["ayr"]}
        g["hafta"], g["msg"], g["kat"], g["ayr"] = hafta(), {}, 0, 0
        isaretle()
    return g


def yonetici(ctx):
    return ctx.author.guild_permissions.manage_guild or ctx.author.guild_permissions.administrator


def rapor_embed(guild, g, baslik, kaynak):
    top = sorted(kaynak["msg"].items(), key=lambda x: -x[1])[:5]
    e = discord.Embed(title=baslik, color=0xFFCC00)
    e.add_field(name="Mesaj", value=str(sum(kaynak["msg"].values())))
    e.add_field(name="Katılan / Ayrılan", value=f"{kaynak['kat']} / {kaynak['ayr']}")
    e.add_field(name="Aktif kişi", value=str(len(kaynak["msg"])))
    e.add_field(name="En aktif 5", value="\n".join(f"{i + 1}. <@{u}> — {n}" for i, (u, n) in enumerate(top)) or "-", inline=False)
    return e


class V50Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, mesaj):
        if mesaj.author.bot or mesaj.guild is None:
            return
        g = gv(mesaj.guild.id)
        u = str(mesaj.author.id)
        g["msg"][u] = g["msg"].get(u, 0) + 1
        g["son"][u] = int(time.time())
        isaretle()

    @commands.Cog.listener()
    async def on_member_join(self, uye):
        if not uye.bot:
            gv(uye.guild.id)["kat"] += 1
            isaretle()

    @commands.Cog.listener()
    async def on_member_remove(self, uye):
        if not uye.bot:
            gv(uye.guild.id)["ayr"] += 1
            isaretle()

    @commands.command(name="yonetim", aliases=["sunucupanel"])
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def yonetim(self, ctx):
        """🛡️ Sunucu sağlık paneli: üye, kanal, rol, riskli yetkiler ve aktiflik özeti"""
        s = ctx.guild
        g = gv(s.id)
        bot_say = sum(1 for u in s.members if u.bot)
        riskli = sum(1 for r in s.roles if not r.is_default() and r.permissions.administrator)
        e = discord.Embed(title=f"🛡️ {s.name} — yönetim paneli", color=0xFFCC00)
        e.add_field(name="Üye", value=f"{s.member_count} (bot: {bot_say})")
        e.add_field(name="Kanal / Rol", value=f"{len(s.channels)} / {len(s.roles)}")
        e.add_field(name="Yönetici rolü", value=str(riskli))
        e.add_field(name="Bu hafta", value=f"{sum(g['msg'].values())} mesaj • +{g['kat']} / -{g['ayr']} üye")
        e.add_field(name="Doğrulama", value=str(s.verification_level))
        e.add_field(name="2FA şartı", value="Evet" if s.mfa_level else "Hayır")
        e.set_footer(text="td!yetkidenetim • td!rolrapor • td!olukanal • td!pasifuye • td!haftalikrapor")
        await ctx.send(embed=e)

    @commands.command(name="yetkidenetim", aliases=["yetkiler"])
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def yetkidenetim(self, ctx):
        """🔎 Tehlikeli yetkiye sahip rolleri ve kimlerde olduklarını listeler"""
        satir = []
        for r in sorted(ctx.guild.roles, key=lambda x: -x.position):
            if r.is_default() or r.managed:
                continue
            p = [x for x in TEHLIKELI if getattr(r.permissions, x)]
            if p:
                satir.append(f"{r.mention} ({len(r.members)} kişi): " + ", ".join(p[:4]) + (" +" + str(len(p) - 4) if len(p) > 4 else ""))
        await ctx.send("🔎 **Yetki denetimi**\n" + ("\n".join(satir[:20]) or "Riskli yetkili rol yok."), allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="rolrapor")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def rolrapor(self, ctx):
        """🎭 Rol raporu: kaç kişide, boş roller"""
        roller = [r for r in ctx.guild.roles if not r.is_default()]
        bos = [r for r in roller if not r.members and not r.managed]
        ust = sorted(roller, key=lambda r: -len(r.members))[:10]
        await ctx.send("🎭 **Rol raporu**\n" + "\n".join(f"{r.mention}: {len(r.members)}" for r in ust)
                       + (f"\n\n🗑️ Boş roller ({len(bos)}): " + ", ".join(f"`{r.name}`" for r in bos[:15]) if bos else ""),
                       allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="olukanal", aliases=["bosk"], usage="[gün=30]")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def olukanal(self, ctx, gun: int = 30):
        """💤 Son N günde mesaj gelmeyen kanalları bulur"""
        gun = max(1, min(gun, 365))
        sinir = discord.utils.utcnow() - datetime.timedelta(days=gun)
        liste = []
        for c in ctx.guild.text_channels:
            if c.last_message_id is None or discord.utils.snowflake_time(c.last_message_id) < sinir:
                liste.append(c.mention)
        await ctx.send(f"💤 **Son {gun} gündür sessiz kanallar ({len(liste)}):**\n" + (" ".join(liste[:40]) or "Yok, hepsi canlı!"))

    @commands.command(name="pasifuye", aliases=["pasifler"], usage="[gün=30]")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def pasifuye(self, ctx, gun: int = 30):
        """😴 Botun gördüğü, uzun süredir yazmayan üyeler (kimseye dokunmaz, sadece listeler)"""
        g = gv(ctx.guild.id)
        gecen = (time.time() - g["bas"]) / 86400
        gun = max(1, min(gun, 365))
        sinir = time.time() - gun * 86400
        pas = [u for u in ctx.guild.members if not u.bot and g["son"].get(str(u.id), 0) < sinir]
        not_ = f"\n⚠️ Takip {gecen:.0f} gündür sürüyor; süre dolmadan liste gerçeği tam yansıtmaz." if gecen < gun else ""
        await ctx.send(f"😴 **{gun} gündür yazmayan {len(pas)} üye** (toplam {ctx.guild.member_count})." + not_ + "\n"
                       + " ".join(u.mention for u in pas[:25]) + (" …" if len(pas) > 25 else ""),
                       allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="uyeara", aliases=["kimdir"], usage="<isim veya ID>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def uyeara(self, ctx, *, sorgu: str):
        """🔍 Üye ara: isim, takma ad ya da ID ile"""
        q = sorgu.lower().strip()
        bul = [u for u in ctx.guild.members if q in u.name.lower() or q in u.display_name.lower() or q == str(u.id)][:10]
        if not bul:
            return await ctx.send("❌ Bulunamadı.")
        await ctx.send("\n".join(f"{u.mention} `{u.id}` • katıldı <t:{int(u.joined_at.timestamp())}:R> • hesap <t:{int(u.created_at.timestamp())}:R>"
                                 for u in bul), allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="haftalikrapor", aliases=["rapor"])
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def haftalikrapor(self, ctx):
        """📈 Bu haftanın (ve geçen haftanın) sunucu raporu"""
        g = gv(ctx.guild.id)
        await ctx.send(embed=rapor_embed(ctx.guild, g, f"📈 Bu hafta ({g['hafta']})", g))
        if g.get("onceki"):
            await ctx.send(embed=rapor_embed(ctx.guild, g, f"📊 Geçen hafta ({g['onceki']['hafta']})", g["onceki"]))

    @commands.command(name="haftaninuyesi", aliases=["haftaninkisi"])
    @commands.guild_only()
    async def haftaninuyesi(self, ctx):
        """🏅 Bu hafta en çok yazan üyeler"""
        g = gv(ctx.guild.id)
        top = sorted(g["msg"].items(), key=lambda x: -x[1])[:5]
        if not top:
            return await ctx.send("Bu hafta henüz veri yok.")
        await ctx.send("🏅 **Haftanın üyesi:** " + f"<@{top[0][0]}> ({top[0][1]} mesaj)\n"
                       + "\n".join(f"{i + 2}. <@{u}> — {n}" for i, (u, n) in enumerate(top[1:])), allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="zamanla", usage="<dakika> <#kanal> <mesaj>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def zamanla(self, ctx, dakika: int, kanal: discord.TextChannel, *, mesaj: str):
        """⏰ Mesajı belirli dakika sonra kanala gönder (en fazla 7 gün, en çok 10 bekleyen)"""
        if not 1 <= dakika <= 10080:
            return await ctx.send("❌ 1–10080 dakika arası.")
        if sum(1 for z in veri["zaman"] if z["g"] == ctx.guild.id) >= 10:
            return await ctx.send("❌ Bu sunucuda en çok 10 zamanlı mesaj bekleyebilir.")
        if not kanal.permissions_for(ctx.author).send_messages or not kanal.permissions_for(ctx.guild.me).send_messages:
            return await ctx.send("❌ O kanala yazma yetkisi yok.")
        t = time.time() + dakika * 60
        veri["zaman"].append({"g": ctx.guild.id, "k": kanal.id, "t": t, "m": mesaj[:1500], "y": ctx.author.id})
        isaretle()
        await ctx.send(f"⏰ Zamanlandı: {kanal.mention} • <t:{int(t)}:R>", allowed_mentions=discord.AllowedMentions.none())


async def dongu(bot):
    await bot.wait_until_ready()
    while True:
        try:
            simdi = time.time()
            for z in [x for x in veri["zaman"] if x["t"] <= simdi]:
                veri["zaman"].remove(z)
                isaretle()
                ch = bot.get_channel(z["k"])
                if ch:
                    try:
                        await ch.send(z["m"], allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=False))
                    except discord.HTTPException:
                        pass
            if oto_acik() and datetime.datetime.now(TR).weekday() == 0 and datetime.datetime.now(TR).hour >= 10:
                for s in bot.guilds:
                    g = gv(s.id)
                    if g.get("onceki") and g["onceki"]["hafta"] != g.get("rapor"):
                        g["rapor"] = g["onceki"]["hafta"]
                        isaretle()
                        try:
                            ch = m("v47").aktif_kanal(s)
                            if ch:
                                await ch.send(embed=rapor_embed(s, g, f"📊 Haftalık rapor ({g['onceki']['hafta']})", g["onceki"]))
                        except Exception:
                            pass
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"v50 döngü hatası: {e!r}")
        await asyncio.sleep(60)


async def kur(bot, g):
    yukle()
    await bot.add_cog(V50Cog(bot))
    bot._v50_kayit = asyncio.create_task(kaydet_dongusu())
    bot._v50_dongu = asyncio.create_task(dongu(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🛡️ Sunucu yönetimi (v5.0)"] = [
            "`yonetim` Sağlık paneli  •  `yetkidenetim` Riskli yetkiler  •  `rolrapor` Rol raporu  •  `olukanal [gün]` Sessiz kanallar",
            "`pasifuye [gün]` Yazmayan üyeler  •  `uyeara <isim/ID>` Üye ara  •  `haftalikrapor` Haftalık istatistik",
            "`haftaninuyesi` En aktif üyeler  •  `zamanla <dk> #kanal <mesaj>` Zamanlı mesaj",
        ]
