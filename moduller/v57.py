# -*- coding: utf-8 -*-
"""
THEDLAX BOT v5.0 - Komut yönetimi: td!ayarlar panelinden her komut sunucuya özel açılıp kapatılabilir.
Kategori seç -> komutlar çok seçmeli listede görünür (✅ seçili = açık). Veri: veri_v57.json
"""
import os
import re
import sys
import json
import discord
from discord.ext import commands

DOSYA = "veri_v57.json"
veri = {"kapali": {}}
KORUNAN = {"ayarpanel", "ayarlar", "yardim", "help", "panel", "yonetpanel", "yoneticipanel", "surum"}
NO_PING = discord.AllowedMentions.none()


def yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            v = json.load(f)
        if isinstance(v.get("kapali"), dict):
            veri["kapali"] = v["kapali"]
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        print(f"v57 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
    except OSError as e:
        print(f"v57 verisi kaydedilemedi: {e!r}")


def sahip_komutu_mu(c):
    for x in c.checks:
        if "is_owner" in getattr(x, "__qualname__", ""):
            return True
    yardim = (c.help or c.short_doc or "").lower()
    return "bot sahibi" in yardim or "(sahip" in yardim


def yonetilebilir(bot):
    return [c for c in bot.commands if not c.hidden and c.name not in KORUNAN and not sahip_komutu_mu(c)]


def kategoriler(bot):
    """[(kategori adı, [komut adları])] — kategoriler td!yardim menüsünden alınır."""
    komutlar = yonetilebilir(bot)
    adlar = {}
    for c in komutlar:
        adlar[c.name.lower()] = c.name
        for a in c.aliases:
            adlar.setdefault(a.lower(), c.name)
    harita = {}
    try:
        sayfalar = sys.modules["__main__"].yardim_sayfalari()
    except Exception as e:
        print(f"v57 yardım kategorileri okunamadı: {e!r}")
        sayfalar = {}
    for kat, metin in sayfalar.items():
        for tok in re.findall(r"`([^`\s]+)", metin):
            tok = tok.lower()
            if tok.startswith("td!"):
                tok = tok[3:]
            ad = adlar.get(tok)
            if ad and ad not in harita:
                harita[ad] = kat
    grup = {}
    for c in komutlar:
        grup.setdefault(harita.get(c.name, "📦 Diğer"), []).append(c.name)
    return [(k, sorted(v)) for k, v in sorted(grup.items(), key=lambda x: (x[0] == "📦 Diğer", x[0]))]


async def komut_acik(ctx):
    """Global kontrol: sunucuda kapatılmış komutları engeller."""
    if ctx.guild is None or ctx.command is None:
        return True
    kapali = veri["kapali"].get(str(ctx.guild.id))
    if not kapali:
        return True
    c = ctx.command
    while c.parent is not None:
        c = c.parent
    if c.name in KORUNAN or c.name not in kapali:
        return True
    try:
        if await ctx.bot.is_owner(ctx.author):
            return True
    except Exception:
        pass
    try:
        await ctx.send(f"⛔ `{c.name}` komutu bu sunucuda kapatılmış. (Yetkililer: `td!ayarlar` → 🧩 Komut yönetimi)",
                       delete_after=8, allowed_mentions=NO_PING)
    except discord.HTTPException:
        pass
    raise commands.CheckFailure("komut kapalı")


class KomutYonet(discord.ui.View):
    def __init__(self, bot, guild, yazar_id, geri=None):
        super().__init__(timeout=300)
        self.bot, self.guild, self.yazar_id, self.geri = bot, guild, yazar_id, geri
        self.kat = kategoriler(bot)
        self.kp = self.ki = self.sp = 0
        self.kur()

    async def interaction_check(self, it):
        if it.user.id != self.yazar_id:
            await it.response.send_message("❌ Bu panel sana ait. `td!ayarlar` yaz.", ephemeral=True)
            return False
        if not it.user.guild_permissions.manage_guild:
            await it.response.send_message("❌ Bunun için **Sunucuyu Yönet** yetkin olmalı.", ephemeral=True)
            return False
        return True

    def kapali(self):
        return set(veri["kapali"].get(str(self.guild.id), []))

    def kur(self):
        self.clear_items()
        if not self.kat:
            return
        kap = self.kapali()
        bas = self.kp * 25
        dilim = self.kat[bas:bas + 25]
        opts = [discord.SelectOption(label=f"{ad} ({sum(1 for k in kmd if k not in kap)}/{len(kmd)})"[:100], value=str(bas + i),
                                     default=(bas + i == self.ki)) for i, (ad, kmd) in enumerate(dilim)]
        s1 = discord.ui.Select(placeholder="📂 Kategori seç", options=opts, row=0)
        s1.callback = self.kat_sec
        self.add_item(s1)
        ad, kmd = self.kat[self.ki]
        sayfa = kmd[self.sp * 25:self.sp * 25 + 25]
        opts2 = [discord.SelectOption(label=k, value=k, default=(k not in kap)) for k in sayfa]
        s2 = discord.ui.Select(placeholder="✅ Açık kalacak komutları seç (seçimi kaldırdığın kapanır)", options=opts2,
                               min_values=0, max_values=len(opts2), row=1)
        s2.callback = self.kmd_sec
        self.add_item(s2)
        kat_son = (self.kp + 1) * 25 >= len(self.kat)
        kmd_son = (self.sp + 1) * 25 >= len(kmd)
        for etiket, fn, kapat, satir in (("◀ Kategori", self.kat_geri, self.kp == 0, 2), ("Kategori ▶", self.kat_ileri, kat_son, 2),
                                         ("◀ Komut", self.kmd_geri, self.sp == 0, 2), ("Komut ▶", self.kmd_ileri, kmd_son, 2)):
            b = discord.ui.Button(label=etiket, style=discord.ButtonStyle.secondary, disabled=kapat, row=satir)
            b.callback = fn
            self.add_item(b)
        b = discord.ui.Button(label="Kategorinin hepsini aç", emoji="✅", style=discord.ButtonStyle.success, row=3)
        b.callback = self.hepsini_ac
        self.add_item(b)
        b = discord.ui.Button(label="Kategorinin hepsini kapat", emoji="⛔", style=discord.ButtonStyle.danger, row=3)
        b.callback = self.hepsini_kapat
        self.add_item(b)
        if self.geri is not None:
            b = discord.ui.Button(label="Ayarlar", emoji="⬅️", style=discord.ButtonStyle.secondary, row=3)
            b.callback = self.geri_don
            self.add_item(b)

    def embed(self):
        kap = self.kapali()
        e = discord.Embed(title="🧩 Komut yönetimi", color=0xFFCC00)
        e.description = ("Önce **kategori** seç, sonra açık kalacak komutları işaretle. **Seçimi kaldırdığın komut bu sunucuda kapanır.**\n"
                         "Kapattığın komutu sadece bot sahibi kullanabilir. `ayarlar`, `yardim`, `panel` kapatılamaz.")
        if self.kat:
            ad, kmd = self.kat[self.ki]
            acik = sum(1 for k in kmd if k not in kap)
            e.add_field(name=f"📂 {ad}", value=f"**{acik}/{len(kmd)}** komut açık • sayfa {self.sp + 1}/{max(1, (len(kmd) + 24) // 25)}", inline=False)
        tum = sum(len(k) for _, k in self.kat)
        kapali_liste = sorted(kap)
        e.add_field(name=f"⛔ Kapalı komutlar ({len(kapali_liste)}/{tum})",
                    value=(", ".join(f"`{k}`" for k in kapali_liste[:40]) + (" …" if len(kapali_liste) > 40 else "")) if kapali_liste else "Hiçbiri, hepsi açık.",
                    inline=False)
        return e

    async def yenile(self, it):
        self.kur()
        await it.response.edit_message(embed=self.embed(), view=self)

    async def kat_sec(self, it):
        self.ki = int(it.data["values"][0])
        self.sp = 0
        await self.yenile(it)

    async def kmd_sec(self, it):
        secili = set(it.data.get("values", []))
        ad, kmd = self.kat[self.ki]
        sayfa = kmd[self.sp * 25:self.sp * 25 + 25]
        kap = self.kapali()
        for k in sayfa:
            if k in secili:
                kap.discard(k)
            else:
                kap.add(k)
        self.yaz(kap)
        await self.yenile(it)

    def yaz(self, kap):
        if kap:
            veri["kapali"][str(self.guild.id)] = sorted(kap)
        else:
            veri["kapali"].pop(str(self.guild.id), None)
        kaydet()

    async def kat_geri(self, it):
        self.kp -= 1
        self.ki = self.kp * 25
        self.sp = 0
        await self.yenile(it)

    async def kat_ileri(self, it):
        self.kp += 1
        self.ki = self.kp * 25
        self.sp = 0
        await self.yenile(it)

    async def kmd_geri(self, it):
        self.sp -= 1
        await self.yenile(it)

    async def kmd_ileri(self, it):
        self.sp += 1
        await self.yenile(it)

    async def hepsini_ac(self, it):
        kap = self.kapali() - set(self.kat[self.ki][1])
        self.yaz(kap)
        await self.yenile(it)

    async def hepsini_kapat(self, it):
        kap = self.kapali() | set(self.kat[self.ki][1])
        self.yaz(kap)
        await self.yenile(it)

    async def geri_don(self, it):
        e, v = self.geri()
        await it.response.edit_message(embed=e, view=v)
        self.stop()


async def kur(bot, g):
    yukle()
    bot.add_check(komut_acik)
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🧩 Komut yönetimi (v5.0)"] = ["`ayarlar` panelinden 🧩 Komut yönetimi: her komutu bu sunucuda tek tek aç/kapat"]
