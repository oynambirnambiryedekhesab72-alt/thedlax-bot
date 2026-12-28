# -*- coding: utf-8 -*-
"""
THEDLAX BOT v5.0 - Sürüm duyurusu + "ilk 8 kişi 50.000 Dlax Coin kapsın" ödülü.
Duyuru botun bulunduğu TÜM sunucuların sohbet kanalına (otomatik seçilir) bir kez gider, butonu ilk basan 8 kişi
(tüm sunucular toplamı) ödülü alır. Yarıda kalırsa bot açılınca kalan sunuculara devam eder. Veri: veri_v56.json
"""
import os
import sys
import json
import time
import asyncio

import discord
from discord.ext import commands

DOSYA = "veri_v56.json"
DURUM = {"kirli": False, "gonderiyor": False}
veri = {"gonderilen": {}, "tamam": False, "kazananlar": [], "bitti_duzenlendi": False, "gunc": {}, "gunc_tamam": False}
KILIT = asyncio.Lock()

ODUL = 50_000
KONTENJAN = 8
MIN_HESAP_GUN = 7
GONDER_ARA = 1.3
NO_PING = discord.AllowedMentions.none()


def m(ad):
    return sys.modules[ad]


def para(n):
    return f"{int(n):,}".replace(",", ".")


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
        print(f"v56 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v56 verisi kaydedilemedi: {e!r}")


def kazanan_yazi():
    k = veri["kazananlar"]
    if not k:
        return "Henüz kimse kapmadı — ilk sen ol! ⚡"
    return "\n".join(f"**{i}.** {discord.utils.escape_markdown(x['ad'])}" for i, x in enumerate(k, 1))


def duyuru_embed(bitti=False):
    k = len(veri["kazananlar"])
    e = discord.Embed(color=0xFFCC00, title="🚀 THEDLAX-BOT v5.0 YAYINDA!")
    e.description = (
        "**Yeni sürüm geldi, bu güne kadarki en büyük güncelleme!**\n\n"
        "⚔️ **Boss, keşif, lig, 50 başarım** • 💹 **Borsa, çiftlik, kredi, loto**\n"
        "🔨 **Mezat, craft, bağış, günün ürünü** • 🏰 **Klan, wordle, turnuva, sunucu ligi**\n"
        "🃏 **Kart koleksiyonu, oyuncu pazarı, emlak, şirket** • 💼 **73 meslek**\n"
        "🎵 **Müzik geri geldi** • ✨ **110+ yeni animasyonlu emoji** • 🛡️ **Scam/nuke koruma**\n"
        "🎄 Yılbaşı etkinlikleri ve **20 Aralık'ta %50 indirim kampanyası** yolda!\n\n"
        "Detaylar için: `td!surum` • Tüm komutlar: `td!yardim`")
    if bitti:
        e.add_field(name="🏁 Ödül kampanyası bitti!", value=f"**{KONTENJAN}/{KONTENJAN}** kişi {para(ODUL)} 🪙 kaptı:\n{kazanan_yazi()}", inline=False)
    else:
        e.add_field(name=f"🎁 v5.0 ÖZEL: İLK {KONTENJAN} KİŞİYE {para(ODUL)} 🪙!",
                    value=f"Aşağıdaki butona **ilk basan {KONTENJAN} kişi** (tüm sunucular toplamı) **{para(ODUL)} Dlax Coin** kazanır!\n"
                          f"**Kapanlar ({k}/{KONTENJAN}):**\n{kazanan_yazi()}", inline=False)
    e.set_footer(text="THEDLAX-BOT v5.0 • Hesabın en az 7 günlük olmalı")
    return e


class OdulView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="ÖDÜLÜ KAP!", emoji="🎁", style=discord.ButtonStyle.success, custom_id="v56:odul")
    async def kap(self, interaction, button):
        await kapma(interaction)


async def kapma(interaction):
    u = interaction.user
    if u.bot:
        return
    async with KILIT:
        k = veri["kazananlar"]
        if len(k) >= KONTENJAN:
            return await interaction.response.send_message("🏁 Ödüller bitti, ama sıradaki etkinliklere hazır ol!", ephemeral=True)
        if any(x["uid"] == u.id for x in k):
            return await interaction.response.send_message("🎁 Ödülü zaten aldın!", ephemeral=True)
        gun = (discord.utils.utcnow() - u.created_at).days
        if gun < MIN_HESAP_GUN:
            return await interaction.response.send_message(f"🔒 Ödülü almak için hesabın en az {MIN_HESAP_GUN} günlük olmalı.", ephemeral=True)
        k.append({"uid": u.id, "ad": u.display_name[:32], "zaman": int(time.time()), "sunucu": getattr(interaction.guild, "id", 0)})
        sira = len(k)
        try:
            m("v15").eko_ekle(0, int(u.id), ODUL)
            m("v15").isaretle()
        except Exception as ex:
            k.pop()
            print(f"v56 ödül verilemedi: {ex!r}")
            return await interaction.response.send_message("❌ Bir hata oldu, tekrar dene.", ephemeral=True)
        kaydet()
        bitti = sira >= KONTENJAN
    e = duyuru_embed(bitti=bitti)
    try:
        await interaction.response.edit_message(embed=e, view=None if bitti else OdulView())
    except discord.HTTPException:
        try:
            await interaction.response.send_message("🎉 Kazandın!", ephemeral=True)
        except discord.HTTPException:
            pass
    try:
        await interaction.followup.send(f"🎉 **{discord.utils.escape_markdown(u.display_name)}** v5.0 ödülünü kaptı! "
                                        f"**+{para(ODUL)} 🪙** ({sira}/{KONTENJAN})", allowed_mentions=NO_PING)
    except discord.HTTPException:
        pass
    try:
        if m("v29") is not None:
            await m("v29").sahibe_dm(interaction.client, discord.Embed(
                title="🎁 v5.0 ödülü kapıldı", color=0xFFCC00,
                description=f"{sira}/{KONTENJAN} • {u} (`{u.id}`) • sunucu `{getattr(interaction.guild, 'id', 0)}`"))
    except Exception:
        pass
    if bitti and not veri["bitti_duzenlendi"]:
        asyncio.create_task(tumunu_kapat(interaction.client))


async def tumunu_kapat(bot):
    """Kampanya bitince tüm sunuculardaki mesajlardaki butonu kaldırır."""
    veri["bitti_duzenlendi"] = True
    kaydet()
    e = duyuru_embed(bitti=True)
    for gid, (cid, mid) in list(veri["gonderilen"].items()) + list(veri["gunc"].items()):
        ch = bot.get_channel(int(cid))
        if ch is None:
            continue
        try:
            await ch.get_partial_message(int(mid)).edit(embed=e, view=None)
        except (discord.HTTPException, discord.Forbidden):
            pass
        await asyncio.sleep(0.7)


def hedefler(bot):
    try:
        return m("v41").hedefler(bot)
    except Exception as ex:
        print(f"v56 hedef listesi alınamadı: {ex!r}")
        return []


async def gonder(bot):
    """Duyuruyu henüz gitmediği her sunucuya gönderir (yarıda kalırsa devam eder)."""
    if DURUM["gonderiyor"] or veri["tamam"]:
        return 0, 0
    DURUM["gonderiyor"] = True
    ok = hata = 0
    try:
        liste = [(g, ch) for g, ch in hedefler(bot) if str(g.id) not in veri["gonderilen"]]
        print(f"v56: v5.0 duyurusu {len(liste)} sunucuya gönderiliyor...")
        for g, ch in liste:
            if len(veri["kazananlar"]) >= KONTENJAN:
                e = duyuru_embed(bitti=True)
                view = None
            else:
                e = duyuru_embed()
                view = OdulView()
            try:
                mesaj = await ch.send(embed=e, view=view, allowed_mentions=NO_PING)
                veri["gonderilen"][str(g.id)] = [ch.id, mesaj.id]
                ok += 1
            except (discord.Forbidden, discord.HTTPException):
                veri["gonderilen"][str(g.id)] = [0, 0]          # tekrar denenmesin
                hata += 1
            if (ok + hata) % 20 == 0:
                kaydet()
            await asyncio.sleep(GONDER_ARA)
        veri["tamam"] = True
        kaydet()
        print(f"v56: duyuru bitti: {ok} gitti, {hata} gönderilemedi.")
        try:
            if m("v29") is not None:
                await m("v29").sahibe_dm(bot, discord.Embed(title="🚀 v5.0 duyurusu bitti", color=0xFFCC00,
                                                            description=f"{ok} sunucuya gitti, {hata} sunucuya gönderilemedi."))
        except Exception:
            pass
    finally:
        DURUM["gonderiyor"] = False
    return ok, hata


async def gunc_gonder(bot):
    """Aynı duyuruyu sunucuların GÜNCELLEME kanalına da gönderir (sohbet kanalıyla aynıysa atlar)."""
    if DURUM["gonderiyor"] or veri["gunc_tamam"]:
        return 0, 0
    cog = bot.get_cog("V33")
    if cog is None:
        return 0, 0
    DURUM["gonderiyor"] = True
    ok = hata = 0
    try:
        for g in list(bot.guilds):
            if str(g.id) in veri["gunc"]:
                continue
            try:
                ch = cog.duyuru_kanali(g)
            except Exception:
                ch = None
            sohbet = veri["gonderilen"].get(str(g.id), [0, 0])[0]
            if ch is None or ch.id == sohbet:
                continue
            bitti = len(veri["kazananlar"]) >= KONTENJAN
            try:
                mesaj = await ch.send(embed=duyuru_embed(bitti=bitti), view=None if bitti else OdulView(), allowed_mentions=NO_PING)
                veri["gunc"][str(g.id)] = [ch.id, mesaj.id]
                ok += 1
            except (discord.Forbidden, discord.HTTPException):
                veri["gunc"][str(g.id)] = [0, 0]
                hata += 1
            await asyncio.sleep(GONDER_ARA)
        veri["gunc_tamam"] = True
        kaydet()
        print(f"v56: güncelleme kanallarına gitti: {ok}, gönderilemedi: {hata}.")
    finally:
        DURUM["gonderiyor"] = False
    return ok, hata


class V56Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.basladi = False

    @commands.Cog.listener()
    async def on_ready(self):
        if self.basladi:
            return
        self.basladi = True
        await asyncio.sleep(90)
        try:
            await gonder(self.bot)
            await gunc_gonder(self.bot)
        except Exception as ex:
            print(f"v56 duyuru hatası: {ex!r}")

    @commands.command(name="v5durum", usage="")
    @commands.is_owner()
    async def v5durum(self, ctx):
        """(Bot sahibi) v5.0 duyurusu ve ödül durumu"""
        gitti = sum(1 for c, _ in veri["gonderilen"].values() if c)
        await ctx.send(f"🚀 Duyuru: {gitti} sunucuya gitti • {'✅ tamam' if veri['tamam'] else '⏳ sürüyor/bekliyor'}\n"
                       f"🎁 Ödül: {len(veri['kazananlar'])}/{KONTENJAN}\n{kazanan_yazi()}")


async def kur(bot, g):
    yukle()
    bot.add_view(OdulView())
    await bot.add_cog(V56Cog(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🚀 v5.0 (sahip)"] = ["`v5durum` v5.0 duyuru/ödül durumu"]
