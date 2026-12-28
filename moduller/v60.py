# -*- coding: utf-8 -*-
"""THEDLAX BOT - v60: butonlu moderasyon (kick/ban/timeout/unban/rolver/rolal, argümansız yazınca açılır),
haftalık mesaj liderliği ödülü, panelden komut çalıştırma yardımcıları. Veri: veri_v60.json"""
import os
import sys
import json
import time
import copy
import asyncio
import datetime

import discord
from discord.ext import commands

DOSYA = "veri_v60.json"
TR = datetime.timezone(datetime.timedelta(hours=3))
ODULLER = [5000, 3000, 1500]
MIN_MESAJ = 20
veri = {"id": "", "g": {}, "kapali": []}
kirli = False


def m(ad):
    return sys.modules.get(ad)


def yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            v = json.load(f)
        for k in veri:
            if type(v.get(k)) is type(veri[k]):
                veri[k] = v[k]
    except Exception:
        pass


def kaydet():
    global kirli
    try:
        with open(DOSYA + ".tmp", "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(DOSYA + ".tmp", DOSYA)
        kirli = False
    except Exception as e:
        print(f"v60 kayıt hatası: {e!r}")


def hafta_id():
    y, h, _ = datetime.datetime.now(TR).isocalendar()
    return f"{y}-{h:02d}"


async def komut_calistir(bot, it, satir):
    """Panelden: gerçek komutu tıklayan kişinin yetkisiyle çalıştırır (komutun kendi yetki kontrolleri geçerli)."""
    try:
        msg = copy.copy(it.message)
    except Exception:
        msg = it.message
    msg.content = "td!" + satir
    msg.author = it.user
    ctx = await bot.get_context(msg)
    if ctx.command is None:
        return await it.followup.send("❌ Komut bulunamadı.", ephemeral=True)
    await bot.invoke(ctx)


# ---------------------------------------------------------------- butonlu moderasyon
SEBEPLER = ["Spam", "Hakaret / küfür", "Reklam", "Kural ihlali", "Tartışma çıkarma", "Sebep belirtilmedi"]
SURELER = [("5 dakika", "5m"), ("1 saat", "1h"), ("6 saat", "6h"), ("1 gün", "1d"), ("7 gün", "7d"), ("28 gün", "28d")]
BASLIK = {"kick": "👢 Üye at", "ban": "🔨 Üye yasakla", "timeout": "🔇 Üye sustur", "untimeout": "🔊 Susturmayı kaldır",
          "rolver": "➕ Rol ver", "rolal": "➖ Rol al", "unban": "♻️ Yasağı kaldır"}
KULLANICILI = ("kick", "ban", "timeout", "untimeout", "rolver", "rolal")


class ModPanel(discord.ui.View):
    def __init__(self, ctx, komut, bans=None):
        super().__init__(timeout=180)
        self.ctx, self.komut = ctx, komut
        self.uye = self.rol = self.banid = None
        self.sebep, self.sure = "Sebep belirtilmedi", "1h"
        if komut in KULLANICILI:
            s = discord.ui.UserSelect(placeholder="Kişi seç...")
            s.callback = self._uye
            self.us = s
            self.add_item(s)
        if komut in ("rolver", "rolal"):
            s = discord.ui.RoleSelect(placeholder="Rol seç...")
            s.callback = self._rol
            self.rs = s
            self.add_item(s)
        if komut == "unban":
            s = discord.ui.Select(placeholder="Yasaklı kişiyi seç...", options=[
                discord.SelectOption(label=str(b.user)[:100], value=str(b.user.id), description=(b.reason or "")[:100] or None) for b in bans[:25]])
            s.callback = self._ban
            self.bs = s
            self.add_item(s)
        if komut == "timeout":
            s = discord.ui.Select(placeholder="Süre (varsayılan 1 saat)", options=[discord.SelectOption(label=a, value=b) for a, b in SURELER])
            s.callback = self._sure
            self.add_item(s)
        if komut in ("kick", "ban", "timeout"):
            s = discord.ui.Select(placeholder="Sebep (varsayılan: belirtilmedi)", options=[discord.SelectOption(label=x) for x in SEBEPLER])
            s.callback = self._sebep
            self.add_item(s)
        ok = discord.ui.Button(label="Uygula", emoji="✅", style=discord.ButtonStyle.success, row=4)
        ok.callback = self._uygula
        iptal = discord.ui.Button(label="İptal", emoji="✖️", style=discord.ButtonStyle.danger, row=4)
        iptal.callback = self._iptal
        self.add_item(ok)
        self.add_item(iptal)

    def embed(self):
        satir = []
        if self.komut in KULLANICILI:
            satir.append(f"Kişi: {self.uye.mention if self.uye else '— seçilmedi —'}")
        if self.komut in ("rolver", "rolal"):
            satir.append(f"Rol: {self.rol.mention if self.rol else '— seçilmedi —'}")
        if self.komut == "unban":
            satir.append(f"Kişi: {'<@' + str(self.banid) + '>' if self.banid else '— seçilmedi —'}")
        if self.komut == "timeout":
            satir.append("Süre: **" + next(a for a, b in SURELER if b == self.sure) + "**")
        if self.komut in ("kick", "ban", "timeout"):
            satir.append(f"Sebep: **{self.sebep}**")
        return discord.Embed(title=BASLIK[self.komut], description="\n".join(satir) + "\n\nSeçimini yapıp **✅ Uygula**'ya bas.", color=0xFFCC00)

    async def interaction_check(self, it):
        if it.user.id != self.ctx.author.id:
            await it.response.send_message("Bu paneli sadece komutu yazan kullanabilir.", ephemeral=True)
            return False
        return True

    async def _uye(self, it):
        self.uye = self.us.values[0]
        await it.response.edit_message(embed=self.embed(), view=self)

    async def _rol(self, it):
        self.rol = self.rs.values[0]
        await it.response.edit_message(embed=self.embed(), view=self)

    async def _ban(self, it):
        self.banid = int(self.bs.values[0])
        await it.response.edit_message(embed=self.embed(), view=self)

    async def _sure(self, it):
        self.sure = it.data["values"][0]
        await it.response.edit_message(embed=self.embed(), view=self)

    async def _sebep(self, it):
        self.sebep = it.data["values"][0]
        await it.response.edit_message(embed=self.embed(), view=self)

    async def _iptal(self, it):
        self.stop()
        await it.response.edit_message(content="İptal edildi.", embed=None, view=None)

    async def _uygula(self, it):
        k = self.komut
        if k in KULLANICILI and self.uye is None:
            return await it.response.send_message("Önce bir kişi seç.", ephemeral=True)
        if k in ("rolver", "rolal") and self.rol is None:
            return await it.response.send_message("Önce bir rol seç.", ephemeral=True)
        if k == "unban" and self.banid is None:
            return await it.response.send_message("Önce bir kişi seç.", ephemeral=True)
        await it.response.defer()
        self.stop()
        await it.message.edit(content="⏳ Uygulanıyor...", embed=None, view=None)
        cmd = it.client.get_command(k)
        try:
            if k == "kick":
                await self.ctx.invoke(cmd, self.uye, sebep=self.sebep)
            elif k == "ban":
                await self.ctx.invoke(cmd, self.uye, sebep=self.sebep)
            elif k == "timeout":
                await self.ctx.invoke(cmd, self.uye, self.sure, sebep=self.sebep)
            elif k == "unban":
                await self.ctx.invoke(cmd, await it.client.fetch_user(self.banid))
            else:
                await self.ctx.invoke(cmd, self.uye, self.rol) if k in ("rolver", "rolal") else await self.ctx.invoke(cmd, self.uye)
            await it.message.edit(content="✅ İşlem tamamlandı.")
        except Exception as e:
            await it.message.edit(content=f"❌ Yapılamadı: {str(getattr(e, 'original', e))[:180]}")


async def panel(ctx):
    """Argümansız yazılan moderasyon komutu için butonlu panel. True = panel açıldı."""
    k = ctx.command.name
    if k not in BASLIK or ctx.guild is None:
        return False
    bans = None
    if k == "unban":
        try:
            bans = [b async for b in ctx.guild.bans(limit=25)]
        except discord.HTTPException:
            return False
        if not bans:
            await ctx.send("✅ Bu sunucuda yasaklı kimse yok.")
            return True
    v = ModPanel(ctx, k, bans)
    v.mesaj = await ctx.send(embed=v.embed(), view=v)
    return True


# ---------------------------------------------------------------- haftalık mesaj liderliği
class V60Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, mesaj):
        global kirli
        if mesaj.author.bot or mesaj.guild is None or not mesaj.content:
            return
        if str(mesaj.guild.id) in veri["kapali"]:
            return
        g = veri["g"].setdefault(str(mesaj.guild.id), {})
        u = str(mesaj.author.id)
        g[u] = g.get(u, 0) + 1
        kirli = True

    @commands.command(name="kanalsiz")
    @commands.is_owner()
    async def kanalsiz(self, ctx):
        """(Bot sahibi) Duyuru gidecek kanalı bulunamayan sunucuları ve nedenini listeler"""
        v41 = m("v41")
        satir = []
        for g in self.bot.guilds:
            ch = v41.kanal_sec(g)
            if ch is None:
                iz = [c for c in g.text_channels if c.permissions_for(g.me).view_channel]
                neden = "botun hiçbir kanala yazma/gömme izni yok" if not any(c.permissions_for(g.me).send_messages and c.permissions_for(g.me).embed_links for c in iz) else "uygun kanal yok"
                satir.append(f"❌ **{g.name}** ({g.id}) — {neden}")
        await ctx.send("\n".join(satir) if satir else f"✅ {len(self.bot.guilds)} sunucunun hepsinde duyuru kanalı bulundu.")

    @commands.command(name="haftalider", aliases=["haftaliderlik", "haftaliste"])
    @commands.guild_only()
    async def haftalider(self, ctx):
        """🏆 Bu haftanın mesaj liderleri (pazartesi sıfırlanır, ilk 3 kişi coin kazanır)"""
        g = veri["g"].get(str(ctx.guild.id), {})
        top = sorted(g.items(), key=lambda x: -x[1])[:10]
        if not top:
            return await ctx.send("Bu hafta henüz mesaj yok.")
        madalya = ["🥇", "🥈", "🥉"]
        satir = [f"{madalya[i] if i < 3 else str(i + 1) + '.'} <@{u}> — **{n}** mesaj" for i, (u, n) in enumerate(top)]
        e = discord.Embed(title="🏆 Haftalık mesaj liderliği", description="\n".join(satir), color=0xFFCC00)
        e.set_footer(text=f"Ödüller: {ODULLER[0]:,} / {ODULLER[1]:,} / {ODULLER[2]:,} Dlax Coin • en az {MIN_MESAJ} mesaj • pazartesi sıfırlanır")
        await ctx.send(embed=e, allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="haftalikodul", usage="ac|kapat")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def haftalikodul(self, ctx, islem: str = ""):
        """🏆 Haftalık liderlik ödülünü aç/kapat (varsayılan açık)"""
        gid = str(ctx.guild.id)
        if islem.lower() == "kapat" and gid not in veri["kapali"]:
            veri["kapali"].append(gid)
            veri["g"].pop(gid, None)
        elif islem.lower() == "ac" and gid in veri["kapali"]:
            veri["kapali"].remove(gid)
        kaydet()
        await ctx.send(f"🏆 Haftalık liderlik ödülü: **{'KAPALI' if gid in veri['kapali'] else 'AÇIK'}** • `td!haftalider`")

    async def dagit(self):
        v15 = m("v15")
        eski = veri["g"]
        veri["g"] = {}
        for gid, kisiler in eski.items():
            g = self.bot.get_guild(int(gid))
            if g is None or gid in veri["kapali"]:
                continue
            top = [(u, n) for u, n in sorted(kisiler.items(), key=lambda x: -x[1]) if n >= MIN_MESAJ and g.get_member(int(u))][:3]
            if not top:
                continue
            satir = []
            for i, (u, n) in enumerate(top):
                try:
                    v15.eko_ekle(0, int(u), ODULLER[i])
                except Exception as e:
                    print(f"v60 ödül hatası: {e!r}")
                satir.append(f"{['🥇', '🥈', '🥉'][i]} <@{u}> — {n} mesaj → **+{ODULLER[i]:,}** 🪙")
            try:
                v15.isaretle()
            except Exception:
                pass
            ch = m("v41").kanal_sec(g) if m("v41") else None
            if ch is not None:
                try:
                    await ch.send(embed=discord.Embed(title="🏆 Haftanın en aktifleri!", description="\n".join(satir), color=0xFFCC00),
                                  allowed_mentions=discord.AllowedMentions(users=True))
                except discord.HTTPException:
                    pass
                await asyncio.sleep(1)

    async def dongu(self):
        await self.bot.wait_until_ready()
        while True:
            try:
                h = hafta_id()
                if veri["id"] != h:
                    if veri["id"]:
                        await self.dagit()
                    veri["id"] = h
                    kaydet()
                elif kirli:
                    kaydet()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                print(f"v60 döngü hatası: {e!r}")
            await asyncio.sleep(60)


async def kur(bot, g):
    yukle()
    await bot.add_cog(V60Cog(bot))
    bot._v60_dongu = asyncio.create_task(bot.cogs["V60Cog"].dongu())
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🏆 Haftalık liderlik"] = ["`haftalider` Haftanın en çok mesaj atanları (ilk 3 coin kazanır)  •  `haftalikodul ac|kapat` (Yönetici)",
                                      "Butonlu moderasyon: `kick` `ban` `timeout` `unban` `rolver` `rolal` komutlarını kişi yazmadan gönder, panel açılır"]
