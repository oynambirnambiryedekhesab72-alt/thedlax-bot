# -*- coding: utf-8 -*-
"""
THEDLAX BOT v4.3 - Butonlu arayüz + güvenlik katmanı + PREMIUM (Beta) geçişi

  🧹 td!temizle        : butonlu menü (10/25/50/100, ✏️ özel sayı kutusu, kişi/bot/link/dosya filtresi) -> ◀ ▶ önizleme -> ✅ onay
  ◀ ▶ Sayfalayıcı      : sadece komutu yazan kişi kullanır, 🔢 sayfaya git kutusu, süre dolunca butonlar kapanır
  🔊 Ses giriş/çıkış DM : v29'daki sistem güçlendirildi (çıkış DM bekleme süresi, DM sırası + hız sınırı, DM kapalıysa 24 sa atla); butonlu panelden aç/kapa
  💎 PREMIUM (Beta)    : eski VIP kanalları/kişisel rolleri otomatik silinir, VIP rolü PREMIUM (Beta) olur, üyelikler korunur
  ⚙️ Merkezi ayarlar   : td!ayarpanel (butonlu), yeni sunucular varsayılan ayarları otomatik alır
  🛡️ Güvenlik          : komut/buton hız sınırı, kilitli menüler, girdi doğrulama, sır temizleme

Veri: veri_v35.json (otomatik yedeğe girer)
"""
import os
import re
import sys
import json
import time
import asyncio
import datetime
import traceback
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

DOSYA = "veri_v35.json"
NO_PING = discord.AllowedMentions.none()
G = {}
PREMIUM_ROL_ADI = "💎 PREMIUM (Beta)"
TEMIZLE_MAX = 500
LINK_RE = re.compile(r"https?://|discord\.gg/", re.I)
VARSAYILAN_SUNUCU = {"ses_dm": True}   # yeni sunucular bunu otomatik alır (merkezi varsayılan)
AYAR_ADLARI = {"ses_dm": "Ses çıkış DM'i"}

veri = {"varsayilan": dict(VARSAYILAN_SUNUCU), "sunucu": {}, "gecis": {"vip_premium": {}}}


# ======================================================================
# Kalıcı / merkezi yapılandırma
# ======================================================================
def yukle():
    if os.path.exists(DOSYA):
        try:
            with open(DOSYA, encoding="utf-8") as f:
                veri.update(json.load(f))
        except (OSError, ValueError) as e:
            print(f"v35 verisi okunamadı: {gizle(repr(e))}")
    veri.setdefault("varsayilan", dict(VARSAYILAN_SUNUCU))
    for k, v in VARSAYILAN_SUNUCU.items():
        veri["varsayilan"].setdefault(k, v)
    veri.setdefault("sunucu", {})
    veri.setdefault("gecis", {}).setdefault("vip_premium", {})


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
    except OSError as e:
        print(f"v35 verisi kaydedilemedi: {gizle(repr(e))}")


def ses_dm_durum(gid):
    """Ses DM sistemi v29'da; buradan sadece okunur/değiştirilir."""
    v29 = sys.modules.get("v29")
    if v29 is None:
        return None
    return bool(v29.veri["sesdm"].get(str(gid), {}).get("aktif"))


def ses_dm_ayarla(guild, acik, bot=None):
    v29 = sys.modules.get("v29")
    if v29 is None:
        return False
    a = v29.veri["sesdm"].setdefault(str(guild.id), {"aktif": False, "mesaj": ""})
    a["aktif"] = bool(acik)
    v29.kaydet()
    cog = bot.get_cog("V29Cog") if bot is not None else None
    if acik and cog is not None:
        cog.sese_tohumla(guild)                              # şu an seste olanların süresi buradan sayılsın
    return True


def ayar(gid):
    """Sunucu ayarı: eksik anahtarlar merkezi varsayılandan otomatik dolar (elle kurmaya gerek yok)."""
    d = veri["sunucu"].setdefault(str(gid), {})
    for k, v in veri["varsayilan"].items():
        d.setdefault(k, v)
    return d


# ======================================================================
# Güvenlik yardımcıları
# ======================================================================
def gizle(metin):
    """Hata/log metninden token ve API anahtarlarını siler."""
    metin = str(metin)
    for ad in ("DISCORD_TOKEN", "GEMINI_KEY", "YT_PROXY", "YT_COOKIES"):
        deger = os.getenv(ad, "").strip()
        if len(deger) >= 6:
            metin = metin.replace(deger, f"<{ad}>")
    metin = re.sub(r"(?i)(key|token|api_key|apikey|password|secret)=([^&\s'\"]+)", r"\1=<gizli>", metin)
    metin = re.sub(r"[A-Za-z0-9_\-]{24}\.[A-Za-z0-9_\-]{6}\.[A-Za-z0-9_\-]{27,}", "<discord-token>", metin)
    return metin


def sayi_al(metin, alt, ust):
    """Sadece rakamlardan oluşan, alt-üst sınır içindeki sayıyı döndürür; aksi halde None."""
    metin = (metin or "").strip()
    if not re.fullmatch(r"\d{1,6}", metin):
        return None
    n = int(metin)
    return n if alt <= n <= ust else None


def temiz_metin(metin, n=70):
    """Önizlemede gösterilecek metni etiket/biçim kaçışlarından arındırır."""
    metin = (metin or "").replace("\n", " ")
    return discord.utils.escape_markdown(discord.utils.escape_mentions(metin))[:n]


class Sinirlayici:
    """Kayan pencere hız sınırı: `sure` saniyede en fazla `adet` işlem."""

    def __init__(self, adet, sure):
        self.adet, self.sure, self.k = adet, sure, {}

    def dene(self, anahtar):
        simdi = time.monotonic()
        liste = [t for t in self.k.get(anahtar, []) if simdi - t < self.sure]
        if len(liste) >= self.adet:
            self.k[anahtar] = liste
            return False
        liste.append(simdi)
        self.k[anahtar] = liste
        return True

    def bakim(self):
        simdi = time.monotonic()
        for a in list(self.k):
            self.k[a] = [t for t in self.k[a] if simdi - t < self.sure]
            if not self.k[a]:
                del self.k[a]


KOMUT_LIMIT = Sinirlayici(6, 10)        # kişi başı 10 sn'de 6 komut
BUTON_LIMIT = Sinirlayici(8, 10)        # kişi başı 10 sn'de 8 buton
UYARI_LIMIT = Sinirlayici(1, 10)        # "yavaş" uyarısı da spam olmasın
TEMIZLE_LIMIT = Sinirlayici(1, 5)       # kişi başı 5 sn'de 1 silme işlemi
ISLEM_KILIT = set()                     # aynı kanalda aynı anda tek temizleme


async def global_hiz(ctx):
    """Tüm komutlar için flood koruması (bot sahibi muaf). Aşılınca komut sessizce reddedilir."""
    try:
        if await ctx.bot.is_owner(ctx.author):
            return True
    except Exception:
        pass
    if KOMUT_LIMIT.dene(ctx.author.id):
        return True
    if UYARI_LIMIT.dene(("uyari", ctx.author.id)):
        try:
            await ctx.send("⏳ Çok hızlı komut yazıyorsun, birkaç saniye bekle.", delete_after=5)
        except discord.HTTPException:
            pass
    raise commands.CheckFailure("hız sınırı")


MODERASYON_UYE = {"ban", "kick", "timeout", "untimeout", "warn", "clearwarns", "nick", "rolver", "rolal", "tempban", "temprol", "notekle"}
KENDINE_YASAK = {"ban", "kick", "timeout", "tempban"}
DOKUNULMAZ_KOMUT = {"ban", "kick", "timeout", "warn", "tempban", "temprol", "rolal", "nick"}     # bot sahibine uygulanamayan cezalar
MODERASYON_ROL = {"rolver", "rolal", "toplurolver", "temprol"}


async def hiyerarsi_muhafizi(ctx):
    """Eski komutlar dahil TÜM moderasyon komutlarında rol hiyerarşisini zorlar (komut parametreleri çözüldükten sonra çalışır)."""
    try:
        kmt = ctx.command
        if kmt is None or ctx.guild is None:
            return
        ad = kmt.qualified_name
        if ad not in MODERASYON_UYE and ad not in MODERASYON_ROL:
            return
        g, yazar, ben = ctx.guild, ctx.author, ctx.guild.me
        sahip = yazar.id == g.owner_id
        v29m = sys.modules.get("v29")
        sahipler = getattr(v29m, "SAHIPLER", set()) if v29m else set()
        for d in [*ctx.args, *ctx.kwargs.values()]:
            sorun = None
            if isinstance(d, (discord.Member, discord.User)) and ad in DOKUNULMAZ_KOMUT and d.id in sahipler and d.id != yazar.id:
                sorun = "🛡️ Bu kişiye elleyemem: bot sahibi dokunulmazdır."
                if v29m is not None:
                    asyncio.ensure_future(v29m.sahip_haber(ctx.bot, g, d.id, yazar, f"sana **{ad}** komutunu denedi", "✅ Engellendi, işlem uygulanmadı."))
            elif isinstance(d, discord.Member) and ad in MODERASYON_UYE:
                if d.id == ben.id:
                    sorun = "❌ Bu işlemi bana uygulayamazsın."
                elif d.id == yazar.id:
                    if ad in KENDINE_YASAK:
                        sorun = "❌ Bunu kendine uygulayamazsın."
                elif d.id == g.owner_id:
                    sorun = "❌ Sunucu sahibine bu işlem uygulanamaz."
                elif not sahip and d.top_role >= yazar.top_role:
                    sorun = "❌ Rolü senden yüksek ya da eşit birine bu işlemi uygulayamazsın."
                elif d.top_role >= ben.top_role:
                    sorun = "❌ Bu kişinin rolü benimkinden yüksek ya da eşit, işlemi yapamam."
            elif isinstance(d, discord.Role) and ad in MODERASYON_ROL:
                if d.is_default() or d.managed:
                    sorun = "❌ Bu rol (everyone ya da bot/entegrasyon rolü) verilip alınamaz."
                elif not sahip and d >= yazar.top_role:
                    sorun = "❌ Bu rol senin en yüksek rolünden yüksek ya da eşit, yönetemezsin."
                elif d >= ben.top_role:
                    sorun = "❌ Bu rol benim en yüksek rolümden yüksek ya da eşit, yönetemem."
            if sorun:
                await ctx.send(sorun)
                raise commands.CheckFailure("hiyerarşi")
    except commands.CheckFailure:
        raise
    except Exception as e:
        print(f"hiyerarşi koruması hatası: {gizle(repr(e))}")


class KilitliView(discord.ui.View):
    """Sadece menüyü açan kişinin kullanabildiği, hız sınırlı, süre dolunca kapanan view."""

    def __init__(self, yazar_id, sure=180):
        super().__init__(timeout=sure)
        self.yazar_id = yazar_id
        self.mesaj = None

    async def interaction_check(self, interaction):
        if interaction.user.id != self.yazar_id:
            await interaction.response.send_message("❌ Bu menüyü sadece komutu yazan kişi kullanabilir.", ephemeral=True)
            return False
        if not BUTON_LIMIT.dene(interaction.user.id):
            await interaction.response.send_message("⏳ Çok hızlı basıyorsun, birkaç saniye bekle.", ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        for c in self.children:
            c.disabled = True
        if self.mesaj is not None:
            try:
                await self.mesaj.edit(view=self)
            except discord.HTTPException:
                pass

    async def on_error(self, interaction, error, item):
        print(f"v35 view hatası: {gizle(repr(error))}")
        try:
            if interaction.response.is_done():
                await interaction.followup.send("❌ Bir hata oldu, tekrar dene.", ephemeral=True)
            else:
                await interaction.response.send_message("❌ Bir hata oldu, tekrar dene.", ephemeral=True)
        except discord.HTTPException:
            pass


# ======================================================================
# ◀ ▶ Sayfalayıcı
# ======================================================================
class SayfaGitModal(discord.ui.Modal):
    def __init__(self, gorunum):
        super().__init__(title="🔢 Sayfaya git", timeout=120)
        self.g = gorunum
        self.kutu = discord.ui.TextInput(label=f"Sayfa numarası (1-{len(gorunum.sayfalar)})", max_length=5, required=True)
        self.add_item(self.kutu)

    async def on_submit(self, interaction):
        n = sayi_al(self.kutu.value, 1, len(self.g.sayfalar))
        if n is None:
            return await interaction.response.send_message(f"❌ 1 ile {len(self.g.sayfalar)} arasında bir sayı yaz.", ephemeral=True)
        self.g.i = n - 1
        await interaction.response.edit_message(embed=self.g.embed(), view=self.g)

    async def on_error(self, interaction, error):
        print(f"v35 modal hatası: {gizle(repr(error))}")


class Sayfalayici(KilitliView):
    def __init__(self, yazar_id, sayfalar, sure=180):
        super().__init__(yazar_id, sure)
        self.sayfalar, self.i = sayfalar, 0

    def embed(self):
        e = self.sayfalar[self.i].copy()
        e.set_footer(text=f"Sayfa {self.i + 1}/{len(self.sayfalar)}")
        return e

    async def degistir(self, interaction, yeni):
        self.i = yeni % len(self.sayfalar)
        await interaction.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(emoji="◀️", style=discord.ButtonStyle.secondary, row=0)
    async def geri(self, interaction, button):
        await self.degistir(interaction, self.i - 1)

    @discord.ui.button(emoji="▶️", style=discord.ButtonStyle.secondary, row=0)
    async def ileri(self, interaction, button):
        await self.degistir(interaction, self.i + 1)

    @discord.ui.button(label="Git", emoji="🔢", style=discord.ButtonStyle.secondary, row=0)
    async def git(self, interaction, button):
        await interaction.response.send_modal(SayfaGitModal(self))

    @discord.ui.button(emoji="✖️", style=discord.ButtonStyle.danger, row=0)
    async def kapat(self, interaction, button):
        for c in self.children:
            c.disabled = True
        self.stop()
        await interaction.response.edit_message(embed=self.embed(), view=self)


def sayfalara_bol(baslik, satirlar, boy=10, renk=0x5865F2):
    sayfalar = []
    for i in range(0, max(len(satirlar), 1), boy):
        sayfalar.append(discord.Embed(title=baslik, description="\n".join(satirlar[i:i + boy]) or "Kayıt yok", color=renk))
    return sayfalar


async def sayfali_gonder(ctx, baslik, satirlar, renk=0x5865F2, boy=10):
    """Satırları ◀ ▶ butonlu sayfalar halinde gönderir (tek sayfaysa butonsuz)."""
    sayfalar = sayfalara_bol(baslik, satirlar, boy, renk)
    if len(sayfalar) == 1:
        return await ctx.send(embed=sayfalar[0], allowed_mentions=NO_PING)
    v = Sayfalayici(ctx.author.id, sayfalar)
    v.mesaj = await ctx.send(embed=v.embed(), view=v, allowed_mentions=NO_PING)


# ======================================================================
# 🧹 Temizleme menüsü
# ======================================================================
class TemizleOturum:
    def __init__(self, kanal, yazar, komut_mesaj_id=None):
        self.kanal, self.yazar, self.komut_mesaj_id = kanal, yazar, komut_mesaj_id
        self.adet = None
        self.hedef = None
        self.botlar = self.link = self.dosya = False
        self.bulunan = []
        self.menu_mesaj_id = None

    def filtre_yazi(self):
        f = []
        if self.hedef:
            f.append(f"👤 <@{self.hedef}>")
        if self.botlar:
            f.append("🤖 sadece botlar")
        if self.link:
            f.append("🔗 sadece linkliler")
        if self.dosya:
            f.append("📎 sadece dosyalılar")
        return ", ".join(f) or "yok (hepsi)"


def temizle_izin(kanal, uye, bot_uye):
    """Kullanıcı VE bot için yetki kontrolü. Sorun varsa hata metni döndürür."""
    p = kanal.permissions_for(uye)
    if not (p.view_channel and p.manage_messages and p.read_message_history):
        return "❌ Bu kanalda **Mesajları Yönet** yetkin yok."
    b = kanal.permissions_for(bot_uye)
    if not (b.view_channel and b.manage_messages and b.read_message_history):
        return "❌ Benim bu kanalda **Mesajları Yönet** ve **Mesaj Geçmişini Gör** yetkim yok."
    return None


def temizle_hiyerarsi(guild, yazar, hedef_id):
    """Belirli bir kişinin mesajlarını silerken rol hiyerarşisi: kendinden yüksek/eşit kişiyi hedefleyemezsin."""
    if not hedef_id or yazar.id == guild.owner_id or hedef_id == yazar.id:
        return None
    if hedef_id == guild.owner_id:
        return "❌ Sunucu sahibinin mesajlarını bu menüyle silemezsin."
    uye = guild.get_member(hedef_id)
    if uye is not None and uye.top_role >= yazar.top_role:
        return "❌ Rolü senden yüksek ya da eşit birinin mesajlarını bu menüyle silemezsin."
    return None


async def temizle_tara(o):
    kesim = discord.utils.utcnow() - datetime.timedelta(days=13, hours=23)       # Discord toplu silme 14 gün sınırı
    bulunan = []
    async for m in o.kanal.history(limit=1000):
        if m.created_at < kesim:
            break
        if m.pinned or m.id in (o.menu_mesaj_id, o.komut_mesaj_id):
            continue
        if o.hedef and m.author.id != o.hedef:
            continue
        if o.botlar and not m.author.bot:
            continue
        if o.link and not LINK_RE.search(m.content or ""):
            continue
        if o.dosya and not m.attachments:
            continue
        bulunan.append(m)
        if len(bulunan) >= o.adet:
            break
    return bulunan


def temizle_log(guild, yazar, kanal, sayi, filtre):
    try:
        v26 = sys.modules.get("v26")
        if v26 is not None:
            return v26.log26(guild, "mod", "🧹 Mesajlar silindi", f"{yazar.mention} • {kanal.mention} • **{sayi}** mesaj • filtre: {filtre}", 0xFEE75C)
    except Exception:
        pass
    return None


class TemizleSayiModal(discord.ui.Modal):
    def __init__(self, menu):
        super().__init__(title="🧹 Kaç mesaj silinsin?", timeout=180)
        self.menu = menu
        self.kutu = discord.ui.TextInput(label=f"Mesaj sayısı (1-{TEMIZLE_MAX})", max_length=4, required=True, placeholder="Örnek: 35")
        self.add_item(self.kutu)

    async def on_submit(self, interaction):
        n = sayi_al(self.kutu.value, 1, TEMIZLE_MAX)
        if n is None:
            return await interaction.response.send_message(f"❌ 1 ile {TEMIZLE_MAX} arasında, sadece rakamlardan oluşan bir sayı yaz.", ephemeral=True)
        self.menu.o.adet = n
        await self.menu.onizle(interaction)

    async def on_error(self, interaction, error):
        print(f"v35 modal hatası: {gizle(repr(error))}")


class TemizleKisiModal(discord.ui.Modal):
    def __init__(self, menu):
        super().__init__(title="👤 Kimin mesajları?", timeout=180)
        self.menu = menu
        self.kutu = discord.ui.TextInput(label="Kullanıcı ID'si ya da @etiketi (boş = kaldır)", max_length=40, required=False)
        self.add_item(self.kutu)

    async def on_submit(self, interaction):
        ham = (self.kutu.value or "").strip()
        if not ham:
            self.menu.o.hedef = None
        else:
            m = re.fullmatch(r"<@!?(\d{15,20})>|(\d{15,20})", ham)
            if not m:
                return await interaction.response.send_message("❌ Geçerli bir kullanıcı ID'si ya da @etiketi yaz.", ephemeral=True)
            hedef = int(m.group(1) or m.group(2))
            hata = temizle_hiyerarsi(interaction.guild, interaction.user, hedef)
            if hata:
                return await interaction.response.send_message(hata, ephemeral=True)
            self.menu.o.hedef = hedef
        self.menu.stil_guncelle()
        await interaction.response.edit_message(embed=self.menu.embed(), view=self.menu)

    async def on_error(self, interaction, error):
        print(f"v35 modal hatası: {gizle(repr(error))}")


class TemizleMenu(KilitliView):
    def __init__(self, oturum):
        super().__init__(oturum.yazar.id, 240)
        self.o = oturum
        for n in (10, 25, 50, 100):
            b = discord.ui.Button(label=str(n), style=discord.ButtonStyle.primary, row=0)
            b.callback = self.sayi_cb(n)
            self.add_item(b)
        ozel = discord.ui.Button(label="Özel sayı", emoji="✏️", style=discord.ButtonStyle.primary, row=0)
        ozel.callback = self.ozel_cb
        self.add_item(ozel)
        self.btn = {}
        for anahtar, etiket, emoji in (("kisi", "Kişi", "👤"), ("botlar", "Botlar", "🤖"), ("link", "Linkli", "🔗"), ("dosya", "Dosyalı", "📎")):
            b = discord.ui.Button(label=etiket, emoji=emoji, style=discord.ButtonStyle.secondary, row=1)
            b.callback = self.filtre_cb(anahtar)
            self.btn[anahtar] = b
            self.add_item(b)
        onizle = discord.ui.Button(label="Önizle", emoji="🔍", style=discord.ButtonStyle.success, row=2)
        onizle.callback = self.onizle_cb
        self.add_item(onizle)
        iptal = discord.ui.Button(label="İptal", emoji="✖️", style=discord.ButtonStyle.danger, row=2)
        iptal.callback = self.iptal_cb
        self.add_item(iptal)
        self.stil_guncelle()

    def stil_guncelle(self):
        ac, kapali = discord.ButtonStyle.success, discord.ButtonStyle.secondary
        self.btn["kisi"].style = ac if self.o.hedef else kapali
        self.btn["botlar"].style = ac if self.o.botlar else kapali
        self.btn["link"].style = ac if self.o.link else kapali
        self.btn["dosya"].style = ac if self.o.dosya else kapali

    def embed(self):
        e = discord.Embed(title="🧹 Mesaj Temizleme", color=0xFEE75C,
                          description="1️⃣ Bir sayı seç (ya da **✏️ Özel sayı** ile yaz)\n2️⃣ İstersen filtre aç (👤 🤖 🔗 📎)\n"
                                      "3️⃣ **🔍 Önizle** ile silinecekleri ◀ ▶ ile gez, sonra **✅ onayla**")
        e.add_field(name="Seçili sayı", value=str(self.o.adet) if self.o.adet else "—", inline=True)
        e.add_field(name="Filtre", value=self.o.filtre_yazi(), inline=True)
        e.set_footer(text=f"En fazla {TEMIZLE_MAX} mesaj • Sabitlenmişler ve 14 günden eski mesajlar silinmez")
        return e

    def sayi_cb(self, n):
        async def cb(interaction):
            self.o.adet = n
            await self.onizle(interaction)
        return cb

    async def ozel_cb(self, interaction):
        await interaction.response.send_modal(TemizleSayiModal(self))

    def filtre_cb(self, anahtar):
        async def cb(interaction):
            if anahtar == "kisi":
                return await interaction.response.send_modal(TemizleKisiModal(self))
            setattr(self.o, anahtar, not getattr(self.o, anahtar))
            self.stil_guncelle()
            await interaction.response.edit_message(embed=self.embed(), view=self)
        return cb

    async def onizle_cb(self, interaction):
        if not self.o.adet:
            return await interaction.response.send_message("❌ Önce bir sayı seç.", ephemeral=True)
        await self.onizle(interaction)

    async def iptal_cb(self, interaction):
        self.stop()
        await interaction.response.edit_message(content="🧹 Temizleme iptal edildi.", embed=None, view=None)

    async def onizle(self, interaction):
        guild = interaction.guild
        uye = guild.get_member(interaction.user.id) or interaction.user
        hata = temizle_izin(self.o.kanal, uye, guild.me) or temizle_hiyerarsi(guild, uye, self.o.hedef)
        if hata:
            return await interaction.response.send_message(hata, ephemeral=True)
        await interaction.response.defer()
        try:
            self.o.bulunan = await temizle_tara(self.o)
        except discord.HTTPException:
            return await interaction.followup.send("❌ Mesajlar okunamadı, tekrar dene.", ephemeral=True)
        if not self.o.bulunan:
            return await interaction.followup.send("🔍 Bu ayarlarla silinecek mesaj bulunamadı (sabitlenmiş ve 14 günden eski mesajlar sayılmaz).", ephemeral=True)
        v = TemizleOnizleme(self.o, self)
        v.mesaj = self.mesaj
        self.stop()
        await interaction.edit_original_response(embed=v.embed(), view=v)


class TemizleOnizleme(Sayfalayici):
    def __init__(self, oturum, menu):
        satirlar = [f"**{i}.** {temiz_metin(m.author.display_name, 20)} • <t:{int(m.created_at.timestamp())}:R> • "
                    f"{temiz_metin(m.content or ('[embed]' if m.embeds else '[dosya]' if m.attachments else '[boş]'))}"
                    for i, m in enumerate(oturum.bulunan, 1)]
        sayfalar = sayfalara_bol(f"🔍 Silinecek {len(oturum.bulunan)} mesaj", satirlar, 8, 0xED4245)
        super().__init__(oturum.yazar.id, sayfalar, 240)
        self.o, self.menu = oturum, menu

    def embed(self):
        e = super().embed()
        e.set_footer(text=f"Sayfa {self.i + 1}/{len(self.sayfalar)} • Filtre: {self.o.filtre_yazi()} • ✅ ile silmeyi onayla")
        return e

    @discord.ui.button(label="Onayla ve sil", emoji="✅", style=discord.ButtonStyle.success, row=1)
    async def onayla(self, interaction, button):
        o, guild = self.o, interaction.guild
        uye = guild.get_member(interaction.user.id) or interaction.user
        hata = temizle_izin(o.kanal, uye, guild.me) or temizle_hiyerarsi(guild, uye, o.hedef)
        if hata:
            return await interaction.response.send_message(hata, ephemeral=True)
        if not TEMIZLE_LIMIT.dene(interaction.user.id):
            return await interaction.response.send_message("⏳ Çok sık silme işlemi yapıyorsun, birkaç saniye bekle.", ephemeral=True)
        if o.kanal.id in ISLEM_KILIT:
            return await interaction.response.send_message("⏳ Bu kanalda zaten bir temizleme sürüyor.", ephemeral=True)
        ISLEM_KILIT.add(o.kanal.id)
        sayi = 0
        try:
            await interaction.response.defer()
            self.stop()
            await interaction.edit_original_response(content="⏳ Siliniyor...", embed=None, view=None)
            kesim = discord.utils.utcnow() - datetime.timedelta(days=13, hours=23)
            silinecek = [m for m in o.bulunan if m.created_at >= kesim]
            for i in range(0, len(silinecek), 100):
                parca = silinecek[i:i + 100]
                try:
                    if len(parca) == 1:
                        await parca[0].delete()
                    else:
                        await o.kanal.delete_messages(parca)
                    sayi += len(parca)
                except discord.NotFound:
                    for m in parca:                                 # bazıları zaten silinmiş: tek tek dene
                        try:
                            await m.delete()
                            sayi += 1
                        except discord.HTTPException:
                            pass
                except discord.Forbidden:
                    break
                except discord.HTTPException:
                    break
                await asyncio.sleep(1)
        finally:
            ISLEM_KILIT.discard(o.kanal.id)
        await interaction.edit_original_response(content=f"🧹 **{sayi}** mesaj silindi.", embed=None, view=None)
        coro = temizle_log(guild, interaction.user, o.kanal, sayi, o.filtre_yazi())
        if coro is not None:
            try:
                await coro
            except Exception:
                pass
        if o.komut_mesaj_id:
            try:
                await o.kanal.get_partial_message(o.komut_mesaj_id).delete()
            except discord.HTTPException:
                pass
        await asyncio.sleep(8)
        try:
            await interaction.delete_original_response()
        except discord.HTTPException:
            pass

    @discord.ui.button(label="Menüye dön", emoji="↩️", style=discord.ButtonStyle.secondary, row=1)
    async def menuye(self, interaction, button):
        yeni = TemizleMenu(self.o)
        yeni.mesaj = self.mesaj
        self.stop()
        await interaction.response.edit_message(embed=yeni.embed(), view=yeni)


# ======================================================================
# Butonlar: ses DM kapatma + PREMIUM paneli
# ======================================================================
class PremiumButon(discord.ui.DynamicItem[discord.ui.Button], template=r"td35:pr:(?P<i>durum|avantaj|gunluk|aylik|satin)"):
    ETIKET = {"durum": ("Durumum", "🔍", discord.ButtonStyle.primary),
              "avantaj": ("Avantajlar", "✨", discord.ButtonStyle.secondary),
              "gunluk": ("Günlük bonus", "🎁", discord.ButtonStyle.success),
              "aylik": ("Aylık altın", "🪙", discord.ButtonStyle.success),
              "satin": ("Satın al", "🛒", discord.ButtonStyle.primary)}

    def __init__(self, islem):
        etiket, emoji, stil = self.ETIKET[islem]
        super().__init__(discord.ui.Button(label=etiket, emoji=emoji, style=stil, custom_id=f"td35:pr:{islem}"))
        self.islem = islem

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["i"])

    async def callback(self, interaction):
        cog = interaction.client.get_cog("V35")
        try:
            if cog is None:
                return await interaction.response.send_message("❌ Bu sistem şu an çalışmıyor.", ephemeral=True)
            if not BUTON_LIMIT.dene(("pr", interaction.user.id)):
                return await interaction.response.send_message("⏳ Çok hızlı basıyorsun, birkaç saniye bekle.", ephemeral=True)
            await cog.premium_buton(interaction, self.islem)
        except Exception as e:
            print(f"v35 premium buton hatası: {gizle(repr(e))}")
            try:
                if interaction.response.is_done():
                    await interaction.followup.send("❌ Bir hata oldu, tekrar dene.", ephemeral=True)
                else:
                    await interaction.response.send_message("❌ Bir hata oldu, tekrar dene.", ephemeral=True)
            except discord.HTTPException:
                pass


class HizliKurulum(discord.ui.View):
    """td!ayarlar: kanal/rol seçince ilgili gerçek komutu (kendi yetki kontrolleriyle) çalıştırır."""

    def __init__(self, uid, komut):
        super().__init__(timeout=120)
        self.uid, self.komut = uid, komut
        if komut == "otorol":
            sec = discord.ui.RoleSelect(placeholder="Rol seç...")
        else:
            sec = discord.ui.ChannelSelect(placeholder="Kanal seç...", channel_types=[discord.ChannelType.text])
        sec.callback = self._sec
        self.sec = sec
        self.add_item(sec)

    async def interaction_check(self, it):
        if it.user.id != self.uid:
            await it.response.send_message("Bu menüyü sadece açan kullanabilir.", ephemeral=True)
            return False
        return True

    async def _sec(self, it):
        await it.response.defer(ephemeral=True)
        v60 = sys.modules.get("v60")
        if v60 is None:
            return await it.followup.send("❌ Bu özellik şu an yüklü değil.", ephemeral=True)
        h = self.sec.values[0]
        self.stop()
        await it.edit_original_response(content="⏳ Uygulanıyor...", view=None)
        await v60.komut_calistir(it.client, it, f"{self.komut} {h.mention}")


class AyarPanel(KilitliView):
    """Butonlu merkezi ayar paneli (Sunucuyu Yönet yetkisi gerekir, sadece açan kişi kullanır)."""

    def __init__(self, guild, yazar_id):
        super().__init__(yazar_id, 240)
        self.guild = guild
        self.stil_guncelle()

    async def interaction_check(self, interaction):
        if not await super().interaction_check(interaction):
            return False
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("❌ Bunun için **Sunucuyu Yönet** yetkin olmalı.", ephemeral=True)
            return False
        return True

    def durumlar(self):
        v33 = sys.modules.get("v33")
        guncelleme = v33.ayar(self.guild.id)["guncelleme"]["acik"] if v33 is not None else None
        return ses_dm_durum(self.guild.id), guncelleme

    def stil_guncelle(self):
        ses, guncelleme = self.durumlar()
        self.ses_btn.style = discord.ButtonStyle.success if ses else discord.ButtonStyle.secondary
        self.ses_btn.disabled = ses is None
        self.guncelleme_btn.style = discord.ButtonStyle.success if guncelleme else discord.ButtonStyle.secondary
        self.guncelleme_btn.disabled = guncelleme is None

    def embed(self):
        ses, guncelleme = self.durumlar()
        v20 = sys.modules.get("v20")
        premium = len(v20.veri["vip"].get(str(self.guild.id), {})) if v20 is not None else 0
        e = discord.Embed(title="⚙️ Merkezi ayar paneli", color=0x5865F2,
                          description="Butonlara basarak ayarları aç/kapat. Ayarlar kalıcıdır; yeni sunucular varsayılanı otomatik alır.")
        e.add_field(name="🔊 Ses giriş/çıkış DM'i", value="—" if ses is None else ("✅ Açık" if ses else "⛔ Kapalı"), inline=True)
        e.add_field(name="🔄 Güncelleme duyurusu", value="—" if guncelleme is None else ("✅ Açık" if guncelleme else "⛔ Kapalı"), inline=True)
        e.add_field(name="💎 PREMIUM (Beta) üye", value=str(premium), inline=True)
        v18 = sys.modules.get("v18")
        if v18 is not None:
            sg = v18.sv(self.guild.id)
            e.add_field(name="🧠 Günün sorusu etiketi", value=v18.etiket_goster(sg["quiz"].get("etiket")), inline=True)
            e.add_field(name="💬 Aktiflik etiketi", value=v18.etiket_goster(sg["aktiflik"].get("etiket")), inline=True)
            e.set_footer(text="Rol etiketi için: td!quizetiket @rol  •  td!aktifetiket @rol")
        return e

    async def etiket_sec(self, interaction, anahtar, deger):
        v18 = sys.modules.get("v18")
        if v18 is None:
            return await interaction.response.send_message("❌ Bu özellik şu an yüklü değil.", ephemeral=True)
        v18.sv(self.guild.id)[anahtar]["etiket"] = deger
        v18.isaretle18()
        await interaction.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.select(placeholder="🧠 Günün sorusu etiketi", row=1, options=[
        discord.SelectOption(label="Etiket yok", value="yok", emoji="🔕"),
        discord.SelectOption(label="@here", value="here", emoji="📣"),
        discord.SelectOption(label="@everyone", value="everyone", emoji="📣")])
    async def quiz_etiket_sec(self, interaction, select):
        await self.etiket_sec(interaction, "quiz", select.values[0])

    @discord.ui.select(placeholder="💬 Aktiflik mesajı etiketi", row=2, options=[
        discord.SelectOption(label="Etiket yok", value="yok", emoji="🔕"),
        discord.SelectOption(label="@here", value="here", emoji="📣"),
        discord.SelectOption(label="@everyone", value="everyone", emoji="📣")])
    async def aktif_etiket_sec(self, interaction, select):
        await self.etiket_sec(interaction, "aktiflik", select.values[0])

    @discord.ui.select(placeholder="🧭 Hızlı kurulum: kanal / rol seç", row=3, options=[
        discord.SelectOption(label="Hoş geldin kanalı", value="hosgeldin", emoji="👋"),
        discord.SelectOption(label="Log kanalı", value="logkanal", emoji="📋"),
        discord.SelectOption(label="Otomatik rol", value="otorol", emoji="🎭"),
        discord.SelectOption(label="Saatlik haber kanalı", value="haberkur", emoji="📰")])
    async def kurulum_sec(self, interaction, select):
        k = select.values[0]
        v = HizliKurulum(interaction.user.id, k)
        ad = {"hosgeldin": "Hoş geldin", "logkanal": "Log", "otorol": "Otomatik rol", "haberkur": "Haber"}[k]
        await interaction.response.send_message(f"**{ad}** için seç:", view=v, ephemeral=True)

    @discord.ui.select(placeholder="🧯 Kapat / aç: ayarı değiştir", row=4, options=[
        discord.SelectOption(label="Hoş geldin mesajını kapat", value="hosgeldinkapat", emoji="👋"),
        discord.SelectOption(label="Otomatik rolü kapat", value="otorolkapat", emoji="🎭"),
        discord.SelectOption(label="Saatlik haberi kapat", value="haberkapat", emoji="📰"),
        discord.SelectOption(label="Haftalık liderlik ödülü: aç", value="haftalikodul ac", emoji="🏆"),
        discord.SelectOption(label="Haftalık liderlik ödülü: kapat", value="haftalikodul kapat", emoji="🏆")])
    async def kapat_sec(self, interaction, select):
        await interaction.response.defer(ephemeral=True)
        v60 = sys.modules.get("v60")
        if v60 is None:
            return await interaction.followup.send("❌ Bu özellik şu an yüklü değil.", ephemeral=True)
        await v60.komut_calistir(interaction.client, interaction, select.values[0])

    @discord.ui.button(label="Ses çıkış DM", emoji="🔊", style=discord.ButtonStyle.secondary, row=0)
    async def ses_btn(self, interaction, button):
        ses_dm_ayarla(self.guild, not ses_dm_durum(self.guild.id), interaction.client)
        self.stil_guncelle()
        await interaction.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(label="Güncelleme duyurusu", emoji="🔄", style=discord.ButtonStyle.secondary, row=0)
    async def guncelleme_btn(self, interaction, button):
        v33 = sys.modules.get("v33")
        if v33 is not None:
            g = v33.ayar(self.guild.id)["guncelleme"]
            g["acik"] = not g["acik"]
            v33.kaydet()
        self.stil_guncelle()
        await interaction.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(label="Komut yönetimi", emoji="🧩", style=discord.ButtonStyle.primary, row=0)
    async def komut_btn(self, interaction, button):
        v57 = sys.modules.get("v57")
        if v57 is None:
            return await interaction.response.send_message("❌ Komut yönetimi şu an yüklü değil.", ephemeral=True)
        v = v57.KomutYonet(interaction.client, self.guild, interaction.user.id, geri=lambda: (self.embed(), self))
        await interaction.response.edit_message(embed=v.embed(), view=v)

    @discord.ui.button(label="Kapat", emoji="✖️", style=discord.ButtonStyle.danger, row=0)
    async def kapat_btn(self, interaction, button):
        self.stop()
        await interaction.response.edit_message(view=None)


# ======================================================================
# Cog
# ======================================================================
class V35(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.gorevler = []
        self.baslatildi = False

    async def cog_load(self):
        self.gorevler.append(asyncio.create_task(self.bakim()))

    async def cog_unload(self):
        for g in self.gorevler:
            g.cancel()

    async def bakim(self):
        while True:
            await asyncio.sleep(300)
            for s in (KOMUT_LIMIT, BUTON_LIMIT, UYARI_LIMIT, TEMIZLE_LIMIT):
                s.bakim()

    @commands.Cog.listener()
    async def on_ready(self):
        if self.baslatildi:
            return
        self.baslatildi = True
        asyncio.create_task(self.vip_gecisi())

    @commands.Cog.listener()
    async def on_guild_join(self, guild):
        ayar(guild.id)                                      # merkezi varsayılan ayarlar otomatik uygulanır
        v29 = sys.modules.get("v29")
        if veri["varsayilan"].get("ses_dm") and v29 is not None and str(guild.id) not in v29.veri["sesdm"]:
            ses_dm_ayarla(guild, True, self.bot)           # yeni sunucuda ses giriş/çıkış DM'i varsayılan açık
        kaydet()

    # ------------------------------------------------------------------ VIP -> PREMIUM (Beta)
    async def vip_gecisi(self):
        await self.bot.wait_until_ready()
        v20 = sys.modules.get("v20")
        if v20 is None:
            return
        gec = veri["gecis"]["vip_premium"]
        for guild in list(self.bot.guilds):
            if gec.get(str(guild.id)):
                continue
            try:
                kanal, rol = await self.vip_temizle(guild, v20)
                if kanal or rol:
                    print(f"VIP→PREMIUM geçişi ({guild.name}): {kanal} kanal, {rol} kişisel rol silindi.")
            except Exception as e:
                print(f"VIP geçiş hatası: {gizle(repr(e))}")
            gec[str(guild.id)] = True
            kaydet()
            await asyncio.sleep(1)

    async def vip_temizle(self, guild, v20):
        """Sadece eski VIP sisteminin kendi kaydettiği kanalları/kişisel rolleri siler; ana VIP rolü PREMIUM (Beta) olur."""
        gid = str(guild.id)
        a20 = v20.veri["sunucu"].get(gid, {})
        sil_kanal = sil_rol = 0
        for anahtar in ("kanal", "ses"):
            kid = a20.pop(anahtar, None)
            kanal = guild.get_channel(kid) if kid else None
            if kanal is not None:
                try:
                    await kanal.delete(reason="VIP → THEDLAXBOT PREMIUM (Beta) geçişi")
                    sil_kanal += 1
                except discord.HTTPException:
                    pass
        for uid, rid in list(v20.veri["kisisel"].pop(gid, {}).items()):
            rol = guild.get_role(rid)
            if rol is not None and not rol.managed and rol < guild.me.top_role:
                try:
                    await rol.delete(reason="VIP → THEDLAXBOT PREMIUM (Beta) geçişi")
                    sil_rol += 1
                except discord.HTTPException:
                    pass
        rol = guild.get_role(a20.get("rol") or 0)
        if rol is not None and rol.name != PREMIUM_ROL_ADI and not rol.managed and rol < guild.me.top_role:
            try:
                await rol.edit(name=PREMIUM_ROL_ADI, reason="VIP → THEDLAXBOT PREMIUM (Beta) geçişi")
            except discord.HTTPException:
                pass
        v20.isaretle20()
        v20.kaydet()
        return sil_kanal, sil_rol

    # ------------------------------------------------------------------ merkezi ayarlar
    @commands.command(name="ayarpanel", aliases=["ayarlar"])
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def ayarpanel(self, ctx):
        """⚙️ Butonlu merkezi ayar paneli (Sunucuyu Yönet)"""
        v = AyarPanel(ctx.guild, ctx.author.id)
        v.mesaj = await ctx.send(embed=v.embed(), view=v)

    @commands.command(name="varsayilanayar", usage="<ses_dm> <ac|kapat> [hepsine]")
    @commands.guild_only()
    async def varsayilanayar(self, ctx, anahtar: str = "", deger: str = "", kapsam: str = ""):
        """🌐 (Bot sahibi) Yeni sunucuların alacağı varsayılan ayarı değiştirir; 'hepsine' yazarsan mevcut sunuculara da uygular"""
        if not await self.bot.is_owner(ctx.author):
            return await ctx.send("❌ Bunu sadece bot sahibi yapabilir.")
        anahtar = anahtar.lower()
        if anahtar not in AYAR_ADLARI or deger.lower() not in ("ac", "aç", "kapat"):
            satirlar = "\n".join(f"• `{k}` — {v}: {'açık' if veri['varsayilan'].get(k) else 'kapalı'}" for k, v in AYAR_ADLARI.items())
            return await ctx.send(f"🌐 **Varsayılan ayarlar** (yeni sunucular bunu otomatik alır):\n{satirlar}\n"
                                  "Kullanım: `td!varsayilanayar ses_dm <ac|kapat> [hepsine]`")
        yeni = deger.lower() != "kapat"
        veri["varsayilan"][anahtar] = yeni
        sayi = 0
        if kapsam.lower() == "hepsine":
            for g in self.bot.guilds:
                ayar(g.id)[anahtar] = yeni
                if anahtar == "ses_dm":
                    ses_dm_ayarla(g, yeni, self.bot)
                sayi += 1
        kaydet()
        await ctx.send(f"✅ Varsayılan **{AYAR_ADLARI[anahtar]}**: {'açık' if yeni else 'kapalı'}" + (f" • {sayi} sunucuya uygulandı." if sayi else ""))

    # ------------------------------------------------------------------ PREMIUM (Beta) paneli
    async def premium_buton(self, interaction, islem):
        v20, v36 = sys.modules.get("v20"), sys.modules.get("v36")
        if v20 is None or v36 is None or interaction.guild is None:
            return await interaction.response.send_message("❌ Bu sistem şu an çalışmıyor.", ephemeral=True)
        gid, uid = interaction.guild.id, interaction.user.id
        cog = interaction.client.get_cog("V36")
        if islem == "avantaj":
            e = discord.Embed(title="✨ THEDLAXBOT PREMIUM kademeleri", color=0xF1C40F, description=v20.kademe_tablo())
            e.set_footer(text="Beta: avantajlar ve fiyatlar değişebilir")
            return await interaction.response.send_message(embed=e, ephemeral=True)
        if islem == "durum":
            if v20.vip_mi(gid, uid):
                bitis = v20.veri["genel"].get(str(uid)) if v36.global_premium(uid) else v20.vip_kayit(gid).get(str(uid))
                yazi = f"{v20.kademe_ad(v20.kademe_al(gid, uid))} • " + ("süresiz" if not bitis else v20.bitis_yaz(bitis))
            else:
                yazi = f"PREMIUM üyeliğin yok. `td!premiumsatinal` ile Pro {fiyat_yaz(zam(100_000))} • Max {fiyat_yaz(zam(200_000))} • Ultra {fiyat_yaz(zam(500_000))} 🪙"
            return await interaction.response.send_message(f"💎 {yazi}", ephemeral=True)
        if islem == "aylik":
            ok, mesaj = cog.aylik_ver(uid, gid)
            return await interaction.response.send_message(mesaj, ephemeral=True)
        if islem == "satin":
            bakiye = v36.cuzdan_para(uid)
            e = discord.Embed(title="🛒 PREMIUM satın al", color=0xF1C40F, description=v20.kademe_tablo() + f"\n\nCüzdanın: **{v36.para(bakiye)} 🪙**\nKademeni seç:")
            return await interaction.response.send_message(embed=e, view=v36.KademeSec(cog, interaction.user), ephemeral=True)
        # günlük bonus: komutu butondan çalıştır
        komut = self.bot.get_command("premiumgunluk")
        if komut is None:
            return await interaction.response.send_message("`td!premiumgunluk` yazarak alabilirsin.", ephemeral=True)
        try:
            ctx = await commands.Context.from_interaction(interaction)
            await ctx.defer(ephemeral=True)
            await ctx.invoke(komut)
        except Exception as e:
            print(f"premium günlük hatası: {gizle(repr(e))}")
            if not interaction.response.is_done():
                await interaction.response.send_message("`td!premiumgunluk` yazarak alabilirsin.", ephemeral=True)

    @commands.command(name="premiumpanel")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def premiumpanel(self, ctx):
        """💎 Butonlu THEDLAXBOT PREMIUM (Beta) paneli gönderir (Sunucuyu Yönet)"""
        e = discord.Embed(title="💎 THEDLAXBOT PREMIUM (Beta)", color=0xF1C40F,
                          description="Eski VIP sistemi **PREMIUM (Beta)** oldu! Butonlarla durumuna bak, avantajları gör, bonuslarını al ya da "
                                      "**300.000 🪙** karşılığında tüm sunucularda geçerli PREMIUM satın al. Cevaplar sadece sana görünür.")
        v = discord.ui.View(timeout=None)
        for i in ("durum", "avantaj", "gunluk", "aylik", "satin"):
            v.add_item(PremiumButon(i))
        await ctx.send(embed=e, view=v)

    # ------------------------------------------------------------------ temizle (butonlu)
    @commands.hybrid_command(name="temizle", aliases=["sil", "purge", "clear"], usage="[adet] [@kişi]")
    @app_commands.describe(adet=f"Silinecek mesaj sayısı (1-{TEMIZLE_MAX}); boş bırakırsan butonlu menü açılır",
                           kisi="Sadece bu kişinin mesajlarını sil (isteğe bağlı)")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True, read_message_history=True)
    @commands.guild_only()
    async def temizle(self, ctx, adet: Optional[int] = None, kisi: Optional[discord.Member] = None):
        """🧹 Butonlu mesaj temizleme: sayı seç/yaz → ◀ ▶ önizle → onayla (filtreler: kişi, bot, link, dosya)"""
        if adet is not None and not 1 <= adet <= TEMIZLE_MAX:
            return await ctx.send(f"❌ 1 ile {TEMIZLE_MAX} arasında bir sayı gir.")
        hata = temizle_izin(ctx.channel, ctx.author, ctx.guild.me)
        if hata is None and kisi is not None:
            hata = temizle_hiyerarsi(ctx.guild, ctx.author, kisi.id)
        if hata:
            return await ctx.send(hata)
        o = TemizleOturum(ctx.channel, ctx.author, ctx.message.id if ctx.message and ctx.interaction is None else None)
        o.adet, o.hedef = adet, (kisi.id if kisi else None)
        menu = TemizleMenu(o)
        menu.mesaj = await ctx.send(embed=menu.embed(), view=menu)
        o.menu_mesaj_id = menu.mesaj.id
        if adet is not None:                                   # sayı yazıldıysa doğrudan önizleme
            try:
                o.bulunan = await temizle_tara(o)
            except discord.HTTPException:
                return
            if not o.bulunan:
                return await menu.mesaj.edit(content="🔍 Silinecek mesaj bulunamadı (sabitlenmiş ve 14 günden eski mesajlar sayılmaz).", embed=menu.embed(), view=menu)
            v = TemizleOnizleme(o, menu)
            v.mesaj = menu.mesaj
            menu.stop()
            await menu.mesaj.edit(embed=v.embed(), view=v)


YARDIM = {
    "🧹 Butonlu Arayüz & Güvenlik (v4.3)": [
        "`temizle [adet] [@kişi]` Butonlu temizleme: 10/25/50/100 ya da ✏️ yazı kutusu, 👤🤖🔗📎 filtreler, ◀ ▶ önizleme, ✅ onay",
        "`ayarpanel` Butonlu merkezi ayar paneli  •  `varsayilanayar` Yeni sunucuların varsayılanı (bot sahibi)",
        "`sesdm [ac|kapat|mesaj|test]` (Yönetici)  •  `sesdmben [ac|kapat]` Ses giriş/çıkış DM'i (bekleme süreli, DM kapalıysa sessiz atlar)",
        "`premiumpanel` 💎 THEDLAXBOT PREMIUM (Beta) butonlu paneli (eski VIP bu sisteme geçti)",
        "Güvenlik: ban/kick/timeout/rolver/rolal... TÜM moderasyon komutlarında rol hiyerarşisi koruması, komut/buton hız sınırı, menüleri sadece açan kişi kullanır, yetki + rol hiyerarşisi kontrolü, token/anahtar sızdırmaz",
    ],
}


async def kur(bot, g):
    G.update(g)
    yukle()
    bot.add_check(global_hiz)
    eski_hook = getattr(bot, "_before_invoke", None)         # varsa önceki before_invoke korunur
    async def zincir(ctx):
        await hiyerarsi_muhafizi(ctx)
        if eski_hook is not None:
            await eski_hook(ctx)
    bot.before_invoke(zincir)
    bot.remove_command("temizle")                       # eski düz temizle yerine butonlu menü gelir
    bot.add_dynamic_items(PremiumButon)
    await bot.add_cog(V35(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek.update(YARDIM)
