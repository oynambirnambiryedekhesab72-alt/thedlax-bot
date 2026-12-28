# -*- coding: utf-8 -*-
"""
THEDLAX BOT v41 - Sunucu reklamı

Ultra PREMIUM üyeler (ve bot sahibi) kendi sunucularını, botun bulunduğu ve "reklam kanalı" ayarlamış sunuculara reklam edebilir.
- Sunucular reklamı KENDİ İSTEKLERİYLE alır: `td!reklamkanal #kanal` (Sunucuyu Yönet). Kapatınca reklam gelmez.
- Ultra üye günde 1 reklam yayınlar (bot sahibi sınırsız). Yayından önce önizleme + onay düğmesi çıkar.
- Reklamda sadece Discord davet linki olabilir, etiket (@everyone, @here, kişi, rol) temizlenir, küfür engellenir.
- Ultra üye sadece KENDİ sunucusunu reklam edebilir (davet linki o sunucuya ait olmalı). Bot sahibi için bu şart yok.
- Bot sahibine her reklam için DM gider; `td!reklamsil <ID>` reklamı tüm sunuculardan siler.
"""
import os
import re
import sys
import json
import time
import asyncio

import discord
from discord.ext import commands

G = {}
DOSYA = "veri_v41.json"
DURUM = {"kirli": False}
veri = {"kanal": {}, "son": {}, "kayit": {}, "sayac": 0, "kapali": []}      # kanal: {sunucu_id: kanal_id}, son: {kullanici_id: zaman}

REKLAM_BEKLEME = 86400          # Ultra üye: günde 1 reklam
METIN_MIN, METIN_MAX = 15, 500
GONDER_ARA = 1.2                # sunucular arası bekleme (Discord hız sınırı)
KAYIT_SAKLA = 30                # silebilmek için son kaç reklam hatırlansın
DAVET_RE = re.compile(r"(?:https?://)?(?:www\.)?(?:discord\.gg|discordapp\.com/invite|discord\.com/invite)/([A-Za-z0-9-]{2,32})", re.I)
LINK_RE = re.compile(r"https?://\S+|(?:www\.)?discord\.gg/\S+|discord(?:app)?\.com/invite/\S+", re.I)


def yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            v = json.load(f)
        for k in veri:
            if k in v and isinstance(v[k], type(veri[k])):
                veri[k] = v[k]
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        print(f"v41 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v41 verisi kaydedilemedi: {e!r}")


def isaretle():
    DURUM["kirli"] = True


async def kaydet_dongusu():
    while True:
        await asyncio.sleep(30)
        if DURUM["kirli"]:
            kaydet()


def v20():
    return sys.modules["v20"]


def v29():
    return sys.modules.get("v29")


def metin_temizle(metin):
    """(temiz_metin, hata). Etiketleri atar, sadece Discord davet linkine izin verir."""
    m = (metin or "").strip()
    m = re.sub(r"<@[!&]?\d+>|<#\d+>", "", m)
    m = m.replace("@everyone", "everyone").replace("@here", "here")
    for link in LINK_RE.findall(m):
        if not DAVET_RE.search(link):
            return None, "❌ Reklamda sadece Discord davet linki olabilir (başka bağlantı yasak)."
    if len(DAVET_RE.findall(m)) > 1:
        return None, "❌ Reklamda en fazla 1 davet linki olabilir."
    return m, None


def davet_kodu(metin):
    m = DAVET_RE.search(metin or "")
    return m.group(1) if m else None


SOHBET_AD = re.compile(r"sohbet|chat|genel|general|muhabbet|konus|konuş|lounge|ana-?kanal|main", re.I)
YASAK_AD = re.compile(r"kural|rule|duyuru|announce|log|bot|komut|command|giris|giriş|welcome|hosgeldin|hoşgeldin|ticket|bilet|destek|"
                      r"reklam|ad(s|vert)|partner|yetkili|staff|mod|admin|oy|vote|sayi|sayı|count|selam|boost|rol|role|verify|dogrula|doğrula", re.I)


def kanal_sec(g):
    """Reklamın düşeceği kanal: sunucunun seçtiği kanal varsa o; yoksa herkese açık, botun yazabildiği
    sohbet kanalları arasında en son mesaj atılan (en aktif); sohbet adlı kanal yoksa herkese açık en aktif kanal."""
    cid = veri["kanal"].get(str(g.id))
    ch = g.get_channel(int(cid)) if cid else None
    if isinstance(ch, discord.TextChannel):
        izin = ch.permissions_for(g.me)
        if izin.view_channel and izin.send_messages and izin.embed_links:
            return ch
    adaylar = []
    for c in g.text_channels:
        if c.is_nsfw() or YASAK_AD.search(c.name):
            continue
        if not c.permissions_for(g.default_role).view_channel:
            continue
        if c.permissions_for(g.default_role).send_messages is False:           # salt-okunur (duyuru/kural) kanallar olmaz
            continue
        izin = c.permissions_for(g.me)
        if not (izin.view_channel and izin.send_messages and izin.embed_links):
            continue
        adaylar.append((c, c.last_message_id or 0))
    if adaylar:
        sohbet = [x for x in adaylar if SOHBET_AD.search(x[0].name)]
        return max(sohbet or adaylar, key=lambda x: x[1])[0]
    # Yedek kademeler: sunucu @everyone'a kapalıysa (rol/doğrulama şartlı) ya da kanal adları yasaklı kelime içeriyorsa da duyuru kaybolmasın
    def yazilabilir(c):
        iz = c.permissions_for(g.me)
        return iz.view_channel and iz.send_messages and iz.embed_links and not c.is_nsfw()
    tum = [c for c in g.text_channels if yazilabilir(c)]
    kati = re.compile(r"kural|rule|log|ticket|bilet|destek|verify|dogrula|doğrula|giris|giriş|welcome|hosgeldin|hoşgeldin|duyuru|announce", re.I)
    for filtre in (lambda c: SOHBET_AD.search(c.name) and not kati.search(c.name),
                   lambda c: not kati.search(c.name),
                   lambda c: True):
        havuz = [c for c in tum if filtre(c)]
        if havuz:
            return max(havuz, key=lambda c: c.last_message_id or 0)
    sk = g.system_channel
    if sk is not None and yazilabilir(sk):
        return sk
    return None


def hedefler(bot, haric_gid=None):
    """Botun bulunduğu TÜM sunucular için (sunucu, kanal) çiftleri. Kanal otomatik seçilir. Sadece reklamı kapatanlar ve kara listedekiler atlanır."""
    kara = (v29().veri.get("kara_sunucu", {}) if v29() else {})
    sonuc = []
    for g in list(bot.guilds):
        if haric_gid is not None and g.id == haric_gid:
            continue
        if str(g.id) in kara or g.id in kara or g.id in veri["kapali"]:
            continue
        ch = kanal_sec(g)
        if ch is not None:
            sonuc.append((g, ch))
    return sonuc


async def yayinla(embed, hedef_listesi):
    """(gönderilen, başarısız, mesajlar). Sunucular arası bekler, etiket atmaz."""
    ok, hata, mesajlar = 0, 0, []
    for g, ch in hedef_listesi:
        try:
            m = await ch.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
            mesajlar.append([ch.id, m.id])
            ok += 1
        except (discord.Forbidden, discord.HTTPException):
            hata += 1
        await asyncio.sleep(GONDER_ARA)
    return ok, hata, mesajlar


class OnayGorunumu(discord.ui.View):
    def __init__(self, yazar_id):
        super().__init__(timeout=90)
        self.yazar_id, self.sonuc, self.mesaj = yazar_id, None, None

    async def interaction_check(self, it):
        if it.user.id != self.yazar_id:
            await it.response.send_message("❌ Bu onay sadece komutu yazan kişi içindir.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Yayınla", style=discord.ButtonStyle.success, emoji="📢")
    async def evet(self, it, button):
        self.sonuc = True
        self.stop()
        await it.response.edit_message(content="⏳ Reklam yayınlanıyor...", view=None)

    @discord.ui.button(label="İptal", style=discord.ButtonStyle.danger)
    async def hayir(self, it, button):
        self.sonuc = False
        self.stop()
        await it.response.edit_message(content="❎ Reklam iptal edildi.", embed=None, view=None)

    async def on_timeout(self):
        if self.mesaj is not None:
            try:
                await self.mesaj.edit(content="⌛ Süre doldu, reklam gönderilmedi.", embed=None, view=None)
            except discord.HTTPException:
                pass


class V41Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="reklamkanal", aliases=["reklamkanali"], usage="[#kanal | kapat]")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def reklamkanal(self, ctx, secim: str = ""):
        """📢 Reklam kanalını göster / elle seç / kapat (varsayılan: otomatik en aktif sohbet kanalı) (Sunucuyu Yönet)"""
        gid = str(ctx.guild.id)
        if secim.lower() in ("kapat", "off", "sil", "kaldir", "kaldır"):
            veri["kanal"].pop(gid, None)
            if ctx.guild.id not in veri["kapali"]:
                veri["kapali"].append(ctx.guild.id)
            kaydet()
            return await ctx.send("🔕 Bu sunucuya artık reklam ve bot duyuruları gelmeyecek. Tekrar açmak için `td!reklamkanal ac`.")
        if secim.lower() in ("ac", "aç", "on", "otomatik"):
            veri["kapali"] = [x for x in veri["kapali"] if x != ctx.guild.id]
            veri["kanal"].pop(gid, None)
            kaydet()
            k = kanal_sec(ctx.guild)
            return await ctx.send(f"✅ Reklamlar açık. Otomatik seçilen kanal: {k.mention if k else '**uygun kanal bulunamadı**'}")
        if secim:
            try:
                kanal = await commands.TextChannelConverter().convert(ctx, secim)
            except commands.BadArgument:
                return await ctx.send("❌ Kanalı bulamadım. Örnek: `td!reklamkanal #reklamlar`")
            izin = kanal.permissions_for(ctx.guild.me)
            if not (izin.view_channel and izin.send_messages and izin.embed_links):
                return await ctx.send(f"❌ {kanal.mention} kanalında **Mesaj Gönder** ve **Bağlantı Yerleştir** yetkim yok.")
            veri["kanal"][gid] = kanal.id
            veri["kapali"] = [x for x in veri["kapali"] if x != ctx.guild.id]
            kaydet()
            return await ctx.send(f"✅ Reklam kanalı: {kanal.mention}. Ultra üyelerin reklamları ve bot sahibinin duyuruları buraya düşecek. Kapatmak için `td!reklamkanal kapat`.")
        if ctx.guild.id in veri["kapali"]:
            durum = "**kapalı**"
        else:
            k = kanal_sec(ctx.guild)
            durum = (k.mention if k else "**uygun kanal yok**") + (" (senin seçtiğin)" if veri["kanal"].get(gid) else " (otomatik: en aktif sohbet kanalı)")
        await ctx.send(f"📢 Reklam kanalı: {durum}\n"
                       "Elle seç: `td!reklamkanal #kanal` • Otomatiğe dön: `td!reklamkanal ac` • Kapat: `td!reklamkanal kapat`")

    @commands.command(name="reklam", usage="<yazı + sunucu davet linki>")
    @commands.guild_only()
    async def reklam(self, ctx, *, metin: str = ""):
        """📢 Sunucunu reklam et (sadece Ultra üyeler ve bot sahibi, günde 1)"""
        uid = ctx.author.id
        sahip = await self.bot.is_owner(ctx.author)
        if not sahip:
            m20 = v20()
            if not (m20.vip_mi(ctx.guild.id, uid) and m20.kademe_al(ctx.guild.id, uid) >= 3):
                return await ctx.send("👑 Sunucu reklamı sadece **Ultra** üyelere özeldir. `td!premium`")
            p = ctx.author.guild_permissions
            if not (p.manage_guild or p.administrator or ctx.author.id == ctx.guild.owner_id):
                return await ctx.send("❌ Sadece yönetebildiğin (Sunucuyu Yönet yetkin olan) sunucuyu reklam edebilirsin.")
            son = veri["son"].get(str(uid), 0)
            if time.time() - son < REKLAM_BEKLEME:
                return await ctx.send(f"⏳ Günde 1 reklam hakkın var. <t:{int(son + REKLAM_BEKLEME)}:R> tekrar reklam verebilirsin.")
        if not metin.strip():
            return await ctx.send(f"📢 Kullanım: `td!reklam <tanıtım yazısı> <davet linki>` ({METIN_MIN}-{METIN_MAX} karakter)\n"
                                  "Örnek: `td!reklam Eğlenceli bir oyun sunucusu, her gün etkinlik! discord.gg/abcdef`\n"
                                  "Davet linki yazmazsan sürekli bir davet linki ben oluştururum (yetkim varsa).")
        temiz, hata = metin_temizle(metin)
        if hata:
            return await ctx.send(hata)
        kod = davet_kodu(temiz)
        govde = DAVET_RE.sub("", temiz).strip()
        if not METIN_MIN <= len(govde) <= METIN_MAX:
            return await ctx.send(f"❌ Tanıtım yazısı {METIN_MIN} ile {METIN_MAX} karakter arasında olmalı.")
        kufur = getattr(v20(), "AI_KUFUR", None)
        if kufur is not None and kufur.search(govde):
            return await ctx.send("❌ Reklamda küfür/hakaret olamaz.")
        if kod:
            try:
                inv = await self.bot.fetch_invite(kod)
            except (discord.NotFound, discord.HTTPException):
                return await ctx.send("❌ Davet linki geçersiz ya da süresi dolmuş.")
            if not sahip and (inv.guild is None or inv.guild.id != ctx.guild.id):
                return await ctx.send("❌ Davet linki bu sunucuya ait olmalı (sadece kendi sunucunu reklam edebilirsin).")
            if inv.expires_at is not None:
                return await ctx.send("❌ Süreli davet linki kullanma; süresiz bir davet linki ver (reklam uzun süre görünür kalır).")
            url = f"https://discord.gg/{kod}"
        else:
            if not ctx.guild.me.guild_permissions.create_instant_invite:
                return await ctx.send("❌ Davet linki yazmadın ve davet oluşturma yetkim yok. Reklama süresiz bir davet linki ekle.")
            try:
                inv = await ctx.channel.create_invite(max_age=0, max_uses=0, unique=False, reason="Sunucu reklamı")
            except (discord.Forbidden, discord.HTTPException):
                return await ctx.send("❌ Davet oluşturamadım. Reklama süresiz bir davet linki ekle.")
            url = inv.url
        hedef_listesi = hedefler(self.bot, haric_gid=ctx.guild.id)
        if not hedef_listesi:
            return await ctx.send("📭 Reklam gönderebileceğim uygun bir sunucu/kanal bulamadım.")
        g = ctx.guild
        e = discord.Embed(title=f"📢 {g.name}", description=govde, color=0x5865F2, url=url)
        if g.icon:
            e.set_thumbnail(url=g.icon.url)
        e.add_field(name="👥 Üye", value=f"{g.member_count:,}".replace(",", "."), inline=True)
        e.add_field(name="🔗 Katıl", value=url, inline=True)
        e.set_footer(text="📢 Reklam • Reklam görmek istemiyorsan: td!reklamkanal kapat")
        onay = OnayGorunumu(uid)
        onay.mesaj = await ctx.send(f"👀 Önizleme — **{len(hedef_listesi)} sunucuya** gönderilecek. Onaylıyor musun?" +
                                    ("" if sahip else "\n⚠️ Günlük hakkın onayla birlikte harcanır."), embed=e, view=onay)
        await onay.wait()
        if onay.sonuc is not True:
            return
        async with G["kilit"]:
            if not sahip:
                if time.time() - veri["son"].get(str(uid), 0) < REKLAM_BEKLEME:
                    return await ctx.send("⏳ Reklam hakkın zaten kullanıldı.")
                veri["son"][str(uid)] = time.time()
                isaretle()
        ok, hata_sayi, mesajlar = await yayinla(e, hedefler(self.bot, haric_gid=ctx.guild.id))
        if ok == 0 and not sahip:
            veri["son"].pop(str(uid), None)                      # hiçbir yere gitmediyse hak yanmasın
        veri["sayac"] += 1
        rid = str(veri["sayac"])
        veri["kayit"][rid] = {"uid": uid, "gid": g.id, "ad": g.name[:60], "zaman": int(time.time()), "mesajlar": mesajlar}
        for eski in sorted(veri["kayit"], key=int)[:-KAYIT_SAKLA]:
            veri["kayit"].pop(eski, None)
        kaydet()
        await ctx.send(f"✅ Reklam yayınlandı: **{ok}** sunucuya gönderildi" + (f", {hata_sayi} sunucuya gönderilemedi." if hata_sayi else "."))
        if not sahip and v29() is not None:
            await v29().sahibe_dm(self.bot, discord.Embed(
                title="📢 Reklam yayınlandı", color=0x5865F2,
                description=f"**{discord.utils.escape_markdown(g.name)}** (`{g.id}`) • <@{uid}> (`{uid}`)\n"
                            f"{ok} sunucuya gitti.\n\n{govde[:600]}\n\nSilmek için: `td!reklamsil {rid}`"))

    @commands.command(name="reklamduyuru", usage="<duyuru yazısı>")
    @commands.is_owner()
    async def reklamduyuru(self, ctx, *, metin: str = ""):
        """📣 (Bot sahibi) Botun bulunduğu tüm sunuculara (en aktif sohbet kanalına) duyuru (ya da kendi reklamın) gönder"""
        metin = metin.strip().replace("@everyone", "everyone").replace("@here", "here")
        if not metin:
            return await ctx.send("📣 Kullanım: `td!reklamduyuru <yazı>` — botun bulunduğu tüm sunucuların en aktif sohbet kanalına gider.")
        if len(metin) > 1800:
            return await ctx.send("❌ Duyuru en fazla 1800 karakter olabilir.")
        hedef_listesi = hedefler(self.bot)
        toplam = len(self.bot.guilds)
        if not hedef_listesi:
            return await ctx.send("📭 Duyuru gönderebileceğim uygun bir sunucu/kanal bulamadım.")
        e = discord.Embed(title="📣 THEDLAXBOT Duyuru", description=metin, color=0xF1C40F)
        e.set_footer(text="Bot sahibinden duyuru • Almak istemiyorsan: td!reklamkanal kapat")
        onay = OnayGorunumu(ctx.author.id)
        onay.mesaj = await ctx.send(f"👀 Önizleme — **{len(hedef_listesi)}/{toplam} sunucuya** gönderilecek. Onaylıyor musun?", embed=e, view=onay)
        await onay.wait()
        if onay.sonuc is not True:
            return
        ok, hata_sayi, mesajlar = await yayinla(e, hedefler(self.bot))
        veri["sayac"] += 1
        rid = str(veri["sayac"])
        veri["kayit"][rid] = {"uid": ctx.author.id, "gid": getattr(ctx.guild, "id", 0), "ad": "📣 Duyuru", "zaman": int(time.time()), "mesajlar": mesajlar}
        for eski in sorted(veri["kayit"], key=int)[:-KAYIT_SAKLA]:
            veri["kayit"].pop(eski, None)
        kaydet()
        await ctx.send(f"✅ Duyuru **{ok}/{toplam}** sunucuya ulaştı • {hata_sayi} sunucuya gönderilemedi • "
                       f"{toplam - len(hedef_listesi)} sunucuda uygun kanal yok ya da reklamı kapatmış.\nSilmek için: `td!reklamsil {rid}`")

    @commands.command(name="reklamsil", usage="[reklam ID]")
    @commands.is_owner()
    async def reklamsil(self, ctx, rid: str = ""):
        """🗑️ (Bot sahibi) Bir reklamı tüm sunuculardan sil"""
        if not rid:
            if not veri["kayit"]:
                return await ctx.send("📭 Kayıtlı reklam yok.")
            satir = [f"`{r}` — **{k['ad']}** • <@{k['uid']}> • <t:{k['zaman']}:R> • {len(k['mesajlar'])} mesaj"
                     for r, k in sorted(veri["kayit"].items(), key=lambda x: -int(x[0]))[:10]]
            return await ctx.send("📢 **Son reklamlar**\n" + "\n".join(satir) + "\nSilmek için: `td!reklamsil <ID>`",
                                  allowed_mentions=discord.AllowedMentions.none())
        k = veri["kayit"].get(rid)
        if not k:
            return await ctx.send("❌ Bu ID'de reklam yok. `td!reklamsil` ile listele.")
        silinen = 0
        for cid, mid in k["mesajlar"]:
            ch = self.bot.get_channel(cid)
            if ch is None:
                continue
            try:
                await ch.get_partial_message(mid).delete()
                silinen += 1
            except (discord.Forbidden, discord.NotFound, discord.HTTPException):
                pass
            await asyncio.sleep(0.5)
        veri["kayit"].pop(rid, None)
        kaydet()
        await ctx.send(f"🗑️ Reklam `{rid}` silindi: {silinen}/{len(k['mesajlar'])} mesaj kaldırıldı.")


async def kur(bot, g):
    G["g"] = g
    G["kilit"] = asyncio.Lock()
    yukle()
    await bot.add_cog(V41Cog(bot))
    bot._v41_kayit = asyncio.create_task(kaydet_dongusu())
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["📢 Sunucu Reklamı (v4.1)"] = [
            "`reklamkanal [#kanal|ac|kapat]` Reklam kanalını göster/elle seç/kapat; ayarlamazsan otomatik en aktif sohbet kanalı (Sunucuyu Yönet)",
            "`reklam <yazı + davet linki>` Sunucunu reklam et: sadece Ultra üyeler ve bot sahibi, günde 1",
            "`reklamduyuru <yazı>` Botun bulunduğu tüm sunuculara (en aktif sohbet kanalına) duyuru gönder (bot sahibi)",
            "`reklamsil [ID]` Reklamı/duyuruyu tüm sunuculardan sil (bot sahibi)",
        ]
