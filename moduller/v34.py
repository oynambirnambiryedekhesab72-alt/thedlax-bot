# -*- coding: utf-8 -*-
"""
THEDLAX BOT v4.2 - Moderasyon derinliği + Etkinlik + Boost + Araçlar

  🛡️ Vaka sistemi      : ban / unban / kick / timeout otomatik vaka numarası alır (kim, ne zaman, neden), td!vaka, td!vakalar
  📝 Yetkili notları    : td!notekle @kişi metin  -> sadece yetkililer görür (td!notlar)
  ⏱️ Geçici cezalar     : td!tempban @kişi 7g sebep, td!temprol @kişi @rol 2sa  (süre dolunca bot kendisi geri alır)
  📅 Etkinlik sistemi   : butonlu katılım listesi, başlamadan 15 dk önce DM, başlayınca etiket
  💎 Boost teşekkürü    : biri sunucuyu boostlayınca mesaj
  👻 Hayalet ping logu  : etiketleyip silenleri yakalar
  🧰 Araçlar            : td!renk, td!rollistesi

Veri: veri_v34.json (otomatik yedeğe girer)
"""
import os
import re
import sys
import json
import time
import asyncio
import traceback

import discord
from discord.ext import commands, tasks

DOSYA = "veri_v34.json"
NO_PING = discord.AllowedMentions.none()
VAKA_MAX = 1000
NOT_MAX = 30

TUR = {"ban": "🔨 Ban", "unban": "♻️ Ban kaldırıldı", "kick": "👢 Atma", "timeout": "⏳ Susturma",
       "tempban": "⏱️ Geçici ban", "temprol": "🏷️ Geçici rol"}
RENK = {"ban": 0xED4245, "unban": 0x57F287, "kick": 0xE67E22, "timeout": 0xFEE75C, "tempban": 0xED4245, "temprol": 0x5865F2}

veri = {"sunucu": {}, "gecici": [], "gecici_sayac": 0, "etkinlik": {}}


def yukle():
    if os.path.exists(DOSYA):
        try:
            with open(DOSYA, encoding="utf-8") as f:
                veri.update(json.load(f))
        except (OSError, ValueError) as e:
            print(f"v34 verisi okunamadı: {e!r}")
    veri.setdefault("sunucu", {})
    veri.setdefault("gecici", [])
    veri.setdefault("gecici_sayac", 0)
    veri.setdefault("etkinlik", {})


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
    except OSError as e:
        print(f"v34 verisi kaydedilemedi: {e!r}")


def ayar(gid):
    d = veri["sunucu"].setdefault(str(gid), {})
    d.setdefault("vaka_sayac", 0)
    d.setdefault("vakalar", [])
    d.setdefault("vaka_kanal", None)
    d.setdefault("notlar", {})
    d.setdefault("boost", {"kanal": None, "metin": None})
    d.setdefault("hayalet", {"kanal": None})
    return d


def kisalt(m, n):
    m = m or ""
    return m if len(m) <= n else m[:n - 1] + "…"


BIRIMLER = {"sn": 1, "s": 1, "dk": 60, "m": 60, "sa": 3600, "h": 3600, "g": 86400, "d": 86400,
            "hf": 604800, "w": 604800, "ay": 2592000}


def sure_coz(metin):
    """'30dk', '2sa', '7g', '1hf', '1ay' -> saniye (anlaşılmazsa None)."""
    m = re.fullmatch(r"(\d{1,6})\s*(sn|dk|sa|hf|ay|s|m|h|g|d|w)", (metin or "").strip().lower())
    if not m:
        return None
    return int(m.group(1)) * BIRIMLER[m.group(2)]


def sure_yaz(sn):
    sn = int(sn)
    parcalar = []
    for ad, b in (("gün", 86400), ("saat", 3600), ("dk", 60)):
        if sn >= b:
            parcalar.append(f"{sn // b} {ad}")
            sn %= b
    return " ".join(parcalar[:2]) or f"{sn} sn"


async def sayfali(ctx, baslik, satirlar, renk=0x5865F2, boy=10):
    """Uzun listeleri ◀ ▶ butonlu sayfalar halinde gönderir (v35 sayfalayıcısı yoksa ilk sayfa)."""
    v35 = sys.modules.get("v35")
    if v35 is not None:
        return await v35.sayfali_gonder(ctx, baslik, satirlar, renk, boy)
    await ctx.send(embed=discord.Embed(title=baslik, description="\n".join(satirlar[:boy]) or "Kayıt yok", color=renk), allowed_mentions=NO_PING)


def vaka_embed(v):
    e = discord.Embed(title=f"📁 Vaka #{v['no']} • {TUR.get(v['tur'], v['tur'])}", color=RENK.get(v["tur"], 0x99AAB5))
    e.add_field(name="Hedef", value=f"<@{v['hedef']}> (`{v['hedef']}`)", inline=True)
    e.add_field(name="Yetkili", value=f"<@{v['yetkili']}>" if v.get("yetkili") else "Bilinmiyor", inline=True)
    if v.get("sure"):
        e.add_field(name="Süre", value=sure_yaz(v["sure"]), inline=True)
    e.add_field(name="Sebep", value=kisalt(v.get("sebep") or "Belirtilmedi", 1000), inline=False)
    e.add_field(name="Zaman", value=f"<t:{v['zaman']}:F> • <t:{v['zaman']}:R>", inline=False)
    return e


# ======================================================================
# Etkinlik düğmeleri
# ======================================================================
class EtkinlikButon(discord.ui.DynamicItem[discord.ui.Button], template=r"td34:ev:(?P<d>kat|belki|yok)"):
    ETIKET = {"kat": ("Katılıyorum", "✅", discord.ButtonStyle.success),
              "belki": ("Belki", "❔", discord.ButtonStyle.secondary),
              "yok": ("Katılamam", "❌", discord.ButtonStyle.danger)}

    def __init__(self, d):
        etiket, emoji, stil = self.ETIKET[d]
        super().__init__(discord.ui.Button(label=etiket, emoji=emoji, style=stil, custom_id=f"td34:ev:{d}"))
        self.d = d

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["d"])

    async def callback(self, interaction):
        cog = interaction.client.get_cog("V34")
        try:
            if cog is None:
                return await interaction.response.send_message("❌ Bu sistem şu an çalışmıyor.", ephemeral=True)
            await cog.etkinlik_buton(interaction, self.d)
        except Exception:
            traceback.print_exc()
            try:
                if interaction.response.is_done():
                    await interaction.followup.send("❌ Bir hata oldu, tekrar dene.", ephemeral=True)
                else:
                    await interaction.response.send_message("❌ Bir hata oldu, tekrar dene.", ephemeral=True)
            except discord.HTTPException:
                pass


def etkinlik_gorunumu():
    v = discord.ui.View(timeout=None)
    for d in ("kat", "belki", "yok"):
        v.add_item(EtkinlikButon(d))
    return v


def etkinlik_embed(ev):
    e = discord.Embed(title=f"📅 {ev['baslik']}", description=ev.get("aciklama") or None,
                      color=0x57F287 if ev.get("basladi") else 0x5865F2)
    e.add_field(name="🕒 Başlangıç", value=f"<t:{ev['bitis']}:F> • <t:{ev['bitis']}:R>", inline=False)
    for anahtar, ad in (("kat", "✅ Katılıyor"), ("belki", "❔ Belki"), ("yok", "❌ Katılamıyor")):
        liste = ev[anahtar]
        metin = " ".join(f"<@{u}>" for u in liste[:15]) + (f" +{len(liste) - 15}" if len(liste) > 15 else "")
        e.add_field(name=f"{ad} ({len(liste)})", value=metin or "—", inline=True)
    e.set_footer(text=("🎉 Etkinlik başladı" if ev.get("basladi") else f"Düzenleyen: {ev['sahip_ad']}"))
    return e


# ======================================================================
class V34(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.atla = {}                     # kendi komutlarımızın yaptığı ban/unban tekrar vaka açmasın

    async def cog_load(self):
        self.dongu.start()

    async def cog_unload(self):
        self.dongu.cancel()

    # ------------------------------------------------------------------ yardımcılar
    @staticmethod
    def hiyerarsi(ctx, hedef):
        g = ctx.guild
        if hedef.id == g.owner_id:
            return False
        if ctx.author.id != g.owner_id and ctx.author.top_role <= hedef.top_role:
            return False
        return g.me.top_role > hedef.top_role

    async def denetim(self, guild, eylem, hedef_id):
        if guild.me is None or not guild.me.guild_permissions.view_audit_log:   # bot sunucudan çıkarken me boş olur
            return None, None
        try:
            async for e in guild.audit_logs(limit=6, action=eylem):
                if e.target is not None and getattr(e.target, "id", None) == hedef_id \
                        and (discord.utils.utcnow() - e.created_at).total_seconds() < 20:
                    return (e.user.id if e.user else None), e.reason
        except discord.HTTPException:
            pass
        return None, None

    async def vaka_ac(self, guild, tur, hedef_id, yetkili_id, sebep, sure=None):
        a = ayar(guild.id)
        a["vaka_sayac"] += 1
        v = {"no": a["vaka_sayac"], "tur": tur, "hedef": hedef_id, "yetkili": yetkili_id,
             "sebep": sebep or "Belirtilmedi", "zaman": int(time.time()), "sure": sure}
        a["vakalar"].append(v)
        a["vakalar"] = a["vakalar"][-VAKA_MAX:]
        kaydet()
        kanal = guild.get_channel(a["vaka_kanal"]) if a["vaka_kanal"] else None
        if kanal is not None:
            try:
                await kanal.send(embed=vaka_embed(v), allowed_mentions=NO_PING)
            except discord.HTTPException:
                pass
        return v

    # ------------------------------------------------------------------ otomatik vaka (kim yaparsa yapsın)
    @commands.Cog.listener()
    async def on_member_ban(self, guild, user):
        if self.atla.pop(("ban", guild.id, user.id), None):
            return
        await asyncio.sleep(1.5)
        yetkili, sebep = await self.denetim(guild, discord.AuditLogAction.ban, user.id)
        await self.vaka_ac(guild, "ban", user.id, yetkili, sebep)

    @commands.Cog.listener()
    async def on_member_unban(self, guild, user):
        if self.atla.pop(("unban", guild.id, user.id), None):
            return
        await asyncio.sleep(1.5)
        yetkili, sebep = await self.denetim(guild, discord.AuditLogAction.unban, user.id)
        await self.vaka_ac(guild, "unban", user.id, yetkili, sebep)

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        await asyncio.sleep(1.5)
        yetkili, sebep = await self.denetim(member.guild, discord.AuditLogAction.kick, member.id)
        if yetkili is not None or sebep is not None:
            await self.vaka_ac(member.guild, "kick", member.id, yetkili, sebep)

    @commands.Cog.listener()
    async def on_member_update(self, once, sonra):
        # timeout verildi
        if sonra.timed_out_until and once.timed_out_until != sonra.timed_out_until:
            await asyncio.sleep(1.5)
            yetkili, sebep = await self.denetim(sonra.guild, discord.AuditLogAction.member_update, sonra.id)
            sure = int((sonra.timed_out_until - discord.utils.utcnow()).total_seconds())
            await self.vaka_ac(sonra.guild, "timeout", sonra.id, yetkili, sebep, max(sure, 0))
        # boost teşekkürü
        if once.premium_since is None and sonra.premium_since is not None:
            b = ayar(sonra.guild.id)["boost"]
            kanal = sonra.guild.get_channel(b["kanal"]) if b["kanal"] else None
            if kanal is not None:
                metin = (b["metin"] or "💎 {uye} sunucuyu **boostladı**! Çok teşekkürler 💜 Sunucumuz artık **{sayi}** boost'a sahip.")
                metin = metin.replace("{uye}", sonra.mention).replace("{sunucu}", sonra.guild.name) \
                             .replace("{sayi}", str(sonra.guild.premium_subscription_count or 0))
                e = discord.Embed(description=metin[:4000], color=0xF47FFF)
                e.set_thumbnail(url=sonra.display_avatar.url)
                try:
                    await kanal.send(content=sonra.mention, embed=e, allowed_mentions=discord.AllowedMentions(users=True))
                except discord.HTTPException:
                    pass

    # ------------------------------------------------------------------ hayalet ping
    @commands.Cog.listener()
    async def on_message_delete(self, message):
        if message.guild is None or message.author.bot:
            return
        kanal_id = ayar(message.guild.id)["hayalet"]["kanal"]
        if not kanal_id:
            return
        hedefler = [m for m in message.mentions if not m.bot and m.id != message.author.id]
        if not hedefler and not message.role_mentions and not message.mention_everyone:
            return
        if (discord.utils.utcnow() - message.created_at).total_seconds() > 300:
            return
        kanal = message.guild.get_channel(kanal_id)
        if kanal is None:
            return
        e = discord.Embed(title="👻 Hayalet ping", color=0x99AAB5, description=kisalt(message.content, 1500))
        e.add_field(name="Gönderen", value=message.author.mention, inline=True)
        e.add_field(name="Kanal", value=message.channel.mention, inline=True)
        kisiler = [m.mention for m in hedefler] + [r.mention for r in message.role_mentions] + (["@everyone/@here"] if message.mention_everyone else [])
        e.add_field(name="Etiketlenenler", value=kisalt(" ".join(kisiler), 1000), inline=False)
        try:
            await kanal.send(embed=e, allowed_mentions=NO_PING)
        except discord.HTTPException:
            pass

    # ------------------------------------------------------------------ arka plan döngüsü
    @tasks.loop(seconds=30)
    async def dongu(self):
        try:
            await self.gecici_kontrol()
            await self.etkinlik_kontrol()
        except Exception:
            traceback.print_exc()

    @dongu.before_loop
    async def dongu_once(self):
        await self.bot.wait_until_ready()

    async def gecici_kontrol(self):
        simdi = time.time()
        for g in [x for x in veri["gecici"] if x["bitis"] <= simdi]:
            await self.gecici_bitir(g)

    async def gecici_bitir(self, g, yetkili_id=None):
        if g in veri["gecici"]:
            veri["gecici"].remove(g)
            kaydet()
        guild = self.bot.get_guild(g["gid"])
        if guild is None:
            return
        try:
            if g["tur"] == "ban":
                self.atla[("unban", guild.id, g["uid"])] = time.time()
                await guild.unban(discord.Object(id=g["uid"]), reason="Geçici ban süresi doldu")
                await self.vaka_ac(guild, "unban", g["uid"], yetkili_id, "Geçici ban süresi doldu")
            else:
                uye, rol = guild.get_member(g["uid"]), guild.get_role(g["rol"])
                if uye is not None and rol is not None and rol in uye.roles:
                    await uye.remove_roles(rol, reason="Geçici rol süresi doldu")
        except discord.HTTPException:
            pass

    async def etkinlik_kontrol(self):
        simdi = time.time()
        for mid, ev in list(veri["etkinlik"].items()):
            guild = self.bot.get_guild(ev["gid"])
            if guild is None:
                veri["etkinlik"].pop(mid, None)
                continue
            kalan = ev["bitis"] - simdi
            baglanti = f"https://discord.com/channels/{ev['gid']}/{ev['kanal']}/{mid}"
            if 0 < kalan <= 900 and not ev["hatirlatma"]:
                ev["hatirlatma"] = True
                kaydet()
                for uid in ev["kat"]:
                    uye = guild.get_member(uid)
                    if uye is None:
                        continue
                    try:
                        await uye.send(f"⏰ **{guild.name}** • **{ev['baslik']}** etkinliği yaklaşık **{int(kalan // 60) + 1} dakika** sonra başlıyor!\n{baglanti}")
                    except discord.HTTPException:
                        pass
                    await asyncio.sleep(0.5)
            if kalan <= 0 and not ev["basladi"]:
                ev["basladi"] = True
                kaydet()
                kanal = guild.get_channel(ev["kanal"])
                if kanal is not None:
                    etiket = " ".join(f"<@{u}>" for u in ev["kat"][:40])
                    try:
                        await kanal.send(f"🎉 **{ev['baslik']}** etkinliği **başladı!** {etiket}".strip(),
                                         allowed_mentions=discord.AllowedMentions(users=True))
                        await kanal.get_partial_message(int(mid)).edit(embed=etkinlik_embed(ev), view=None)
                    except discord.HTTPException:
                        pass
            if kalan < -172800:
                veri["etkinlik"].pop(mid, None)
                kaydet()

    async def etkinlik_buton(self, interaction, d):
        ev = veri["etkinlik"].get(str(interaction.message.id))
        if ev is None:
            return await interaction.response.send_message("❌ Bu etkinlik artık yok.", ephemeral=True)
        if ev.get("basladi"):
            return await interaction.response.send_message("🎉 Etkinlik zaten başladı.", ephemeral=True)
        uid = interaction.user.id
        if uid in ev[d]:
            ev[d].remove(uid)
        else:
            for k in ("kat", "belki", "yok"):
                if uid in ev[k]:
                    ev[k].remove(uid)
            ev[d].append(uid)
        kaydet()
        await interaction.response.edit_message(embed=etkinlik_embed(ev))

    # ------------------------------------------------------------------ vaka komutları
    @commands.command(name="vaka", usage="<no>")
    @commands.has_permissions(manage_messages=True)
    @commands.guild_only()
    async def vaka(self, ctx, no: int):
        """📁 Bir vakanın ayrıntısını gösterir"""
        v = next((x for x in ayar(ctx.guild.id)["vakalar"] if x["no"] == no), None)
        if v is None:
            return await ctx.send("❌ Böyle bir vaka yok.")
        await ctx.send(embed=vaka_embed(v), allowed_mentions=NO_PING)

    @commands.command(name="vakalar", usage="[@kişi]")
    @commands.has_permissions(manage_messages=True)
    @commands.guild_only()
    async def vakalar(self, ctx, uye: discord.User = None):
        """📚 Son vakaları listeler (kişi yazarsan sadece onunkiler)"""
        liste = ayar(ctx.guild.id)["vakalar"]
        if uye is not None:
            liste = [v for v in liste if v["hedef"] == uye.id]
        if not liste:
            return await ctx.send("📚 Kayıtlı vaka yok.")
        satirlar = [f"**#{v['no']}** {TUR.get(v['tur'], v['tur'])} • <@{v['hedef']}> • <t:{v['zaman']}:R> • {kisalt(v.get('sebep') or '—', 45)}"
                    for v in reversed(liste[-200:])]
        await sayfali(ctx, "📚 Vakalar" + (f" • {uye}" if uye else "") + f" ({len(liste)})", satirlar, 0x5865F2, 8)

    @commands.command(name="vakasil", usage="<no>")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def vakasil(self, ctx, no: int):
        """🗑️ Bir vakayı siler (yönetici)"""
        a = ayar(ctx.guild.id)
        v = next((x for x in a["vakalar"] if x["no"] == no), None)
        if v is None:
            return await ctx.send("❌ Böyle bir vaka yok.")
        a["vakalar"].remove(v)
        kaydet()
        await ctx.send(f"🗑️ Vaka **#{no}** silindi.")

    @commands.command(name="vakakanal", usage="[#kanal | kapat]")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def vakakanal(self, ctx, secim: str = None):
        """📁 Yeni vakaların otomatik düşeceği kanalı ayarla"""
        a = ayar(ctx.guild.id)
        if secim:
            if secim.lower() in ("kapat", "kapali", "kapalı"):
                a["vaka_kanal"] = None
            else:
                try:
                    kanal = await commands.TextChannelConverter().convert(ctx, secim)
                except commands.BadArgument:
                    return await ctx.send("❌ Kanalı bulamadım. Örnek: `td!vakakanal #mod-log`")
                a["vaka_kanal"] = kanal.id
            kaydet()
        await ctx.send(f"📁 **Vaka kanalı:** {('<#%d>' % a['vaka_kanal']) if a['vaka_kanal'] else 'kapalı (vakalar yine kaydedilir)'}")

    # ------------------------------------------------------------------ notlar
    @commands.command(name="notekle", aliases=["not"], usage="@kişi metin")
    @commands.has_permissions(manage_messages=True)
    @commands.guild_only()
    async def notekle(self, ctx, uye: discord.User, *, metin: str):
        """📝 Bir kişiye sadece yetkililerin görebileceği not ekler"""
        notlar = ayar(ctx.guild.id)["notlar"].setdefault(str(uye.id), [])
        if len(notlar) >= NOT_MAX:
            return await ctx.send(f"❌ Bir kişiye en fazla {NOT_MAX} not eklenebilir. `td!notsil` ile yer aç.")
        notlar.append({"y": ctx.author.id, "n": metin[:500], "t": int(time.time())})
        kaydet()
        await ctx.send(f"📝 **{uye}** için not eklendi (**#{len(notlar)}**).")

    @commands.command(name="notlar", usage="@kişi")
    @commands.has_permissions(manage_messages=True)
    @commands.guild_only()
    async def notlar(self, ctx, uye: discord.User):
        """📒 Bir kişinin yetkili notlarını gösterir"""
        notlar = ayar(ctx.guild.id)["notlar"].get(str(uye.id), [])
        if not notlar:
            return await ctx.send(f"📒 **{uye}** için not yok.")
        satirlar = [f"**{i}.** {n['n']}\n└ <@{n['y']}> • <t:{n['t']}:R>" for i, n in enumerate(notlar, 1)]
        await sayfali(ctx, f"📒 Notlar • {uye}", satirlar, 0xFEE75C, 5)

    @commands.command(name="notsil", usage="@kişi <no>")
    @commands.has_permissions(manage_messages=True)
    @commands.guild_only()
    async def notsil(self, ctx, uye: discord.User, no: int):
        """🗑️ Bir notu siler (notu yazan ya da Sunucuyu Yönet yetkisi olan)"""
        notlar = ayar(ctx.guild.id)["notlar"].get(str(uye.id), [])
        if not 1 <= no <= len(notlar):
            return await ctx.send(f"❌ 1 ile {len(notlar)} arasında bir numara yaz.")
        if notlar[no - 1]["y"] != ctx.author.id and not ctx.author.guild_permissions.manage_guild:
            return await ctx.send("❌ Bu notu sadece yazan kişi ya da **Sunucuyu Yönet** yetkisi olan silebilir.")
        notlar.pop(no - 1)
        kaydet()
        await ctx.send("🗑️ Not silindi.")

    # ------------------------------------------------------------------ geçici cezalar
    @commands.command(name="tempban", aliases=["gecicibane"], usage="@kişi <süre> [sebep]")
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    @commands.guild_only()
    async def tempban(self, ctx, uye: discord.Member, sure: str, *, sebep: str = "Belirtilmedi"):
        """⏱️ Geçici ban: süre dolunca bot banı kendisi kaldırır. Örnek: td!tempban @kişi 7g kural ihlali"""
        sn = sure_coz(sure)
        if not sn or sn < 60 or sn > 365 * 86400:
            return await ctx.send("❌ Süre `30dk`, `2sa`, `7g`, `1hf`, `1ay` gibi (en az 1 dk, en çok 1 yıl) yazılmalı.")
        if not self.hiyerarsi(ctx, uye):
            return await ctx.send("❌ Bu kişiyi banlayamazsın (rolü senden/benden yüksek ya da sunucu sahibi).")
        try:
            await uye.send(f"🔨 **{ctx.guild.name}** sunucusundan **{sure_yaz(sn)}** süreyle banlandın.\nSebep: {sebep}")
        except discord.HTTPException:
            pass
        self.atla[("ban", ctx.guild.id, uye.id)] = time.time()
        try:
            await ctx.guild.ban(uye, reason=f"{ctx.author}: {sebep} ({sure_yaz(sn)})")
        except discord.HTTPException:
            self.atla.pop(("ban", ctx.guild.id, uye.id), None)
            return await ctx.send("❌ Banlayamadım, botun yetkisini kontrol et.")
        veri["gecici_sayac"] += 1
        veri["gecici"].append({"id": veri["gecici_sayac"], "gid": ctx.guild.id, "uid": uye.id, "tur": "ban", "bitis": time.time() + sn})
        kaydet()
        v = await self.vaka_ac(ctx.guild, "tempban", uye.id, ctx.author.id, sebep, sn)
        await ctx.send(f"🔨 **{uye}** **{sure_yaz(sn)}** süreyle banlandı. Vaka **#{v['no']}**")

    @commands.command(name="temprol", aliases=["gecicirol"], usage="@kişi @rol <süre>")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    @commands.guild_only()
    async def temprol(self, ctx, uye: discord.Member, rol: discord.Role, sure: str):
        """🏷️ Geçici rol verir, süre dolunca kendisi alır. Örnek: td!temprol @kişi @VIP 7g"""
        sn = sure_coz(sure)
        if not sn or sn < 60 or sn > 365 * 86400:
            return await ctx.send("❌ Süre `30dk`, `2sa`, `7g`, `1hf`, `1ay` gibi (en az 1 dk, en çok 1 yıl) yazılmalı.")
        if rol.is_default() or rol.managed or rol >= ctx.guild.me.top_role \
                or (ctx.author.id != ctx.guild.owner_id and rol >= ctx.author.top_role):
            return await ctx.send("❌ Bu rolü veremem/veremezsin (rol benden ya da senden yüksek ya da özel bir rol).")
        try:
            await uye.add_roles(rol, reason=f"Geçici rol ({sure_yaz(sn)}): {ctx.author}")
        except discord.HTTPException:
            return await ctx.send("❌ Rolü veremedim, botun yetkisini kontrol et.")
        veri["gecici_sayac"] += 1
        veri["gecici"].append({"id": veri["gecici_sayac"], "gid": ctx.guild.id, "uid": uye.id, "tur": "rol", "rol": rol.id,
                               "bitis": time.time() + sn})
        kaydet()
        v = await self.vaka_ac(ctx.guild, "temprol", uye.id, ctx.author.id, f"Rol: {rol.name}", sn)
        await ctx.send(f"🏷️ {uye.mention} kişisine {rol.mention} rolü **{sure_yaz(sn)}** süreyle verildi. Vaka **#{v['no']}**",
                       allowed_mentions=NO_PING)

    @commands.command(name="geciciler")
    @commands.has_permissions(manage_messages=True)
    @commands.guild_only()
    async def geciciler(self, ctx):
        """⏳ Süresi dolmayı bekleyen geçici ban ve rolleri listeler"""
        liste = [g for g in veri["gecici"] if g["gid"] == ctx.guild.id]
        if not liste:
            return await ctx.send("⏳ Bekleyen geçici ceza/rol yok.")
        satirlar = [f"**#{g['id']}** {'🔨 ban' if g['tur'] == 'ban' else '🏷️ <@&%d>' % g['rol']} • <@{g['uid']}> • bitiş <t:{int(g['bitis'])}:R>"
                    for g in sorted(liste, key=lambda x: x["bitis"])]
        await sayfali(ctx, "⏳ Bekleyen geçici işlemler (hemen bitirmek: td!gecicibitir <no>)", satirlar, 0xFEE75C, 8)

    @commands.command(name="gecicibitir", usage="<no>")
    @commands.has_permissions(ban_members=True)
    @commands.guild_only()
    async def gecicibitir(self, ctx, no: int):
        """⏹️ Geçici banı/rolü hemen bitirir (ban kaldırılır / rol alınır)"""
        g = next((x for x in veri["gecici"] if x["id"] == no and x["gid"] == ctx.guild.id), None)
        if g is None:
            return await ctx.send("❌ Böyle bir geçici işlem yok. `td!geciciler` ile bak.")
        await self.gecici_bitir(g, ctx.author.id)
        await ctx.send(f"⏹️ Geçici işlem **#{no}** hemen bitirildi.")

    # ------------------------------------------------------------------ etkinlik komutları
    @commands.command(name="etkinlik", usage="<süre> <başlık> [| açıklama]")
    @commands.has_permissions(manage_messages=True)
    @commands.guild_only()
    async def etkinlik(self, ctx, sure: str, *, metin: str):
        """📅 Butonlu etkinlik kurar. Örnek: td!etkinlik 2sa Film Gecesi | Birlikte film izliyoruz"""
        sn = sure_coz(sure)
        if not sn or sn > 60 * 86400:
            return await ctx.send("❌ Süre `30dk`, `2sa`, `1g`, `1hf` gibi (en çok 60 gün) olmalı. Örnek: `td!etkinlik 2sa Film Gecesi | Birlikte film izliyoruz`")
        baslik, _, aciklama = metin.partition("|")
        baslik = baslik.strip()
        if not baslik:
            return await ctx.send("❌ Etkinlik başlığı boş olamaz.")
        ev = {"gid": ctx.guild.id, "kanal": ctx.channel.id, "baslik": baslik[:100], "aciklama": aciklama.strip()[:1000],
              "bitis": int(time.time() + sn), "sahip": ctx.author.id, "sahip_ad": ctx.author.display_name,
              "kat": [], "belki": [], "yok": [], "hatirlatma": False, "basladi": False}
        msg = await ctx.send(embed=etkinlik_embed(ev), view=etkinlik_gorunumu())
        veri["etkinlik"][str(msg.id)] = ev
        kaydet()

    @commands.command(name="etkinlikler")
    @commands.guild_only()
    async def etkinlikler(self, ctx):
        """📅 Yaklaşan etkinlikleri listeler"""
        liste = [(m, e) for m, e in veri["etkinlik"].items() if e["gid"] == ctx.guild.id and not e["basladi"]]
        if not liste:
            return await ctx.send("📅 Yaklaşan etkinlik yok.")
        satirlar = [f"**{e['baslik']}** • <t:{e['bitis']}:R> • ✅ {len(e['kat'])} • [git](https://discord.com/channels/{e['gid']}/{e['kanal']}/{m}) • `{m}`"
                    for m, e in sorted(liste, key=lambda x: x[1]["bitis"])]
        await sayfali(ctx, "📅 Yaklaşan etkinlikler", satirlar, 0x5865F2, 6)

    @commands.command(name="etkinlikiptal", usage="<etkinlik no>")
    @commands.has_permissions(manage_messages=True)
    @commands.guild_only()
    async def etkinlikiptal(self, ctx, no: str):
        """🗑️ Etkinliği iptal eder (numarayı td!etkinlikler gösterir)"""
        ev = veri["etkinlik"].get(no)
        if ev is None or ev["gid"] != ctx.guild.id:
            return await ctx.send("❌ Böyle bir etkinlik yok. `td!etkinlikler` ile bak.")
        veri["etkinlik"].pop(no, None)
        kaydet()
        kanal = ctx.guild.get_channel(ev["kanal"])
        if kanal is not None:
            try:
                await kanal.get_partial_message(int(no)).delete()
            except discord.HTTPException:
                pass
        await ctx.send(f"🗑️ **{ev['baslik']}** etkinliği iptal edildi.")

    # ------------------------------------------------------------------ boost / hayalet ayarı
    @commands.command(name="boostmesaj", usage="[#kanal | kapat]")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def boostmesaj(self, ctx, secim: str = None):
        """💎 Biri sunucuyu boostlayınca teşekkür mesajı atılacak kanalı ayarla"""
        b = ayar(ctx.guild.id)["boost"]
        if secim:
            if secim.lower() in ("kapat", "kapali", "kapalı"):
                b["kanal"] = None
            else:
                try:
                    b["kanal"] = (await commands.TextChannelConverter().convert(ctx, secim)).id
                except commands.BadArgument:
                    return await ctx.send("❌ Kanalı bulamadım. Örnek: `td!boostmesaj #genel`")
            kaydet()
        await ctx.send(f"💎 **Boost teşekkürü:** {('<#%d>' % b['kanal']) if b['kanal'] else 'kapalı'}\n"
                       "Metni değiştirmek için `td!boostmetin <yazı>` ({uye}, {sunucu}, {sayi} kullanabilirsin)")

    @commands.command(name="boostmetin", usage="<yazı | sifirla>")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def boostmetin(self, ctx, *, metin: str):
        """💎 Boost teşekkür metnini değiştirir ({uye}, {sunucu}, {sayi})"""
        b = ayar(ctx.guild.id)["boost"]
        b["metin"] = None if metin.lower() in ("sifirla", "sıfırla") else metin[:1500]
        kaydet()
        await ctx.send("💎 Boost metni " + ("varsayılana döndü." if b["metin"] is None else "güncellendi."))

    @commands.command(name="hayalet", usage="[#kanal | kapat]")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def hayalet(self, ctx, secim: str = None):
        """👻 Etiketleyip mesajı silenleri (hayalet ping) bu kanala bildirir"""
        h = ayar(ctx.guild.id)["hayalet"]
        if secim:
            if secim.lower() in ("kapat", "kapali", "kapalı"):
                h["kanal"] = None
            else:
                try:
                    h["kanal"] = (await commands.TextChannelConverter().convert(ctx, secim)).id
                except commands.BadArgument:
                    return await ctx.send("❌ Kanalı bulamadım. Örnek: `td!hayalet #mod-log`")
            kaydet()
        await ctx.send(f"👻 **Hayalet ping logu:** {('<#%d>' % h['kanal']) if h['kanal'] else 'kapalı'}")

    # ------------------------------------------------------------------ araçlar
    @commands.command(name="renk", aliases=["color"], usage="<#hex>")
    async def renk(self, ctx, hex_kod: str):
        """🎨 Bir renk kodunu gösterir (HEX, RGB, sayısal). Örnek: td!renk #ff8800"""
        m = re.fullmatch(r"#?([0-9a-fA-F]{6})", hex_kod.strip())
        if not m:
            return await ctx.send("❌ 6 haneli bir HEX kodu yaz. Örnek: `td!renk #ff8800`")
        n = int(m.group(1), 16)
        e = discord.Embed(title=f"🎨 #{m.group(1).upper()}", color=n)
        e.add_field(name="RGB", value=f"{(n >> 16) & 255}, {(n >> 8) & 255}, {n & 255}", inline=True)
        e.add_field(name="Sayısal", value=str(n), inline=True)
        await ctx.send(embed=e)

    @commands.command(name="rollistesi", aliases=["roller"])
    @commands.guild_only()
    async def rollistesi(self, ctx):
        """🏷️ Sunucudaki rolleri üye sayılarıyla listeler"""
        roller = [r for r in reversed(ctx.guild.roles) if not r.is_default()]
        satirlar = [f"{r.mention} • {len(r.members)}" for r in roller]
        await sayfali(ctx, f"🏷️ Roller ({len(roller)})", satirlar, 0x5865F2, 20)

YARDIM = {
    "🛡️ Vaka & Geçici Ceza (v4.2)": [
        "Ban / unban / atma / susturma **otomatik vaka numarası** alır (kim yaptıysa), denetim kaydından yetkili ve sebep okunur",
        "`vaka <no>`  •  `vakalar [@kişi]`  •  `vakasil <no>`  •  `vakakanal [#kanal|kapat]` Vaka kayıtları (yetkili)",
        "`notekle @kişi metin`  •  `notlar @kişi`  •  `notsil @kişi <no>` Sadece yetkililerin gördüğü notlar",
        "`tempban @kişi <süre> [sebep]`  •  `temprol @kişi @rol <süre>` Süre dolunca bot kendisi geri alır (30dk, 2sa, 7g, 1hf, 1ay)",
        "`geciciler`  •  `gecicibitir <no>` Bekleyen geçici işlemler",
    ],
    "📅 Etkinlik (v4.2)": [
        "`etkinlik <süre> <başlık> [| açıklama]` Butonlu katılım listesi, başlamadan 15 dk önce DM, başlayınca etiket",
        "`etkinlikler`  •  `etkinlikiptal <no>`",
    ],
    "💎 Boost & Hayalet Ping (v4.2)": [
        "`boostmesaj [#kanal|kapat]`  •  `boostmetin <yazı>` Boost teşekkürü ({uye}, {sunucu}, {sayi})",
        "`hayalet [#kanal|kapat]` Etiketleyip silenleri yakalar",
    ],
    "🧰 Araçlar (v4.2)": [
        "`renk <#hex>` Renk kodu önizleme  •  `rollistesi` Roller ve üye sayıları",
    ],
}


async def kur(bot, g):
    yukle()
    bot.add_dynamic_items(EtkinlikButon)
    await bot.add_cog(V34(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek.update(YARDIM)
