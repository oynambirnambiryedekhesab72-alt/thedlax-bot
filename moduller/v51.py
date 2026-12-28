# -*- coding: utf-8 -*-
"""
THEDLAX BOT v5.0 - Ekonomi (mezat, craft, bağış, günün ürünü, yazı-tura) + Yönetim (güven puanlı otomatik kayıt,
scam koruması, nuke koruması, aktif rol, ceza akademisi, arşiv, yeni üye görevleri).
Riskli yönetim özellikleri varsayılan KAPALI; sunucu yöneticisi açar. Veri: veri_v51.json
"""
import io
import os
import re
import sys
import json
import time
import random
import asyncio
import datetime
from collections import defaultdict, deque

import discord
from discord.ext import commands

DOSYA = "veri_v51.json"
TR = datetime.timezone(datetime.timedelta(hours=3))
DURUM = {"kirli": False}
veri = {"bagis": {"pot": 0, "hedef": 500_000, "tur": 0}, "mezat": {"sayac": 0, "liste": {}}, "g": {}, "yu": {}, "akademi": {}, "tanitim": [], "duyuru": []}

BAGIS_HEDEF, MEZAT_DK, MEZAT_VERGI = 500_000, 15, 0.05
YT_MAX, YT_SAN = 50_000, 0.48
YU_MSG, YU_CMD, YU_ODUL, YU_GUN = 20, 3, 3000, 7
IND_ORAN = 0.30
SCAM = re.compile(r"(dlscord|discorcl|dicsord|disc0rd|discrod|discord-?nitro|discordgift|nitro-?free|free-?nitro|"
                  r"steamcommunnity|steamcomminuty|steamcornmunity|steam-?gift|gift-?steam)[^\s]*", re.I)
SILME = defaultdict(lambda: deque(maxlen=20))
NUKE_UYARI = {}
yt_son = {}
CRAFT = {
    1: ("3 AI hakkı → 1 saat XP x2", "ai", 3),
    2: ("2 ses hakkı → 1 AI hakkı", "ses", 2),
    3: ("1 AI hakkı → 2 ses hakkı", "ai", 1),
}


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
    n = int(n)
    if n < 0 or bak(uid) < n:
        return False
    m("v15").eko_ekle(0, int(uid), -n)
    m("v15").isaretle()
    return True


def yak(n):
    try:
        v = m("v49").veri
        v["yakilan"] += int(n)
        m("v49").isaretle()
    except Exception:
        pass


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
        print(f"v51 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v51 verisi kaydedilemedi: {e!r}")


async def kaydet_dongusu():
    while True:
        await asyncio.sleep(60)
        if DURUM["kirli"]:
            kaydet()


def cfg(gid):
    return veri["g"].setdefault(str(gid), {"scam": {"ac": False, "ek": []}, "nuke": {"ac": False, "mod": "uyar"},
                                           "aktif": {"rol": 0, "min": 50}, "oto": {"ac": False, "min": 70}})


# ======================================================================= günün ürünü
def gunun_urunu():
    try:
        u = m("v45").URUNLER
    except Exception:
        return None
    nolar = sorted(n for n, x in u.items() if x[3] >= 100)
    if not nolar:
        return None
    return random.Random(bugun()).choice(nolar)


KAMP_BAS = datetime.datetime(2026, 12, 20, 0, 0, tzinfo=TR)
KAMP_BIT = datetime.datetime(2027, 1, 1, 0, 0, tzinfo=TR)


def kampanya_aktif():
    return KAMP_BAS <= datetime.datetime.now(TR) < KAMP_BIT


def kampanya(fiyat):
    """20 Aralık – 1 Ocak her şey %50; diğer zamanlarda her Cuma %25 indirim."""
    if kampanya_aktif():
        n = max(1, int(fiyat * 0.5))
    else:
        n = max(1, int(fiyat * 0.75)) if datetime.datetime.now(TR).weekday() == 4 else fiyat
    return n + n // 10   # %10 TDV


def indirim(no, fiyat):
    """v45.satin_al çağırır: günün ürünü %30, yılbaşı kampanyasında her ürün %50 (iyi olan geçerli)."""
    try:
        yeni = fiyat
        if no == gunun_urunu():
            yeni = max(1, int(fiyat * (1 - IND_ORAN)))
        return min(yeni + yeni // 10, kampanya(fiyat))   # TDV dahil
    except Exception:
        return fiyat


# ======================================================================= güven puanı
def guven(uye):
    gun = (discord.utils.utcnow() - uye.created_at).days
    p = {"Hesap yaşı": min(40, gun // 9), "Profil resmi": 10 if uye.avatar else 0}
    try:
        xp = m("v15").xp_tum().get(str(uye.id), [0])[0]
        p["Seviye"] = min(15, m("v15").seviye_hesapla(xp)[0] // 2)
    except Exception:
        p["Seviye"] = 0
    try:
        p["Aktiflik"] = min(15, m("v48").veri["say"].get(str(uye.id), {}).get("msg", 0) // 20)
        r = m("v48").veri["ref"].get(str(uye.id))
        p["Referans"] = 20 if r and uye.guild.get_member(int(r["veren"])) else 0
    except Exception:
        p["Aktiflik"] = p.setdefault("Referans", 0)
    top = sum(p.values())
    if gun < 3:
        top = min(top, 10)
    return top, p


async def otokayit_tara(bot):
    k = m("v24")
    cog = bot.get_cog("V24")
    for _, kayit in list(k.veri["bekleyen"].items()):
        c = cfg(kayit["gid"])["oto"]
        if not c.get("ac"):
            continue
        s = bot.get_guild(kayit["gid"])
        uye = s.get_member(kayit["uid"]) if s else None
        if uye is None or guven(uye)[0] < c["min"]:
            continue
        a = k.ayar(s.id)
        kayitli, kayitsiz = s.get_role(a["kayitli"] or 0), s.get_role(a["kayitsiz"] or 0)
        try:
            if kayitli is not None:
                await uye.add_roles(kayitli, reason="Güven puanıyla otomatik kayıt")
            if kayitsiz is not None and kayitsiz in uye.roles:
                await uye.remove_roles(kayitsiz, reason="Güven puanıyla otomatik kayıt")
        except discord.HTTPException:
            continue
        k.veri["bekleyen"].pop(f"{s.id}:{uye.id}", None)
        k.kaydet()
        if cog is not None:
            try:
                await cog.diger_mesajlari_guncelle(s, kayit, cog.basvuru_embed(s, kayit, "🤖 Güven puanıyla otomatik onaylandı", 0x57F287), None)
            except Exception:
                pass
        try:
            await uye.send(f"🎉 **{s.name}** kaydın otomatik onaylandı!")
        except discord.HTTPException:
            pass


# ======================================================================= mezat
async def mezat_bitir(bot, mid):
    z = veri["mezat"]["liste"].pop(mid, None)
    if z is None:
        return
    isaretle()
    v45 = m("v45")
    ad = v45.URUNLER[z["no"]][1]
    if not z["kisi"]:
        e = v45.env(z["satici"])
        e["urun"][str(z["no"])] = 1
        yazi = f"🔨 Mezat #{mid} bitti: **{ad}** için teklif gelmedi, satıcıya iade edildi."
    else:
        net = int(z["en"] * (1 - MEZAT_VERGI))
        yak(z["en"] - net)
        ver(z["satici"], net)
        e = v45.env(z["kisi"])
        e["urun"][str(z["no"])] = 1
        tur = v45.URUNLER[z["no"]][2]
        if not e["kullan"].get(v45.SLOT.get(tur, "")) and tur in v45.SLOT:
            e["kullan"][v45.SLOT[tur]] = z["no"]
        yazi = f"🔨 Mezat #{mid} bitti! **{ad}** → <@{z['kisi']}> **{para(z['en'])} 🪙** karşılığında aldı."
    try:
        m("v45").isaretle()
    except Exception:
        pass
    ch = bot.get_channel(z["kanal"])
    if ch:
        try:
            await ch.send(yazi, allowed_mentions=discord.AllowedMentions.none())
        except discord.HTTPException:
            pass


# ======================================================================= döngü
def sezon_embed(kalan):
    return discord.Embed(title=f"⏳ Sezonun bitmesine {kalan} gün kaldı!", color=0xFFCC00,
                         description="Hızlanın! 1'inde sezon bitiyor: seviye ve altınlar sıfırlanacak, **herkese sezon ödülü** verilecek.\n"
                                     "Altınını harcamak ya da sıralamada yükselmek için son günler: `td!gorevler` • `td!dukkan` • `td!gsezon`")


def kampanya_embed(son_gun):
    if son_gun:
        return discord.Embed(title="🏷️ Yılbaşı kampanyasında SON GÜN!", color=0xFFCC00,
                             description="Bu gece 00:00'da bitiyor: dükkan, PREMIUM, rol marketi ve alet geliştirme **%50 indirimli**.\n`td!dukkan` • `td!premium`")
    return discord.Embed(title="🏷️ Yılbaşı kampanyası başladı: HER ŞEY %50 İNDİRİMLİ!", color=0xFFCC00,
                         description="1 Ocak'a kadar dükkan, **PREMIUM**, rol marketi ve alet geliştirme yarı fiyatına!\n`td!dukkan` • `td!premium` • `td!kampanya`")


async def herkese_duyur(bot, embed):
    """Her sunucunun sohbet kanalına otomatik gönderir (kanal ayarı yok). Gönderilen sayısı döner."""
    n = 0
    try:
        kara = m("v29").veri.get("kara_sunucu", {})
    except Exception:
        kara = {}
    for g in list(bot.guilds):
        if str(g.id) in kara:
            continue
        try:
            ch = m("v41").kanal_sec(g)
            if ch is not None:
                await ch.send(embed=embed)
                n += 1
        except Exception:
            pass
        await asyncio.sleep(1)
    return n


async def duyuru_kontrol(bot):
    z = datetime.datetime.now(TR)
    if z.hour < 12:
        return
    gun_say = (datetime.date(z.year + (z.month == 12), z.month % 12 + 1, 1) - datetime.date(z.year, z.month, 1)).days
    isler = []
    if KAMP_BAS.date() == z.date():
        isler.append((f"kamp-bas-{z.date()}", kampanya_embed(False)))
    if (KAMP_BIT - datetime.timedelta(days=1)).date() == z.date():
        isler.append((f"kamp-son-{z.date()}", kampanya_embed(True)))
    if z.day == gun_say - 4:
        isler.append((f"sezon-{z.year}-{z.month}", sezon_embed(5)))
    for anahtar, e in isler:
        if anahtar not in veri["duyuru"]:
            veri["duyuru"].append(anahtar)
            isaretle()
            kaydet()
            n = await herkese_duyur(bot, e)
            print(f"v51 duyuru {anahtar}: {n} sunucu")


async def dongu(bot):
    await bot.wait_until_ready()
    sayac = 0
    while True:
        try:
            if sayac % 10 == 0:
                await duyuru_kontrol(bot)
            simdi = time.time()
            for mid, z in list(veri["mezat"]["liste"].items()):
                if z["bitis"] <= simdi:
                    await mezat_bitir(bot, mid)
            await otokayit_tara(bot)
            sayac += 1
            if sayac % 60 == 0:
                await aktif_rol_dongusu(bot)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"v51 döngü hatası: {e!r}")
        await asyncio.sleep(30)


async def aktif_rol_dongusu(bot):
    for s in bot.guilds:
        c = cfg(s.id)["aktif"]
        rol = s.get_role(c["rol"]) if c["rol"] else None
        if rol is None or rol >= s.me.top_role:
            continue
        msg = m("v50").gv(s.id)["msg"]
        islem = 0
        for u in s.members:
            if u.bot:
                continue
            aktif = msg.get(str(u.id), 0) >= c["min"]
            try:
                if aktif and rol not in u.roles:
                    await u.add_roles(rol, reason="Aktif üye")
                    islem += 1
                elif not aktif and rol in u.roles:
                    await u.remove_roles(rol, reason="Aktif üye değil")
                    islem += 1
            except discord.HTTPException:
                pass
            if islem >= 25:
                break
            if islem:
                await asyncio.sleep(1)


class V51Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # ---------------- dinleyiciler
    @commands.Cog.listener()
    async def on_message(self, mesaj):
        if mesaj.author.bot or mesaj.guild is None:
            return
        c = cfg(mesaj.guild.id)["scam"]
        if c["ac"] and not mesaj.author.guild_permissions.manage_messages:
            ic = mesaj.content.lower()
            if SCAM.search(ic) or any(x in ic for x in c["ek"]):
                try:
                    await mesaj.delete()
                    await mesaj.channel.send(f"🚫 {mesaj.author.mention} şüpheli (scam/phishing) bağlantı içeren mesaj silindi.", delete_after=10)
                except discord.HTTPException:
                    pass
                return
        u = mesaj.author
        if u.joined_at and (discord.utils.utcnow() - u.joined_at).days < YU_GUN:
            y = veri["yu"].setdefault(str(u.id), {"msg": 0, "cmd": 0, "odul": False})
            y["msg"] += 1
            isaretle()
            if not y["odul"] and y["msg"] >= YU_MSG and y["cmd"] >= YU_CMD:
                y["odul"] = True
                ver(u.id, YU_ODUL)

    @commands.Cog.listener()
    async def on_command_completion(self, ctx):
        if ctx.guild is None or ctx.author.bot:
            return
        u = ctx.author
        if getattr(u, "joined_at", None) and (discord.utils.utcnow() - u.joined_at).days < YU_GUN:
            y = veri["yu"].setdefault(str(u.id), {"msg": 0, "cmd": 0, "odul": False})
            y["cmd"] += 1
            isaretle()

    async def nuke_say(self, guild, hedef_id, eylem, tur):
        c = cfg(guild.id)["nuke"]
        if not c["ac"]:
            return
        try:
            await asyncio.sleep(1.5)
            async for e in guild.audit_logs(limit=5, action=eylem):
                if e.target and e.target.id == hedef_id and (time.time() - e.created_at.timestamp()) < 15:
                    yapan = e.user
                    break
            else:
                return
        except discord.HTTPException:
            return
        if yapan is None or yapan.id in (guild.owner_id, self.bot.user.id):
            return
        d = SILME[(guild.id, yapan.id)]
        d.append(time.time())
        if len([t for t in d if t > time.time() - 60]) < 3 or NUKE_UYARI.get((guild.id, yapan.id), 0) > time.time() - 300:
            return
        NUKE_UYARI[(guild.id, yapan.id)] = time.time()
        alinan = 0
        if c["mod"] == "rolal":
            uye = guild.get_member(yapan.id)
            if uye is not None and uye.top_role < guild.me.top_role:
                for r in list(uye.roles):
                    if not r.is_default() and not r.managed and r < guild.me.top_role and (r.permissions.administrator or r.permissions.manage_channels or r.permissions.manage_roles):
                        try:
                            await uye.remove_roles(r, reason="Nuke koruması")
                            alinan += 1
                        except discord.HTTPException:
                            pass
        yazi = (f"🚨 **Nuke koruması** — **{guild.name}**: {yapan} (`{yapan.id}`) 1 dakikada 3+ {tur} sildi." + (f" {alinan} riskli rolü alındı." if alinan else ""))
        sahip = guild.owner or await guild.fetch_member(guild.owner_id)
        try:
            await sahip.send(yazi)
        except (discord.HTTPException, AttributeError):
            pass

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, kanal):
        await self.nuke_say(kanal.guild, kanal.id, discord.AuditLogAction.channel_delete, "kanal")

    @commands.Cog.listener()
    async def on_guild_role_delete(self, rol):
        await self.nuke_say(rol.guild, rol.id, discord.AuditLogAction.role_delete, "rol")

    # ---------------- ekonomi: günün ürünü
    @commands.command(name="gununurunu", aliases=["gününürünü", "indirim"])
    async def gununurunu(self, ctx):
        """🏷️ Günün ürünü: dükkândan %30 indirimli (her gün değişir)"""
        no = gunun_urunu()
        if no is None:
            return await ctx.send("Bugün indirim yok.")
        emoji, ad, _, fiyat, _, _ = m("v45").URUNLER[no]
        await ctx.send(f"🏷️ **Günün ürünü:** {emoji} **{ad}** (#{no}) ~~{para(fiyat)}~~ → **{para(indirim(no, fiyat))} 🪙**\n`td!dukkan` ile satın al.")

    @commands.command(name="duyurutest", usage="sezon|kampanya|son")
    @commands.is_owner()
    async def duyurutest(self, ctx, tur: str = "sezon"):
        """📣 (Bot sahibi) Otomatik duyuru metnini sadece bu kanalda önizle"""
        e = {"sezon": sezon_embed(5), "kampanya": kampanya_embed(False), "son": kampanya_embed(True)}.get(tur.lower())
        await ctx.send(embed=e or sezon_embed(5))

    # ---------------- yılbaşı kampanyası + tanıtım
    @commands.command(name="kampanya", aliases=["yilbasiindirimi"])
    async def kampanya_cmd(self, ctx):
        """🏷️ Yılbaşı kampanyası: 20 Aralık – 1 Ocak her şey %50 indirimli"""
        if kampanya_aktif():
            return await ctx.send(f"🏷️ **Yılbaşı kampanyası AKTİF!** Dükkan, PREMIUM, rol marketi ve alet geliştirme **%50 indirimli** • Bitiş: <t:{int(KAMP_BIT.timestamp())}:R>\n`td!dukkan` • `td!premium`")
        if datetime.datetime.now(TR) < KAMP_BAS:
            return await ctx.send(f"🏷️ Yılbaşı kampanyası <t:{int(KAMP_BAS.timestamp())}:R> başlıyor: dükkan, PREMIUM, market ve geliştirme **%50 indirimli**!")
        await ctx.send("🏷️ Yılbaşı kampanyası sona erdi.")

    @commands.Cog.listener()
    async def on_guild_join(self, guild):
        await asyncio.sleep(5)
        if guild not in self.bot.guilds or str(guild.id) in veri["tanitim"]:
            return
        veri["tanitim"].append(str(guild.id))
        isaretle()
        adaylar = [guild.system_channel] + list(guild.text_channels)
        e = discord.Embed(title="👋 Merhaba, ben THEDLAX-BOT!", color=0xFFCC00,
                          description="Türkçe, çok amaçlı bir Discord botuyum. Beni eklediğin için teşekkürler! 🎉\n\n"
                                      "🤖 **Yapay zeka** sohbeti ve görsel üretimi  •  🪙 Tüm sunucularda ortak **altın/ekonomi**, dükkan, günlük görevler\n"
                                      "🎮 Mini oyunlar, boss, loto, çiftlik, borsa  •  🏆 Seviye, sezon ve haftalık lig\n"
                                      "🛡️ Kayıt, log, koruma ve **sunucu yönetimi** araçları  •  🎵 Müzik ve daha fazlası\n\n"
                                      "**Başlamak için:**\n`td!yardim` komut listesi • `td!gorevler` günlük görevler • `td!premium` PREMIUM\n"
                                      "Yöneticiler: `td!yonetim` sunucu paneli • `td!kayitkur` kayıt sistemi")
        e.set_footer(text="Prefix: td! • Yardım için td!yardim")
        for ch in adaylar:
            if ch is None:
                continue
            p = ch.permissions_for(guild.me)
            if p.send_messages and p.embed_links:
                try:
                    await ch.send(embed=e)
                    return
                except discord.HTTPException:
                    continue

    # ---------------- bağış
    @commands.command(name="bagis", aliases=["bağış"], usage="[miktar]")
    async def bagis(self, ctx, miktar: int = 0):
        """💝 Topluluk bağış hedefi: hedef dolunca herkese x2 altın etkinliği"""
        b = veri["bagis"]
        if miktar > 0:
            if miktar < 100:
                return await ctx.send("❌ En az 100 🪙.")
            if not al(ctx.author.id, miktar):
                return await ctx.send("❌ Yetersiz altın.")
            b["pot"] += miktar
            isaretle()
            s = f"💝 **{para(miktar)} 🪙** bağışladın, sağ ol!\n"
            if b["pot"] >= b["hedef"] and oto_acik():
                try:
                    v47 = m("v47")
                    v47.veri["mod"] = {"c": 2.0, "bitis": time.time() + 3 * 3600, "ad": "Bağış etkinliği"}
                    v47.isaretle()
                    b["pot"], b["tur"] = b["pot"] - b["hedef"], b["tur"] + 1
                    isaretle()
                    s += "🎉 **Hedef doldu! Herkese 3 saat x2 altın başladı!**\n"
                except Exception:
                    pass
        else:
            s = ""
        await ctx.send(s + f"💝 Topluluk havuzu: **{para(b['pot'])}/{para(b['hedef'])} 🪙** • Tamamlanan hedef: {b['tur']}\n`td!bagis <miktar>`")

    # ---------------- yazı tura
    @commands.command(name="bahisyt", aliases=["yazibahis"], usage="<miktar> [yazi|tura]")
    async def bahisyt(self, ctx, miktar: int, taraf: str = "yazi"):
        """🪙 Yazı-tura: kazanırsan 2 katı, kaybedersen bahis gider (en çok 50.000)"""
        if not 10 <= miktar <= YT_MAX:
            return await ctx.send(f"❌ Bahis 10 – {para(YT_MAX)} 🪙 arası olmalı.")
        if time.time() - yt_son.get(ctx.author.id, 0) < 5:
            return await ctx.send("⏳ 5 saniye bekle.")
        t = taraf.lower()
        if t not in ("yazi", "yazı", "tura"):
            return await ctx.send("❌ `yazi` ya da `tura` yaz.")
        yt_son[ctx.author.id] = time.time()
        if not al(ctx.author.id, miktar):
            return await ctx.send("❌ Yetersiz altın.")
        if random.random() < YT_SAN:
            ver(ctx.author.id, miktar * 2)
            return await ctx.send(f"🪙 **{t.capitalize()}** geldi, kazandın! **+{para(miktar)} 🪙**")
        yak(miktar)
        await ctx.send(f"🪙 Kaybettin. **-{para(miktar)} 🪙**")

    # ---------------- craft
    @commands.command(name="craft", aliases=["uret"], usage="[tarif no]")
    async def craft(self, ctx, no: int = 0):
        """⚒️ Üretim: ek hak ve XP katlayıcı dönüşümleri"""
        v45 = m("v45")
        if no not in CRAFT:
            return await ctx.send("⚒️ **Tarifler** (`td!craft <no>`)\n" + "\n".join(f"**{k}.** {v[0]}" for k, v in CRAFT.items()))
        ad, tur, adet = CRAFT[no]
        e = v45.env(ctx.author.id)
        if e["kredi"].get(tur, 0) < adet:
            return await ctx.send(f"❌ Yeterli hakkın yok (`td!dukkan` ile alabilirsin, mevcut: {e['kredi'].get(tur, 0)}).")
        if no == 1:
            b = e["booster"]
            if b["bitis"] > time.time() and b["carpan"] != 2:
                return await ctx.send("ℹ️ Farklı bir XP katlayıcın aktif, bitince dene.")
            e["kredi"][tur] -= adet
            v45.booster_ver(e, 2, 3600)
        elif no == 2:
            e["kredi"][tur] -= adet
            e["kredi"]["ai"] = e["kredi"].get("ai", 0) + 1
        else:
            e["kredi"][tur] -= adet
            e["kredi"]["ses"] = e["kredi"].get("ses", 0) + 2
        v45.isaretle()
        await ctx.send(f"⚒️ Üretildi: **{ad}**")

    # ---------------- mezat
    @commands.command(name="mezat", usage="[ac <ürün no> <başlangıç>]")
    async def mezat(self, ctx, islem: str = "", no: int = 0, baslangic: int = 0):
        """🔨 Mezat: sahip olduğun dükkân ürününü sat, en yüksek teklif alır (%5 vergi)"""
        v45 = m("v45")
        z = veri["mezat"]
        if islem.lower() == "ac":
            if no not in v45.URUNLER or v45.URUNLER[no][2] not in v45.SLOT:
                return await ctx.send("❌ Sadece sahip olunan kalıcı ürünler (unvan, rozet, renk...) satılabilir.")
            e = v45.env(ctx.author.id)
            if str(no) not in e["urun"]:
                return await ctx.send("❌ Bu ürün sende yok.")
            if baslangic < 100:
                return await ctx.send("❌ Başlangıç fiyatı en az 100 🪙.")
            if sum(1 for x in z["liste"].values() if x["satici"] == ctx.author.id) >= 2:
                return await ctx.send("❌ Aynı anda en fazla 2 mezatın olabilir.")
            e["urun"].pop(str(no))
            slot = v45.SLOT[v45.URUNLER[no][2]]
            if e["kullan"].get(slot) == no:
                e["kullan"].pop(slot, None)
            z["sayac"] += 1
            mid = str(z["sayac"])
            z["liste"][mid] = {"satici": ctx.author.id, "no": no, "bas": baslangic, "en": 0, "kisi": 0,
                               "bitis": time.time() + MEZAT_DK * 60, "kanal": ctx.channel.id}
            v45.isaretle()
            isaretle()
            return await ctx.send(f"🔨 **Mezat #{mid}:** {v45.URUNLER[no][0]} **{v45.URUNLER[no][1]}** • başlangıç **{para(baslangic)} 🪙** • bitiş <t:{int(time.time() + MEZAT_DK * 60)}:R>\nTeklif: `td!teklif {mid} <miktar>`")
        if not z["liste"]:
            return await ctx.send("🔨 Açık mezat yok. Başlatmak için `td!mezat ac <ürün no> <başlangıç fiyatı>`")
        await ctx.send("🔨 **Açık mezatlar**\n" + "\n".join(
            f"**#{i}** {v45.URUNLER[x['no']][0]} {v45.URUNLER[x['no']][1]} • en yüksek: **{para(x['en'] or x['bas'])} 🪙** • <t:{int(x['bitis'])}:R>" for i, x in z["liste"].items()))

    @commands.command(name="teklif", usage="<mezat no> <miktar>")
    async def teklif(self, ctx, mid: str, miktar: int):
        """🔨 Mezata teklif ver (önceki teklif sahibine altını iade edilir)"""
        z = veri["mezat"]["liste"].get(mid)
        if z is None or z["bitis"] <= time.time():
            return await ctx.send("❌ Böyle açık bir mezat yok.")
        if ctx.author.id == z["satici"]:
            return await ctx.send("❌ Kendi mezatına teklif veremezsin.")
        v45 = m("v45")
        if str(z["no"]) in v45.env(ctx.author.id)["urun"]:
            return await ctx.send("❌ Bu ürüne zaten sahipsin.")
        en_az = z["bas"] if not z["kisi"] else int(z["en"] * 1.05) + 1
        if miktar < en_az:
            return await ctx.send(f"❌ En az **{para(en_az)} 🪙** teklif etmelisin.")
        if not al(ctx.author.id, miktar):
            return await ctx.send("❌ Yetersiz altın.")
        if z["kisi"]:
            ver(z["kisi"], z["en"])
        z["en"], z["kisi"] = miktar, ctx.author.id
        if z["bitis"] - time.time() < 60:
            z["bitis"] = time.time() + 60
        isaretle()
        await ctx.send(f"🔨 {ctx.author.mention} mezat **#{mid}** için **{para(miktar)} 🪙** teklif verdi!", allowed_mentions=discord.AllowedMentions.none())

    # ---------------- yeni üye
    @commands.command(name="yeniuye", aliases=["yeniuyegorev"])
    @commands.guild_only()
    async def yeniuye(self, ctx):
        """🌱 Yeni üye görevleri: ilk 7 gün 20 mesaj + 3 komut = 3.000 🪙"""
        u = ctx.author
        if not u.joined_at or (discord.utils.utcnow() - u.joined_at).days >= YU_GUN:
            return await ctx.send("🌱 Bu görev sadece sunucuya katıldıktan sonraki ilk 7 gün içindir.")
        y = veri["yu"].setdefault(str(u.id), {"msg": 0, "cmd": 0, "odul": False})
        await ctx.send(f"🌱 **Yeni üye görevi** • Mesaj: {min(y['msg'], YU_MSG)}/{YU_MSG} • Komut: {min(y['cmd'], YU_CMD)}/{YU_CMD}\n"
                       + (f"✅ Ödül alındı (+{para(YU_ODUL)} 🪙)" if y["odul"] else f"Tamamlayınca **+{para(YU_ODUL)} 🪙**"))

    # ---------------- yönetim
    @commands.command(name="guvenpuani", aliases=["güvenpuanı"], usage="[@kişi]")
    @commands.guild_only()
    async def guvenpuani(self, ctx, uye: discord.Member = None):
        """🔐 Üyenin güven puanı (0-100): hesap yaşı, profil, seviye, aktiflik, referans"""
        uye = uye or ctx.author
        top, p = guven(uye)
        await ctx.send(f"🔐 **{uye.display_name}** güven puanı: **{top}/100**\n" + " • ".join(f"{k}: {v}" for k, v in p.items()), allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="otokayit", usage="ac <puan 40-95> | kapat")
    @commands.guild_only()
    @commands.has_permissions(administrator=True)
    async def otokayit(self, ctx, durum: str = "", puan: int = 70):
        """🤖 Güven puanı yeterli başvuruları kayıtta otomatik onayla (varsayılan kapalı)"""
        c = cfg(ctx.guild.id)["oto"]
        if durum.lower() == "ac":
            c["ac"], c["min"] = True, max(40, min(95, puan))
        elif durum.lower() in ("kapat", "kapa"):
            c["ac"] = False
        isaretle()
        await ctx.send(f"🤖 Otomatik kayıt: **{'AÇIK (en az ' + str(c['min']) + ' puan)' if c['ac'] else 'KAPALI'}** • Puanı görmek için `td!guvenpuani @kişi`")

    @commands.command(name="scamkoruma", aliases=["scam"], usage="ac|kapat|ekle <alan adı>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def scamkoruma(self, ctx, islem: str = "", *, deger: str = ""):
        """🚫 Şüpheli (phishing) link içeren mesajları sil (varsayılan kapalı, botun Mesajları Yönet yetkisi ister)"""
        c = cfg(ctx.guild.id)["scam"]
        islem = islem.lower()
        if islem == "ac":
            c["ac"] = True
        elif islem in ("kapat", "kapa"):
            c["ac"] = False
        elif islem == "ekle" and deger.strip():
            c["ek"] = (c["ek"] + [deger.lower().strip()])[-50:]
        isaretle()
        await ctx.send(f"🚫 Scam koruması: **{'AÇIK' if c['ac'] else 'KAPALI'}** • Özel liste: {len(c['ek'])} kayıt\n`td!scamkoruma ac|kapat|ekle <alan adı>`")

    @commands.command(name="nukekoruma", aliases=["nuke"], usage="ac [uyar|rolal] | kapat")
    @commands.guild_only()
    @commands.has_permissions(administrator=True)
    async def nukekoruma(self, ctx, islem: str = "", mod: str = "uyar"):
        """🛡️ 1 dakikada 3+ kanal/rol silen kişiyi tespit et (uyar: sahibe DM, rolal: riskli rolleri de al)"""
        c = cfg(ctx.guild.id)["nuke"]
        if islem.lower() == "ac":
            c["ac"], c["mod"] = True, ("rolal" if mod.lower() == "rolal" else "uyar")
        elif islem.lower() in ("kapat", "kapa"):
            c["ac"] = False
        isaretle()
        await ctx.send(f"🛡️ Nuke koruması: **{'AÇIK (' + c['mod'] + ')' if c['ac'] else 'KAPALI'}** • Denetim kaydını görme yetkisi gerekir. Sunucu sahibi muaf.")

    @commands.command(name="aktifrol", usage="@rol <haftalık mesaj> | kapat")
    @commands.guild_only()
    @commands.has_permissions(manage_roles=True)
    async def aktifrol(self, ctx, rol: discord.Role = None, minimum: int = 50):
        """🏃 Haftada N+ mesaj yazana rolü otomatik ver, yazmayandan al"""
        c = cfg(ctx.guild.id)["aktif"]
        if rol is None:
            c["rol"] = 0
            isaretle()
            return await ctx.send("🏃 Aktif rol kapalı. Açmak için `td!aktifrol @rol <haftalık mesaj>`")
        if rol >= ctx.guild.me.top_role or rol.managed or rol.is_default():
            return await ctx.send("❌ Bu rolü veremem (botun rolü bu rolün üstünde olmalı).")
        c["rol"], c["min"] = rol.id, max(5, min(minimum, 5000))
        isaretle()
        await ctx.send(f"🏃 {rol.mention} rolü haftada **{c['min']}+ mesaj** yazanlara otomatik verilecek (saatte bir kontrol).", allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="akademikur", usage="<soru> | <cevap>")
    @commands.guild_only()
    @commands.has_permissions(administrator=True)
    async def akademikur(self, ctx, *, metin: str = ""):
        """🎓 Ceza akademisi: susturulan üye kural sorusunu doğru bilirse susturması kalkar (haftada 1)"""
        if "|" not in metin:
            veri["akademi"].pop(str(ctx.guild.id), None)
            isaretle()
            return await ctx.send("🎓 Kapalı. Açmak için `td!akademikur Sunucunun 1. kuralı nedir? | saygı`")
        soru, cevap = (x.strip() for x in metin.split("|", 1))
        veri["akademi"][str(ctx.guild.id)] = {"s": soru[:300], "c": cevap.lower()[:100], "son": {}}
        isaretle()
        await ctx.send("🎓 Ceza akademisi açıldı. Susturulan üyeler `td!akademi` ile soruyu görür.")

    @commands.command(name="akademi")
    @commands.guild_only()
    async def akademi(self, ctx, *, cevap: str = ""):
        """🎓 Susturulduysan: kural sorusunu doğru cevapla, susturma kalkar (haftada 1)"""
        a = veri["akademi"].get(str(ctx.guild.id))
        if a is None:
            return await ctx.send("🎓 Bu sunucuda ceza akademisi kapalı.")
        u = ctx.author
        if not u.timed_out_until or u.timed_out_until <= discord.utils.utcnow():
            return await ctx.send("🎓 Şu an susturulmuş değilsin.")
        if time.time() - a["son"].get(str(u.id), 0) < 7 * 86400:
            return await ctx.send("🎓 Akademi hakkını bu hafta zaten kullandın.")
        if not cevap:
            return await ctx.send(f"🎓 **Soru:** {a['s']}\nCevap: `td!akademi <cevabın>`")
        if cevap.lower().strip() != a["c"]:
            return await ctx.send("❌ Yanlış cevap, kuralları tekrar oku.")
        a["son"][str(u.id)] = time.time()
        isaretle()
        try:
            await u.timeout(None, reason="Ceza akademisi")
            await ctx.send("✅ Doğru! Susturman kaldırıldı. Kurallara dikkat 🎓")
        except discord.HTTPException:
            await ctx.send("⚠️ Doğru bildin ama susturmayı kaldıramadım (botun yetkisi yetmiyor).")

    @commands.command(name="arsiv", aliases=["arşiv"], usage="[#kanal] [adet=200]")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def arsiv(self, ctx, kanal: discord.TextChannel = None, adet: int = 200):
        """🗄️ Kanalın son mesajlarını .txt dosyası olarak yedekler (en çok 1000)"""
        kanal = kanal or ctx.channel
        if not kanal.permissions_for(ctx.guild.me).read_message_history:
            return await ctx.send("❌ O kanalın geçmişini okuyamıyorum.")
        adet = max(10, min(adet, 1000))
        async with ctx.typing():
            satir = []
            async for x in kanal.history(limit=adet, oldest_first=False):
                z = x.created_at.astimezone(TR).strftime("%Y-%m-%d %H:%M")
                ek = " ".join(a.url for a in x.attachments)
                satir.append(f"[{z}] {x.author} : {x.clean_content} {ek}".strip())
        veri_ = "\n".join(reversed(satir)).encode("utf-8")
        await ctx.send(f"🗄️ {kanal.mention} son **{len(satir)}** mesaj:", file=discord.File(io.BytesIO(veri_), filename=f"arsiv-{kanal.name}.txt"))


async def kur(bot, g):
    yukle()
    await bot.add_cog(V51Cog(bot))
    bot._v51_kayit = asyncio.create_task(kaydet_dongusu())
    bot._v51_dongu = asyncio.create_task(dongu(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["💎 Ekonomi+ 2 (v5.0)"] = [
            "`mezat ac <no> <fiyat>` / `teklif <id> <miktar>` Ürün mezadı  •  `craft` Üretim  •  `gununurunu` %30 indirim",
            "`bagis <miktar>` Topluluk hedefi  •  `bahisyt <miktar> [yazi|tura]` Yazı-tura bahsi  •  `yeniuye` Yeni üye görevi",
        ]
        ek["🛡️ Yönetim 2 (v5.0)"] = [
            "`guvenpuani [@kişi]` Güven puanı  •  `otokayit ac <puan>` Güvenilir başvuruyu otomatik onayla",
            "`scamkoruma ac|kapat` Phishing link sil  •  `nukekoruma ac [uyar|rolal]` Toplu silme koruması",
            "`aktifrol @rol <mesaj>` Aktiflik rolü  •  `akademikur <soru> | <cevap>` / `akademi` Susturma affı  •  `arsiv [#kanal] [adet]` Yedek .txt",
        ]
