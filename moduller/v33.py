# -*- coding: utf-8 -*-
"""
THEDLAX BOT v4.2 - Detay paketi

  🔄 Otomatik güncelleme duyurusu : bot yeni sürümle açılınca kanala "güncellendim" der ve td!surum bilgisini gösterir
  ❓ SSS                          : menülü sık sorulan sorular (td!sss, sssekle, sssil, sssvarsayilan)
  📜 Kurallar                     : düzenlenebilir kurallar + ✅ "Kuralları kabul ediyorum" butonu (rol verir)

Veri: veri_v33.json (otomatik yedeğe girer)
"""
import os
import sys
import json
import zlib
import asyncio
import traceback

import discord
from discord.ext import commands

DOSYA = "veri_v33.json"
NO_PING = discord.AllowedMentions.none()
G = {}                                  # ana dosyanın globalleri (SURUM, surum_embed...)
SSS_MAX = 25
KURAL_MAX = 20
SAYI_EMOJI = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
DUYURU_KANALLARI = ("guncellemeler", "bot-guncellemeleri", "bot-duyurular", "duyurular")

try:
    from v31 import KURAL_MADDELERI as VARSAYILAN_KURALLAR
except Exception:
    VARSAYILAN_KURALLAR = [("1️⃣", "Saygı", "Herkese saygılı davran."), ("2️⃣", "Spam", "Spam ve reklam yasaktır."),
                           ("3️⃣", "Yetkililer", "Yetkililerin uyarılarına uy.")]

VARSAYILAN_SSS = [
    ("Sunucuya nasıl kayıt olurum?", "Kayıt kanalındaki **Doğrula** butonuna bas ve soruları cevapla. Yetkililer onaylayınca tüm kanallar açılır."),
    ("Yetkili nasıl olabilirim?", "Yetkili alımı açıldığında duyurulur. Aktif olan ve kurallara uyan üyeler öncelikli değerlendirilir."),
    ("Bir sorunum var, kime yazmalıyım?", "Destek kanalındaki **Destek Talebi Aç** butonuna bas. Sadece senin ve yetkililerin göreceği özel bir kanal açılır."),
    ("Hata buldum, nasıl bildiririm?", "Hata bildir kanalındaki **Hata Bildir** butonuyla raporunu gönder. Çözülünce sana DM ile haber verilir."),
    ("Önerimi nasıl iletirim?", "Öneriler kanalındaki **Öneri Gönder** butonunu kullan. Herkes 👍 👎 ile oy verebilir."),
    ("Bot komutlarını nereden görürüm?", "`td!yardim` yaz, menüden kategori seçip komutlara bak."),
    ("Ceza aldım, itiraz edebilir miyim?", "Evet. Bota DM atarak (ModMail) ya da destek talebi açarak yetkililere ilet."),
    ("Rolleri nasıl alırım?", "Rol menüsü kanalındaki menülerden istediğin rolü seçebilirsin."),
]

veri = {"son_surum": None, "sunucu": {}}


def yukle():
    if os.path.exists(DOSYA):
        try:
            with open(DOSYA, encoding="utf-8") as f:
                veri.update(json.load(f))
        except (OSError, ValueError) as e:
            print(f"v33 verisi okunamadı: {e!r}")
    veri.setdefault("son_surum", None)
    veri.setdefault("sunucu", {})


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
    except OSError as e:
        print(f"v33 verisi kaydedilemedi: {e!r}")


def ayar(gid):
    d = veri["sunucu"].setdefault(str(gid), {})
    g = d.setdefault("guncelleme", {})
    g.setdefault("kanal", None)
    g.setdefault("acik", True)
    s = d.setdefault("sss", {})
    s.setdefault("liste", [])
    s.setdefault("paneller", [])
    k = d.setdefault("kural", {})
    k.setdefault("liste", None)
    k.setdefault("rol", None)
    k.setdefault("panel", None)
    return d


def kisalt(m, n):
    m = m or ""
    return m if len(m) <= n else m[:n - 1] + "…"


def ozet(soru):
    return f"{zlib.crc32(soru.encode('utf-8')):08x}"


# ======================================================================
# SSS (menülü)
# ======================================================================
def sss_embed(liste):
    e = discord.Embed(title="❓ Sık Sorulan Sorular", color=0x3498DB)
    if liste:
        e.description = "Aşağıdaki menüden bir soru seç, cevabı sadece sen görürsün.\n\n" + \
                        "\n".join(f"**{i}.** {kisalt(x['s'], 90)}" for i, x in enumerate(liste, 1))
    else:
        e.description = "Henüz soru eklenmemiş."
    e.set_footer(text="Cevap yetmediyse destek talebi açabilirsin")
    return e


class SssSecim(discord.ui.DynamicItem[discord.ui.Select], template=r"td33:sss"):
    def __init__(self, liste=None):
        secenekler = [discord.SelectOption(label=kisalt(x["s"], 100), value=f"{i}:{ozet(x['s'])}")
                      for i, x in enumerate(liste or [])]
        if not secenekler:
            secenekler = [discord.SelectOption(label="(henüz soru yok)", value="-1:0")]
        super().__init__(discord.ui.Select(custom_id="td33:sss", placeholder="❓ Bir soru seç...", options=secenekler))

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls()

    async def callback(self, interaction):
        await guvenli(interaction, "sss_sec")


def sss_gorunumu(liste):
    v = discord.ui.View(timeout=None)
    v.add_item(SssSecim(liste))
    return v


# ======================================================================
# Kurallar
# ======================================================================
class KuralKabulButon(discord.ui.DynamicItem[discord.ui.Button], template=r"td33:kural"):
    def __init__(self):
        super().__init__(discord.ui.Button(label="Kuralları Kabul Ediyorum", emoji="✅",
                                           style=discord.ButtonStyle.success, custom_id="td33:kural"))

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls()

    async def callback(self, interaction):
        await guvenli(interaction, "kural_kabul")


async def guvenli(interaction, ad):
    cog = interaction.client.get_cog("V33")
    try:
        if cog is None or interaction.guild is None:
            return await interaction.response.send_message("❌ Bu sistem şu an çalışmıyor.", ephemeral=True)
        await getattr(cog, ad)(interaction)
    except Exception:
        traceback.print_exc()
        mesaj = "❌ Bir hata oldu, tekrar dene."
        try:
            if interaction.response.is_done():
                await interaction.followup.send(mesaj, ephemeral=True)
            else:
                await interaction.response.send_message(mesaj, ephemeral=True)
        except discord.HTTPException:
            pass


def kural_listesi(gid):
    ozel = ayar(gid)["kural"]["liste"]
    return ozel if ozel else [list(x) for x in VARSAYILAN_KURALLAR]


def kural_numarala(liste):
    for i, x in enumerate(liste):
        x[0] = SAYI_EMOJI[i] if i < len(SAYI_EMOJI) else "🔹"
    return liste


def kural_embed(guild):
    liste = kural_listesi(guild.id)
    e = discord.Embed(title="📜 Sunucu Kuralları", color=0x2ECC71,
                      description="\n\n".join(f"{x[0]} **{x[1]}:** {x[2]}" for x in liste))
    e.set_footer(text=f"{guild.name} • Sunucuda bulunarak bu kuralları kabul etmiş sayılırsın")
    return e


def kural_gorunumu(guild):
    rol = guild.get_role(ayar(guild.id)["kural"]["rol"] or 0)
    if rol is None:
        return None
    v = discord.ui.View(timeout=None)
    v.add_item(KuralKabulButon())
    return v


# ======================================================================
class V33(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.duyuruldu = False

    # ------------------------------------------------------------------ güncelleme duyurusu
    def duyuru_kanali(self, guild):
        a = ayar(guild.id)["guncelleme"]
        adaylar = []
        if a["kanal"]:
            adaylar.append(guild.get_channel(a["kanal"]))
        else:
            adaylar += [discord.utils.get(guild.text_channels, name=ad) for ad in DUYURU_KANALLARI]
            adaylar.append(guild.system_channel)
        for k in adaylar:
            if k is not None:
                p = k.permissions_for(guild.me)
                if p.send_messages and p.embed_links:
                    return k
        return None

    async def duyur(self, guild, eski):
        kanal = self.duyuru_kanali(guild)
        if kanal is None:
            return False
        try:
            e = G["surum_embed"](True, eski)
            await kanal.send(content="🔄 **Güncellendim!** Yeni sürümle açıldım, yenilikler aşağıda (`td!surum`):", embed=e)
            return True
        except discord.HTTPException:
            return False

    @commands.Cog.listener()
    async def on_ready(self):
        if self.duyuruldu:
            return
        self.duyuruldu = True
        for g in self.bot.guilds:                   # v5.4 duyurusunu TDV bilgisiyle düzelt
            if "cbtr" not in g.name.lower():
                continue
            try:
                async for m in self.duyuru_kanali(g).history(limit=30):
                    e = m.embeds[0] if m.author == self.bot.user and m.embeds else None
                    if e and "v5.4" in (e.title or "") and "TDV" not in (e.description or ""):
                        await m.edit(embed=G["surum_embed"](True, "5.0.0"))
                        print("v5.4 duyurusu düzenlendi.")
            except Exception as hata:
                print(f"duyuru düzenlenemedi: {hata!r}")
        simdi = G.get("SURUM")
        eski = veri.get("son_surum")
        if not simdi or eski == simdi:
            return
        if simdi == "5.0.0":                      # v5.0 için özel duyuru (v56) gidiyor, bu otomatik mesaj tekrar etmesin
            veri["son_surum"] = simdi
            kaydet()
            return
        veri["son_surum"] = simdi
        kaydet()
        gonderilen = 0
        for g in list(self.bot.guilds):
            if simdi == "5.4.0" and "cbtr" not in g.name.lower():   # v5.4 yalnızca destek sunucusuna
                continue
            if not ayar(g.id)["guncelleme"]["acik"]:
                continue
            if await self.duyur(g, eski):
                gonderilen += 1
            await asyncio.sleep(1)
        print(f"Güncelleme duyurusu: v{eski} -> v{simdi}, {gonderilen} sunucuya gönderildi.")

    @commands.command(name="guncellemekanal", usage="[#kanal | kapat | otomatik]")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def guncellemekanal(self, ctx, secim: str = None):
        """🔄 Bot güncellenince duyurunun gideceği kanalı ayarla (kapat / otomatik de yazabilirsin)"""
        a = ayar(ctx.guild.id)["guncelleme"]
        if secim:
            s = secim.lower()
            if s in ("kapat", "kapali", "kapalı", "off"):
                a["acik"] = False
            elif s in ("otomatik", "auto", "sifirla", "sıfırla"):
                a["acik"], a["kanal"] = True, None
            else:
                try:
                    kanal = await commands.TextChannelConverter().convert(ctx, secim)
                except commands.BadArgument:
                    return await ctx.send("❌ Kanalı bulamadım. Örnek: `td!guncellemekanal #duyurular`")
                a["acik"], a["kanal"] = True, kanal.id
            kaydet()
        if not a["acik"]:
            durum = "🔕 **Kapalı** (`td!guncellemekanal otomatik` ile aç)"
        elif a["kanal"]:
            durum = f"📢 <#{a['kanal']}>"
        else:
            k = self.duyuru_kanali(ctx.guild)
            durum = f"🤖 Otomatik: {k.mention if k else 'uygun kanal bulunamadı (`td!guncellemekanal #kanal` yaz)'}"
        await ctx.send(f"🔄 **Güncelleme duyurusu:** {durum}\n"
                       "`td!guncellemekanal #kanal` • `td!guncellemekanal kapat` • `td!guncellemekanal otomatik` • "
                       "Denemek için `td!guncellemeduyur`")

    @commands.command(name="guncellemeduyur")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def guncellemeduyur(self, ctx):
        """🔄 Güncelleme duyurusunu bu sunucuda deneme olarak gönderir (yetkili)"""
        if await self.duyur(ctx.guild, veri.get("son_surum")):
            return await ctx.message.add_reaction("✅")
        await ctx.send("❌ Duyuru gönderilecek uygun kanal yok. `td!guncellemekanal #kanal` ile ayarla.")

    # ------------------------------------------------------------------ SSS
    async def sss_sec(self, interaction):
        deger = (interaction.data.get("values") or ["-1:0"])[0]
        liste = ayar(interaction.guild.id)["sss"]["liste"]
        bulunan = None
        try:
            i, h = deger.split(":", 1)
            i = int(i)
            if 0 <= i < len(liste) and ozet(liste[i]["s"]) == h:
                bulunan = liste[i]
            else:
                bulunan = next((x for x in liste if ozet(x["s"]) == h), None)
        except ValueError:
            pass
        if bulunan is None:
            return await interaction.response.send_message("❌ Bu soru artık yok. Güncel menü için `td!sss` yaz.", ephemeral=True)
        e = discord.Embed(title="❓ " + kisalt(bulunan["s"], 240), description=kisalt(bulunan["c"], 4000), color=0x3498DB)
        e.set_footer(text="Cevap yetmediyse destek talebi açabilirsin")
        await interaction.response.send_message(embed=e, ephemeral=True)

    async def sss_yenile(self, guild):
        s = ayar(guild.id)["sss"]
        kalan = []
        for kid, mid in s["paneller"]:
            kanal = guild.get_channel(kid)
            if kanal is None:
                continue
            try:
                await kanal.get_partial_message(mid).edit(embed=sss_embed(s["liste"]), view=sss_gorunumu(s["liste"]))
                kalan.append([kid, mid])
            except discord.NotFound:
                pass
            except discord.HTTPException:
                kalan.append([kid, mid])
        s["paneller"] = kalan
        kaydet()

    @commands.command(name="sss", aliases=["faq", "sorular"])
    @commands.guild_only()
    async def sss(self, ctx):
        """❓ Sık sorulan soruları menüyle gösterir"""
        s = ayar(ctx.guild.id)["sss"]
        if not s["liste"]:
            return await ctx.send("❓ Henüz SSS eklenmemiş. Yetkililer `td!sssvarsayilan` ya da `td!sssekle soru | cevap` yazabilir.")
        msg = await ctx.send(embed=sss_embed(s["liste"]), view=sss_gorunumu(s["liste"]))
        if ctx.author.guild_permissions.manage_guild:          # yetkili koyduysa soru eklenince bu panel kendiliğinden güncellenir
            s["paneller"] = [p for p in s["paneller"] if p[0] != ctx.channel.id][-4:] + [[ctx.channel.id, msg.id]]
            kaydet()

    @commands.command(name="sssekle", usage="soru | cevap")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def sssekle(self, ctx, *, metin: str):
        """➕ SSS'ye soru ekler. Örnek: td!sssekle Sunucu IP'si ne? | play.ornek.com"""
        if "|" not in metin:
            return await ctx.send("❌ Soru ile cevabı `|` ile ayır. Örnek: `td!sssekle Kurallar nerede? | #kurallar kanalında`")
        soru, cevap = (x.strip() for x in metin.split("|", 1))
        if not soru or not cevap:
            return await ctx.send("❌ Soru ve cevap boş olamaz.")
        s = ayar(ctx.guild.id)["sss"]
        if len(s["liste"]) >= SSS_MAX:
            return await ctx.send(f"❌ En fazla **{SSS_MAX}** soru eklenebilir (menü sınırı). `td!sssil <no>` ile yer aç.")
        s["liste"].append({"s": soru[:200], "c": cevap[:1500]})
        kaydet()
        await self.sss_yenile(ctx.guild)
        await ctx.send(f"✅ Soru eklendi (**#{len(s['liste'])}**). Menü için `td!sss` yaz.")

    @commands.command(name="sssil", usage="<no>")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def sssil(self, ctx, no: int):
        """🗑️ SSS'den soru siler (numarayı td!sss listesinden bak)"""
        s = ayar(ctx.guild.id)["sss"]
        if not 1 <= no <= len(s["liste"]):
            return await ctx.send(f"❌ 1 ile {len(s['liste'])} arasında bir numara yaz.")
        silinen = s["liste"].pop(no - 1)
        kaydet()
        await self.sss_yenile(ctx.guild)
        await ctx.send(f"🗑️ Silindi: **{kisalt(silinen['s'], 100)}**")

    @commands.command(name="sssvarsayilan")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def sssvarsayilan(self, ctx):
        """📚 Hazır 8 soruyu SSS'ye ekler (olanlar korunur)"""
        s = ayar(ctx.guild.id)["sss"]
        var = {x["s"].lower() for x in s["liste"]}
        eklenen = 0
        for soru, cevap in VARSAYILAN_SSS:
            if len(s["liste"]) >= SSS_MAX:
                break
            if soru.lower() not in var:
                s["liste"].append({"s": soru, "c": cevap})
                eklenen += 1
        kaydet()
        await self.sss_yenile(ctx.guild)
        await ctx.send(f"📚 **{eklenen}** hazır soru eklendi. Menü için `td!sss` yaz, cevapları `td!sssekle` / `td!sssil` ile düzenle.")

    # ------------------------------------------------------------------ Kurallar
    async def kural_kabul(self, interaction):
        guild, uye = interaction.guild, interaction.user
        rol = guild.get_role(ayar(guild.id)["kural"]["rol"] or 0)
        if rol is None:
            return await interaction.response.send_message("✅ Teşekkürler!", ephemeral=True)
        if rol in uye.roles:
            return await interaction.response.send_message("✅ Kuralları zaten kabul etmiştin.", ephemeral=True)
        if rol.managed or rol >= guild.me.top_role or sys.modules["v15"].riskli_rol(rol):      # rol sonradan yetkilendirilmiş olabilir
            return await interaction.response.send_message("⚠️ Bu rol artık güvenli değil (yetkileri değişmiş). Bir yetkiliye haber ver.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        try:
            await uye.add_roles(rol, reason="Kuralları kabul etti")
        except discord.HTTPException:
            return await interaction.followup.send(
                "⚠️ Rolü veremedim. Botun rolü, verilecek rolün **üstünde** olmalı. Bir yetkiliye haber ver.", ephemeral=True)
        await interaction.followup.send(f"✅ Kuralları kabul ettin, {rol.mention} rolü verildi!", ephemeral=True)

    async def kural_yenile(self, guild):
        k = ayar(guild.id)["kural"]
        if not k["panel"]:
            return
        kanal = guild.get_channel(k["panel"][0])
        if kanal is None:
            k["panel"] = None
            return
        try:
            await kanal.get_partial_message(k["panel"][1]).edit(embed=kural_embed(guild), view=kural_gorunumu(guild))
        except discord.NotFound:
            k["panel"] = None
        except discord.HTTPException:
            pass
        kaydet()

    @commands.command(name="kurallar", aliases=["kural", "kuralsablonu", "rules"], usage="[#kanal]")
    @commands.guild_only()
    async def kurallar(self, ctx, kanal: discord.TextChannel = None):
        """📜 Sunucu kurallarını gösterir (hazır şablon ya da senin düzenlediğin). #kanal yazarsan oraya yollar (Sunucuyu Yönet)"""
        hedef = kanal or ctx.channel
        yonetici = ctx.author.guild_permissions.manage_guild
        if hedef.id != ctx.channel.id and not yonetici:
            return await ctx.send("❌ Kuralları başka bir kanala göndermek için **Sunucuyu Yönet** yetkisi gerekir.")
        try:
            msg = await hedef.send(embed=kural_embed(ctx.guild), view=kural_gorunumu(ctx.guild))
        except discord.HTTPException:
            return await ctx.send(f"❌ {hedef.mention} kanalına yazamadım. Botun orada **Mesaj Gönder** ve **Bağlantı Yerleştir** yetkisi olmalı.")
        if yonetici:                                           # yetkili koyduysa kural değişince bu mesaj kendiliğinden güncellenir
            ayar(ctx.guild.id)["kural"]["panel"] = [hedef.id, msg.id]
            kaydet()
        if hedef.id != ctx.channel.id:
            await ctx.send(f"✅ Kurallar {hedef.mention} kanalına gönderildi.")

    @commands.command(name="kuralekle", usage="başlık | açıklama")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def kuralekle(self, ctx, *, metin: str):
        """➕ Kurallara madde ekler. Örnek: td!kuralekle Küfür | Küfür etmek yasaktır"""
        k = ayar(ctx.guild.id)["kural"]
        liste = k["liste"] or [list(x) for x in VARSAYILAN_KURALLAR]
        if len(liste) >= KURAL_MAX:
            return await ctx.send(f"❌ En fazla **{KURAL_MAX}** kural olabilir. `td!kuralsil <no>` ile yer aç.")
        if "|" in metin:
            baslik, aciklama = (x.strip() for x in metin.split("|", 1))
        else:
            baslik, aciklama = f"Kural {len(liste) + 1}", metin.strip()
        if not baslik or not aciklama:
            return await ctx.send("❌ Başlık ve açıklama boş olamaz. Örnek: `td!kuralekle Küfür | Küfür etmek yasaktır`")
        liste.append(["", baslik[:60], aciklama[:400]])
        liste = kural_numarala(liste)
        if sum(len(x[1]) + len(x[2]) + 8 for x in liste) > 3900:
            return await ctx.send("❌ Kurallar çok uzun oldu (Discord sınırı). Biraz kısalt.")
        k["liste"] = liste
        kaydet()
        await self.kural_yenile(ctx.guild)
        await ctx.send(f"✅ Kural eklendi (**{len(liste)}**). Görmek için `td!kurallar`.")

    @commands.command(name="kuralsil", usage="<no>")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def kuralsil(self, ctx, no: int):
        """🗑️ Kurallardan madde siler (numaralar yeniden dizilir)"""
        k = ayar(ctx.guild.id)["kural"]
        liste = k["liste"] or [list(x) for x in VARSAYILAN_KURALLAR]
        if not 1 <= no <= len(liste):
            return await ctx.send(f"❌ 1 ile {len(liste)} arasında bir numara yaz.")
        silinen = liste.pop(no - 1)
        if not liste:
            return await ctx.send("❌ Son kuralı silemezsin. Hazır şablona dönmek için `td!kuralsifirla`.")
        k["liste"] = kural_numarala(liste)
        kaydet()
        await self.kural_yenile(ctx.guild)
        await ctx.send(f"🗑️ Silindi: **{silinen[1]}**")

    @commands.command(name="kuralsifirla")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def kuralsifirla(self, ctx):
        """♻️ Kuralları hazır şablona geri döndürür"""
        ayar(ctx.guild.id)["kural"]["liste"] = None
        kaydet()
        await self.kural_yenile(ctx.guild)
        await ctx.send("♻️ Kurallar hazır şablona döndürüldü.")

    @commands.command(name="kuralrol", usage="@rol | kapat")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def kuralrol(self, ctx, rol: discord.Role = None):
        """✅ 'Kuralları kabul ediyorum' butonuna basana verilecek rolü ayarla (kapat yazarsan buton kalkar)"""
        k = ayar(ctx.guild.id)["kural"]
        if rol is None:
            if ctx.message.content.lower().rstrip().endswith("kapat"):
                k["rol"] = None
                kaydet()
                await self.kural_yenile(ctx.guild)
                return await ctx.send("🔕 Kabul butonu kapatıldı.")
            return await ctx.send(f"✅ Kabul rolü: {('<@&%d>' % k['rol']) if k['rol'] else 'ayarlı değil'}\n"
                                  "`td!kuralrol @rol` • `td!kuralrol kapat`", allowed_mentions=NO_PING)
        if rol >= ctx.guild.me.top_role:
            return await ctx.send("❌ Bu rol botun rolünden yüksek ya da eşit, veremem. Botun rolünü yukarı taşı.")
        if rol.is_default() or rol.managed or sys.modules["v15"].riskli_rol(rol):
            return await ctx.send("❌ Bu rolde tehlikeli yetkiler var (yönetici, rol/kanal yönetme, atma/yasaklama vb.). Herkesin butonla alabileceği rol güvenli olmalı.")
        if ctx.author.id != ctx.guild.owner_id and rol >= ctx.author.top_role:
            return await ctx.send("❌ Kendi en yüksek rolünden yüksek ya da eşit bir rolü ayarlayamazsın.")
        k["rol"] = rol.id
        kaydet()
        await self.kural_yenile(ctx.guild)
        await ctx.send(f"✅ Artık kuralların altındaki **Kuralları Kabul Ediyorum** butonu {rol.mention} rolünü verecek. "
                       "Butonlu kuralları göndermek için `td!kurallar #kanal` yaz.", allowed_mentions=NO_PING)


YARDIM = {
    "🔄 Güncelleme (v4.2)": [
        "Bot yeni sürümle açılınca kanala **Güncellendim!** der ve `td!surum` bilgisini gösterir",
        "`guncellemekanal [#kanal|kapat|otomatik]` Duyurunun gideceği kanal (yetkili)",
        "`guncellemeduyur` Duyuruyu bu sunucuda dener (yetkili)  •  `surum` Sürüm ve yenilikler",
    ],
    "❓ SSS (v4.2)": [
        "`sss` Sık sorulan soruları menüyle göster",
        "`sssekle soru | cevap`  •  `sssil <no>`  •  `sssvarsayilan` Hazır 8 soru (yetkili)",
    ],
    "📜 Kurallar (v4.1)": [
        "`kurallar [#kanal]` Kuralları gönderir (hazır şablon ya da düzenlediğin)",
        "`kuralekle başlık | açıklama`  •  `kuralsil <no>`  •  `kuralsifirla` Kuralları düzenle (yetkili)",
        "`kuralrol @rol|kapat` ✅ Kuralları Kabul Ediyorum butonu bu rolü verir (yetkili)",
    ],
}


async def kur(bot, g):
    G.update(g)
    yukle()
    bot.add_dynamic_items(SssSecim, KuralKabulButon)
    await bot.add_cog(V33(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek.update(YARDIM)
