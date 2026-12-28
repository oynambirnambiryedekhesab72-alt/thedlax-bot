# -*- coding: utf-8 -*-
"""
THEDLAX BOT v2.4 - Kayıt sistemi

Akış:
  1) Yeni gelen kayıt kanalına yazar (ya da bot onu karşılar). Bot soruları SIRAYLA, düz yazıyla sorar (buton yok).
  2) Üye cevabı normal mesaj olarak yazar. Bot cevabı kaydeder ve (gizli kalsın diye) mesajı siler.
  3) Tüm sorular bitince cevaplar yetkililere DM ile gider; mesajda ✅ Onayla / ❌ Reddet butonları vardır.
  4) Onaylanınca üyeye "Kayıtlı" rolü verilir, tüm kanallar görünür. Kayıtsızlar sadece kayıt kanalını ve
     kayıtsız sohbet kanalını görür.

Komutlar (yönetici): kayitkur, kayityetkili, kayitsoru, kayitlog, kayitkilitle, kayitkilidiac, kayitsistem,
                     kayitdurum, kayitonay, kayitred      Üye: kayit
Gerekli bot yetkileri: Rolleri Yönet, Kanalları Yönet, Mesajları Yönet, Mesaj Gönder, Embed Bağlantıları.
Botun rolü, Kayıtlı / Kayıtsız rollerinin ÜSTÜNDE olmalı.
"""
import os
import re
import json
import time
import asyncio
import datetime
import traceback

import discord
from discord.ext import commands

DOSYA = "veri_v24.json"
NO_PING = discord.AllowedMentions.none()
OTURUM_SURESI = 15 * 60          # bu kadar süre cevap yazılmazsa oturum kapanır
RED_BEKLEME = 5 * 60             # reddedilen tekrar başvurmadan önce bekler
MAX_CEVAP = 400
MAX_SORU = 10
MAX_YETKILI_DM = 25

VARSAYILAN_SORULAR = [
    "Adın ya da takma adın ne?",
    "Sunucuya nereden geldin? (arkadaş daveti, link, başka bir yer...)",
    "Sunucuda ne yapmayı düşünüyorsun?",
    "Kuralları okudun ve kabul ediyor musun? (evet / hayır)",
]
VARSAYILAN = {
    "aktif": True, "kanal": None, "sohbet": None, "kayitsiz": None, "kayitli": None, "log": None,
    "yetkili_roller": [], "yetkili_uyeler": [], "sorular": None, "kilit": False,
    "buton": False, "panel": None,
}

veri = {"sunucu": {}, "bekleyen": {}, "ret": {}}


def yukle():
    if os.path.exists(DOSYA):
        try:
            with open(DOSYA, encoding="utf-8") as f:
                veri.update(json.load(f))
        except (OSError, ValueError) as e:
            print(f"v24 verisi okunamadı: {e!r}")
    for k in ("sunucu", "bekleyen", "ret"):
        veri.setdefault(k, {})


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
    except OSError as e:
        print(f"v24 verisi kaydedilemedi: {e!r}")


def ayar(gid):
    d = veri["sunucu"].setdefault(str(gid), {})
    for k, v in VARSAYILAN.items():
        if k not in d:
            d[k] = list(v) if isinstance(v, list) else v
    if d["sorular"] is None:
        d["sorular"] = list(VARSAYILAN_SORULAR)
    return d


def emb(baslik, aciklama="", renk=0x5865F2):
    return discord.Embed(title=baslik, description=aciklama, color=renk)


# ======================================================================
# Yetkili DM / log butonları (bot yeniden başlasa da çalışır)
# ======================================================================
class KararButon(discord.ui.DynamicItem[discord.ui.Button], template=r"td24:(?P<islem>ok|no):(?P<gid>\d+):(?P<uid>\d+)"):
    def __init__(self, islem, gid, uid):
        onay = islem == "ok"
        super().__init__(discord.ui.Button(
            label="Onayla" if onay else "Reddet", emoji="✅" if onay else "❌",
            style=discord.ButtonStyle.success if onay else discord.ButtonStyle.danger,
            custom_id=f"td24:{islem}:{gid}:{uid}"))
        self.islem, self.gid, self.uid = islem, gid, uid

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["islem"], int(match["gid"]), int(match["uid"]))

    async def callback(self, interaction):
        cog = interaction.client.get_cog("V24")
        if cog is None:
            return await interaction.response.send_message("❌ Kayıt modülü şu an çalışmıyor.", ephemeral=True)
        await cog.karar(interaction, self.gid, self.uid, self.islem == "ok")


def karar_gorunumu(gid, uid):
    v = discord.ui.View(timeout=None)
    v.add_item(KararButon("ok", gid, uid))
    v.add_item(KararButon("no", gid, uid))
    return v


class KayitBaslaButon(discord.ui.DynamicItem[discord.ui.Button], template=r"td24:basla"):
    """Kayıt kanalındaki 'Doğrula' butonu (bot yeniden başlasa da çalışır)."""

    def __init__(self):
        super().__init__(discord.ui.Button(
            label="Doğrula", emoji="✅", style=discord.ButtonStyle.success, custom_id="td24:basla"))

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls()

    async def callback(self, interaction):
        cog = interaction.client.get_cog("V24")
        if cog is None:
            return await interaction.response.send_message("❌ Kayıt modülü şu an çalışmıyor.", ephemeral=True)
        try:
            await cog.buton_basla(interaction)
        except Exception:
            traceback.print_exc()
            mesaj = "❌ Bir hata oldu, tekrar dene. Sürerse bir yetkiliye haber ver."
            try:
                if interaction.response.is_done():
                    await interaction.followup.send(mesaj, ephemeral=True)
                else:
                    await interaction.response.send_message(mesaj, ephemeral=True)
            except discord.HTTPException:
                pass


class KayitModal(discord.ui.Modal):
    """Kayıt sorularını yazı kutuları olarak açar (Discord sınırı: bir pencerede en fazla 5 soru)."""

    def __init__(self, cog, sorular, bas, onceki):
        parca = sorular[bas:bas + 5]
        sayfa_sayi = (len(sorular) + 4) // 5
        baslik = "📝 Kayıt Soruları" if sayfa_sayi == 1 else f"📝 Kayıt Soruları ({bas // 5 + 1}/{sayfa_sayi})"
        super().__init__(title=baslik[:45], timeout=900)
        self.cog, self.sorular, self.bas, self.onceki = cog, sorular, bas, onceki
        self.kutular = []
        for i, soru in enumerate(parca, bas + 1):
            etiket = f"{i}. {soru}"
            kutu = discord.ui.TextInput(
                label=etiket[:45], placeholder=(soru[:100] if len(etiket) > 45 else "Cevabını yaz"),
                style=discord.TextStyle.paragraph, required=True, max_length=MAX_CEVAP)
            self.kutular.append(kutu)
            self.add_item(kutu)

    async def on_submit(self, interaction):
        cevaplar = self.onceki + [(k.value or "").strip()[:MAX_CEVAP] or "-" for k in self.kutular]
        kalan = self.bas + 5
        if kalan < len(self.sorular):
            return await interaction.response.send_message(
                "✅ İlk kısım tamam! Kalan sorular için **Devam et** butonuna bas.",
                view=KayitDevamView(self.cog, self.sorular, kalan, cevaplar), ephemeral=True)
        await self.cog.modal_bitir(interaction, self.sorular, cevaplar)

    async def on_error(self, interaction, error):
        traceback.print_exception(type(error), error, error.__traceback__)
        mesaj = "❌ Başvurun gönderilirken bir hata oldu, tekrar dene. Sürerse bir yetkiliye haber ver."
        try:
            if interaction.response.is_done():
                await interaction.followup.send(mesaj, ephemeral=True)
            else:
                await interaction.response.send_message(mesaj, ephemeral=True)
        except discord.HTTPException:
            pass


class KayitDevamView(discord.ui.View):
    """5'ten fazla soru varsa ikinci pencereyi açan geçici buton (sadece soran kişi görür)."""

    def __init__(self, cog, sorular, bas, onceki):
        super().__init__(timeout=900)
        self.cog, self.sorular, self.bas, self.onceki = cog, sorular, bas, onceki

    @discord.ui.button(label="Devam et", emoji="➡️", style=discord.ButtonStyle.primary)
    async def devam(self, interaction, button):
        await interaction.response.send_modal(KayitModal(self.cog, self.sorular, self.bas, self.onceki))


# ======================================================================
# Ana cog
# ======================================================================
class V24(commands.Cog):
    def __init__(self, bot, g):
        self.bot, self.g = bot, g
        self.oturum = {}          # {(sunucu, kullanıcı): {"i", "sorular", "cevaplar", "son", "soru_id", "kanal"}}
        self.gorev = None

    def cog_unload(self):
        if self.gorev:
            self.gorev.cancel()

    # ------------------------------------------------------------------ yardımcılar
    def yetkili_mi(self, uye):
        a = ayar(uye.guild.id)
        if uye.guild_permissions.administrator or uye.guild_permissions.manage_roles:
            return True
        if uye.id in a["yetkili_uyeler"]:
            return True
        return any(r.id in a["yetkili_roller"] for r in uye.roles)

    @staticmethod
    async def sil_mesaj(m):
        try:
            await m.delete()
        except discord.HTTPException:
            pass

    @staticmethod
    async def sil_id(kanal, mid):
        if not mid:
            return
        try:
            await kanal.get_partial_message(mid).delete()
        except discord.HTTPException:
            pass

    async def gecici(self, kanal, metin, sure=8):
        try:
            await kanal.send(metin, delete_after=sure, allowed_mentions=discord.AllowedMentions(users=True))
        except discord.HTTPException:
            pass

    # ------------------------------------------------------------------ soru sorma akışı
    async def oturum_baslat(self, uye, kanal, karsilama=True):
        a = ayar(uye.guild.id)
        anahtar = (uye.guild.id, uye.id)
        eski = self.oturum.pop(anahtar, None)
        if eski:
            await self.sil_id(kanal, eski.get("soru_id"))
        sorular = list(a["sorular"])
        if not sorular:
            return
        self.oturum[anahtar] = {"i": 0, "sorular": sorular, "cevaplar": [], "son": time.time(), "soru_id": None}
        if karsilama:
            await self.gecici(kanal, f"👋 Hoş geldin {uye.mention}! Sunucuya girmek için birkaç soruya cevap vermen gerekiyor. "
                                     f"Cevapları **normal mesaj olarak** buraya yaz, ben sırayla soracağım.", sure=60)
        await self.soru_sor(uye, kanal)

    async def soru_sor(self, uye, kanal):
        s = self.oturum.get((uye.guild.id, uye.id))
        if s is None:
            return
        try:
            msg = await kanal.send(f"{uye.mention} **{s['i'] + 1}/{len(s['sorular'])}** • {s['sorular'][s['i']]}",
                                   allowed_mentions=discord.AllowedMentions(users=[uye]))
            s["soru_id"] = msg.id
        except discord.HTTPException:
            self.oturum.pop((uye.guild.id, uye.id), None)

    async def cevap_isle(self, m, s):
        metin = m.content.strip()
        await self.sil_mesaj(m)                       # cevap başkalarına görünmesin
        if not metin:
            return await self.gecici(m.channel, f"{m.author.mention} lütfen cevabı yazı olarak gönder.")
        s["cevaplar"].append(metin[:MAX_CEVAP])
        s["son"] = time.time()
        await self.sil_id(m.channel, s["soru_id"])
        s["i"] += 1
        if s["i"] < len(s["sorular"]):
            await self.soru_sor(m.author, m.channel)
        else:
            await self.bitir(m.author, m.channel, s)

    async def bitir(self, uye, kanal, s):
        guild = uye.guild
        self.oturum.pop((guild.id, uye.id), None)
        anahtar = f"{guild.id}:{uye.id}"
        kayit = {"gid": guild.id, "uid": uye.id, "sorular": s["sorular"], "cevaplar": s["cevaplar"],
                 "zaman": time.time(), "dmler": [], "log_mesaj": None}
        veri["bekleyen"][anahtar] = kayit
        kaydet()
        try:
            await kanal.send(f"✅ {uye.mention} cevapların **yetkililere iletildi**. Onaylanınca sunucunun tüm kanalları açılacak, "
                             f"sana DM ile haber vereceğim. ⏳", delete_after=45, allowed_mentions=discord.AllowedMentions(users=[uye]))
        except discord.HTTPException:
            pass
        ulasti = await self.yetkililere_gonder(guild, kayit)
        if ulasti == 0:
            veri["bekleyen"].pop(anahtar, None)           # kimseye ulaşmadıysa başvuru kilitli kalmasın
            kaydet()
            await self.gecici(kanal, "⚠️ Yetkililere ulaşılamadı, lütfen bir yetkiliye haber ver ve tekrar dene.", 20)

    # ------------------------------------------------------------------ yetkililere gönderme
    def basvuru_embed(self, guild, kayit, durum=None, renk=0x5865F2):
        uid = kayit["uid"]
        uye = guild.get_member(uid)
        e = discord.Embed(title="📝 Yeni kayıt başvurusu" if not durum else "📝 Kayıt başvurusu", color=renk,
                          timestamp=datetime.datetime.fromtimestamp(kayit["zaman"], tz=datetime.timezone.utc))
        e.add_field(name="Kullanıcı", value=f"<@{uid}>\n`{uid}`", inline=True)
        if uye is not None:
            e.add_field(name="Hesap", value=f"Açıldı: <t:{int(uye.created_at.timestamp())}:R>", inline=True)
            e.set_thumbnail(url=uye.display_avatar.url)
        n = max(1, len(kayit["cevaplar"]))
        pay = max(100, min(1024, 4600 // n - 110))          # embed toplam sınırı (6000) aşılmasın
        for i, (soru, cevap) in enumerate(zip(kayit["sorular"], kayit["cevaplar"]), 1):
            e.add_field(name=f"{i}. {soru}"[:100], value=(cevap or "-")[:pay], inline=False)
        if durum:
            e.add_field(name="Sonuç", value=durum, inline=False)
        e.set_footer(text=f"Sunucu: {guild.name}")
        return e

    async def basvuru_kanali_hazirla(self, guild, kategori=None):
        """Başvuruların düşeceği gizli kanalı hazırlar (DM kapalıysa bile başvuru kaybolmasın)."""
        a = ayar(guild.id)
        var = guild.get_channel(a["log"]) if a["log"] else None
        if var is not None:
            return var
        PO = discord.PermissionOverwrite
        ow = {guild.default_role: PO(view_channel=False),
              guild.me: PO(view_channel=True, send_messages=True, embed_links=True, read_message_history=True)}
        for rid in a["yetkili_roller"]:
            r = guild.get_role(rid)
            if r is not None:
                ow[r] = PO(view_channel=True, send_messages=True, read_message_history=True)
        for uid in a["yetkili_uyeler"]:
            m = guild.get_member(uid)
            if m is not None:
                ow[m] = PO(view_channel=True, send_messages=True, read_message_history=True)
        try:
            kanal = await guild.create_text_channel("kayıt-başvuruları", category=kategori, overwrites=ow,
                                                    reason="Kayıt başvuruları kanalı")
        except discord.HTTPException:
            return None
        a["log"], a["log_oto"] = kanal.id, True
        kaydet()
        return kanal

    async def yetkililere_gonder(self, guild, kayit):
        a = ayar(guild.id)
        alicilar = {}
        for rid in a["yetkili_roller"]:
            rol = guild.get_role(rid)
            if rol is not None:
                for m in rol.members:
                    if not m.bot:
                        alicilar[m.id] = m
        for uid in a["yetkili_uyeler"]:
            m = guild.get_member(uid)
            if m is not None and not m.bot:
                alicilar[m.id] = m
        sahip = guild.owner or guild.get_member(guild.owner_id)       # sunucu sahibine her zaman bildirim gider
        if sahip is not None and not sahip.bot:
            alicilar = {sahip.id: sahip, **alicilar}
        embed = self.basvuru_embed(guild, kayit)
        ulasti = 0
        for m in list(alicilar.values())[:MAX_YETKILI_DM]:
            try:
                dm = await m.send(embed=embed, view=karar_gorunumu(guild.id, kayit["uid"]))
                kayit["dmler"].append([m.id, dm.channel.id, dm.id])
                ulasti += 1
            except discord.HTTPException:
                pass
            await asyncio.sleep(0.4)
        log = guild.get_channel(a["log"]) if a["log"] else None
        if log is None and ulasti == 0:                       # kimsenin DM'i açık değilse gizli başvuru kanalı açılır
            log = await self.basvuru_kanali_hazirla(guild)
        if log is not None:                                   # log kanalı varsa oraya da düşer (DM kapalıysa yedek)
            try:
                msg = await log.send(embed=embed, view=karar_gorunumu(guild.id, kayit["uid"]))
                kayit["log_mesaj"] = [log.id, msg.id]
                ulasti += 1
            except discord.HTTPException:
                pass
        kaydet()
        return ulasti

    async def karar(self, interaction, gid, uid, onay):
        guild = self.bot.get_guild(gid)
        if guild is None:
            return await interaction.response.send_message("❌ Sunucuyu bulamadım.", ephemeral=True)
        yetkili = guild.get_member(interaction.user.id)
        if yetkili is None or not self.yetkili_mi(yetkili):
            return await interaction.response.send_message("❌ Bu başvuruyu sonuçlandırma yetkin yok.", ephemeral=True)
        anahtar = f"{gid}:{uid}"
        kayit = veri["bekleyen"].get(anahtar)
        if kayit is None:
            return await interaction.response.send_message("Bu başvuru zaten sonuçlandırılmış.", ephemeral=True)
        await interaction.response.defer()                    # 3 sn sınırına takılmamak için hemen
        a = ayar(gid)
        uye = guild.get_member(uid)
        if uye is None:
            durum, renk = "⚠️ Üye sunucudan ayrılmış", 0x99AAB5
        elif onay:
            kayitli, kayitsiz = guild.get_role(a["kayitli"]), guild.get_role(a["kayitsiz"])
            try:
                if kayitli is not None:
                    await uye.add_roles(kayitli, reason=f"Kayıt onayı: {yetkili}")
                if kayitsiz is not None and kayitsiz in uye.roles:
                    await uye.remove_roles(kayitsiz, reason=f"Kayıt onayı: {yetkili}")
            except discord.HTTPException:
                return await interaction.followup.send(
                    "⚠️ Rolü veremedim. Botun rolü, Kayıtlı/Kayıtsız rollerinin **üstünde** olmalı. Düzeltip tekrar dene.", ephemeral=True)
            durum, renk = f"✅ **{yetkili.display_name}** onayladı", 0x57F287
        else:
            durum, renk = f"❌ **{yetkili.display_name}** reddetti", 0xED4245
            veri["ret"][anahtar] = time.time()
        veri["bekleyen"].pop(anahtar, None)
        if uye is not None:                                   # istatistik: onay/red, bekleme süresi, yetkili başına karar
            st = a.setdefault("ist", {})
            anah = "onay" if onay else "red"
            st[anah] = st.get(anah, 0) + 1
            st["bekleme"] = st.get("bekleme", 0) + max(0, time.time() - kayit.get("zaman", time.time()))
            y = st.setdefault("yetkili", {})
            y[str(yetkili.id)] = y.get(str(yetkili.id), 0) + 1
        kaydet()
        sonuc = self.basvuru_embed(guild, kayit, durum, renk)
        try:
            await interaction.edit_original_response(embed=sonuc, view=None)
        except discord.HTTPException:
            pass
        await self.diger_mesajlari_guncelle(guild, kayit, sonuc, interaction.message.id if interaction.message else None)
        if uye is not None:
            try:
                if onay:
                    await uye.send(f"🎉 **{guild.name}** kaydın onaylandı! Artık sunucunun tüm kanallarını görebilirsin.")
                else:
                    await uye.send(f"😕 **{guild.name}** kayıt başvurun reddedildi. İstersen birkaç dakika sonra kayıt kanalına yazıp "
                                   f"yeniden başvurabilirsin ya da bir yetkiliyle konuş.")
            except discord.HTTPException:
                pass
        log = guild.get_channel(a["log"]) if a["log"] else None
        if log is not None and kayit.get("log_mesaj") is None:
            try:
                await log.send(f"{durum} → <@{uid}>", allowed_mentions=NO_PING)
            except discord.HTTPException:
                pass

    async def diger_mesajlari_guncelle(self, guild, kayit, sonuc, tiklanan_id):
        hedefler = [(cid, mid) for _, cid, mid in kayit.get("dmler", [])]
        if kayit.get("log_mesaj"):
            hedefler.append(tuple(kayit["log_mesaj"]))
        for cid, mid in hedefler:
            if mid == tiklanan_id:
                continue
            try:
                kanal = self.bot.get_channel(cid) or await self.bot.fetch_channel(cid)
                await kanal.get_partial_message(mid).edit(embed=sonuc, view=None)
            except discord.HTTPException:
                pass

    # ------------------------------------------------------------------ olaylar
    @commands.Cog.listener()
    async def on_member_join(self, uye):
        a = ayar(uye.guild.id)
        if not a["aktif"] or uye.bot or not a["kanal"]:
            return
        kanal = uye.guild.get_channel(a["kanal"])
        if kanal is None:
            return
        rol = uye.guild.get_role(a["kayitsiz"]) if a["kayitsiz"] else None
        if rol is not None:
            try:
                await uye.add_roles(rol, reason="Kayıtsız üye")
            except discord.HTTPException:
                pass
        await asyncio.sleep(1)
        if a.get("buton"):
            return await self.gecici(kanal, f"👋 Hoş geldin {uye.mention}! Sunucuya girmek için bu kanaldaki "
                                            f"**✅ Doğrula** butonuna basıp soruları cevapla.", sure=60)
        await self.oturum_baslat(uye, kanal)

    @commands.Cog.listener()
    async def on_member_remove(self, uye):
        self.oturum.pop((uye.guild.id, uye.id), None)

    @commands.Cog.listener()
    async def on_message(self, m):
        if m.author.bot or m.guild is None or not isinstance(m.author, discord.Member):
            return
        a = ayar(m.guild.id)
        if not a["aktif"] or not a["kanal"] or m.channel.id != a["kanal"]:
            return
        if m.content.lower().startswith(("td!", "td/", "/")):
            return
        uye = m.author
        if self.yetkili_mi(uye):
            return
        kayitli = m.guild.get_role(a["kayitli"]) if a["kayitli"] else None
        if kayitli is not None and kayitli in uye.roles:
            return
        anahtar = f"{m.guild.id}:{uye.id}"
        if anahtar in veri["bekleyen"]:
            await self.sil_mesaj(m)
            return await self.gecici(m.channel, f"{uye.mention} başvurun yetkililer tarafından inceleniyor, lütfen bekle ⏳")
        bekle = RED_BEKLEME - (time.time() - veri["ret"].get(anahtar, 0))
        if bekle > 0:
            await self.sil_mesaj(m)
            return await self.gecici(m.channel, f"{uye.mention} yeniden başvurmak için **{int(bekle) // 60 + 1} dakika** beklemelisin.")
        if a.get("buton"):
            await self.sil_mesaj(m)
            return await self.gecici(m.channel, f"{uye.mention} kayıt olmak için bu kanaldaki **✅ Doğrula** butonuna bas.", 8)
        s = self.oturum.get((m.guild.id, uye.id))
        if s is None:
            await self.sil_mesaj(m)
            return await self.oturum_baslat(uye, m.channel)
        await self.cevap_isle(m, s)

    async def temizlik(self):
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            try:
                simdi = time.time()
                for anahtar, s in list(self.oturum.items()):
                    if simdi - s["son"] > OTURUM_SURESI:
                        self.oturum.pop(anahtar, None)
                        guild = self.bot.get_guild(anahtar[0])
                        kanal = guild.get_channel(ayar(guild.id)["kanal"]) if guild else None
                        if kanal is not None:
                            await self.sil_id(kanal, s.get("soru_id"))
                for k, t in list(veri["ret"].items()):
                    if simdi - t > RED_BEKLEME:
                        veri["ret"].pop(k, None)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                print(f"v24 temizlik hatası: {e!r}")
            await asyncio.sleep(60)

    # ------------------------------------------------------------------ komutlar
    @commands.hybrid_command(name="kayitkur", usage="[@kayıtsız_rol] [@kayıtlı_rol]")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def kayitkur(self, ctx, kayitsiz: discord.Role = None, kayitli: discord.Role = None):
        """📝 Kayıt sistemini kur: roller, kayıt ve kayıtsız sohbet kanalları"""
        g = ctx.guild
        a = ayar(g.id)
        m = await ctx.send("⏳ Kayıt sistemi kuruluyor...")
        try:
            kayitsiz = kayitsiz or g.get_role(a["kayitsiz"] or 0) or discord.utils.get(g.roles, name="Kayıtsız") \
                or await g.create_role(name="Kayıtsız", color=discord.Color.light_grey(), reason=f"{ctx.author} kayıt kurdu")
            kayitli = kayitli or g.get_role(a["kayitli"] or 0) or discord.utils.get(g.roles, name="Kayıtlı") \
                or await g.create_role(name="Kayıtlı", color=discord.Color.green(), reason=f"{ctx.author} kayıt kurdu")
            kanal = g.get_channel(a["kanal"] or 0)
            sohbet = g.get_channel(a["sohbet"] or 0)
            ben = discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True, read_message_history=True,
                                              embed_links=True)
            if kanal is None:
                kat = discord.utils.get(g.categories, name="📝 KAYIT") or await g.create_category("📝 KAYIT")
                kanal = await g.create_text_channel("kayıt", category=kat, reason=f"{ctx.author} kayıt kurdu", overwrites={
                    g.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True,
                                                                attach_files=False, embed_links=False, add_reactions=False),
                    kayitli: discord.PermissionOverwrite(view_channel=False),
                    g.me: ben})
            if sohbet is None:
                kat = kanal.category or discord.utils.get(g.categories, name="📝 KAYIT")
                sohbet = await g.create_text_channel("kayıtsız-sohbet", category=kat, reason=f"{ctx.author} kayıt kurdu", overwrites={
                    g.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
                    g.me: ben})
        except discord.Forbidden:
            return await m.edit(content="❌ Rol ya da kanal oluşturamadım. Bende **Rolleri Yönet** ve **Kanalları Yönet** yetkisi olmalı.")
        except discord.HTTPException as e:
            return await m.edit(content=f"❌ Kurulum hatası: `{str(e)[:150]}`")
        a.update({"kanal": kanal.id, "sohbet": sohbet.id, "kayitsiz": kayitsiz.id, "kayitli": kayitli.id, "aktif": True})
        kaydet()
        log_not = ""
        try:
            lk = await self.basvuru_kanali_hazirla(g, kanal.category)
            if lk is not None:
                log_not = f"📋 Başvuru kanalı: {lk.mention} (başvurular buraya da düşer)\n"
        except Exception:
            pass
        try:
            await self.panel_gonder(g, kanal)
            panel_not = "✅ Doğrula butonu kayıt kanalına konuldu"
        except discord.HTTPException:
            panel_not = "⚠️ Doğrula paneli gönderilemedi, `td!kayitpanel` ile tekrar dene"
        await m.edit(content=None, embed=emb(
            "✅ Kayıt sistemi kuruldu",
            f"📝 Kayıt kanalı: {kanal.mention}\n💬 Kayıtsız sohbet: {sohbet.mention}\n"
            f"🔴 Kayıtsız rolü: {kayitsiz.mention}\n🟢 Kayıtlı rolü: {kayitli.mention}\n{panel_not}\n{log_not}\n"
            "**Sıradaki adımlar:**\n"
            "1️⃣ `td!kayityetkili @yetkili_rolü` — başvurular kimlere DM gitsin (birden fazla kez kullanabilirsin)\n"
            "2️⃣ `td!kayitsoru liste` — soruları gör, `td!kayitsoru ekle <soru>` ile değiştir\n"
            "3️⃣ `td!kayitlog #kanal` — (isteğe bağlı) DM kapalı yetkililer için yedek kanal\n"
            "4️⃣ **`td!kayitkilitle evet`** — ❗ bunu yapmazsan yeni gelenler **tüm kanalları görür**. Kanalları kayıtsızlara kapatır, sorun olursa `td!kayitkontrol`\n\n"
            "⚠️ Botun rolünü sunucu ayarlarında **Kayıtlı ve Kayıtsız rollerinin üstüne** taşı.", 0x57F287))

    @commands.hybrid_command(name="kayityetkili", usage="@rol veya @kişi")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def kayityetkili(self, ctx, *, hedef: str = ""):
        """👮 Başvuruların DM ile gideceği yetkili rolü/kişiyi ekle ya da çıkar (tekrar yazınca çıkarır)"""
        a = ayar(ctx.guild.id)
        if hedef.strip():
            for rid in re.findall(r"<@&(\d+)>", hedef):
                rid = int(rid)
                if rid in a["yetkili_roller"]:
                    a["yetkili_roller"].remove(rid)
                else:
                    a["yetkili_roller"].append(rid)
                    kanal = ctx.guild.get_channel(a["kanal"] or 0)
                    rol = ctx.guild.get_role(rid)
                    if kanal is not None and rol is not None:       # yetkili rol kayıt kanalını görebilsin
                        try:
                            await kanal.set_permissions(rol, view_channel=True, send_messages=True, read_message_history=True)
                        except discord.HTTPException:
                            pass
                    lk = ctx.guild.get_channel(a["log"] or 0)
                    if lk is not None and rol is not None and a.get("log_oto"):
                        try:
                            await lk.set_permissions(rol, view_channel=True, send_messages=True, read_message_history=True)
                        except discord.HTTPException:
                            pass
            for uid in re.findall(r"<@!?(\d+)>", hedef):
                uid = int(uid)
                if uid in a["yetkili_uyeler"]:
                    a["yetkili_uyeler"].remove(uid)
                else:
                    a["yetkili_uyeler"].append(uid)
            kaydet()
        roller = ", ".join(f"<@&{r}>" for r in a["yetkili_roller"]) or "yok"
        uyeler = ", ".join(f"<@{u}>" for u in a["yetkili_uyeler"]) or "yok"
        await ctx.send(embed=emb("👮 Kayıt yetkilileri", f"**Roller:** {roller}\n**Kişiler:** {uyeler}\n\n"
                                 "Başvurular bunlara **DM ile** gider (DM'leri kapalıysa log kanalına düşer). "
                                 "Eklemek/çıkarmak için `td!kayityetkili @rol`", 0x5865F2), allowed_mentions=NO_PING)

    @commands.hybrid_command(name="kayitsoru", usage="liste | ekle <soru> | sil <no> | sifirla")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def kayitsoru(self, ctx, islem: str = "liste", *, metin: str = ""):
        """❓ Kayıt sorularını yönet"""
        a = ayar(ctx.guild.id)
        islem = islem.lower()
        if islem == "ekle":
            if not metin.strip():
                return await ctx.send("Kullanım: `td!kayitsoru ekle Soru metni`")
            if len(a["sorular"]) >= MAX_SORU:
                return await ctx.send(f"❌ En fazla {MAX_SORU} soru olabilir.")
            a["sorular"].append(metin.strip()[:200])
        elif islem == "sil":
            if not metin.strip().isdigit() or not 1 <= int(metin) <= len(a["sorular"]):
                return await ctx.send("Kullanım: `td!kayitsoru sil <numara>` (numarayı `td!kayitsoru liste` ile gör)")
            a["sorular"].pop(int(metin) - 1)
        elif islem == "sifirla":
            a["sorular"] = list(VARSAYILAN_SORULAR)
        elif islem != "liste":
            return await ctx.send("Kullanım: `kayitsoru liste | ekle <soru> | sil <no> | sifirla`")
        kaydet()
        await ctx.send(embed=emb("❓ Kayıt soruları", "\n".join(f"**{i}.** {s}" for i, s in enumerate(a["sorular"], 1)) or "_Soru yok, kayıt çalışmaz._", 0x5865F2))

    @commands.hybrid_command(name="kayitlog", usage="[#kanal]")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def kayitlog(self, ctx, kanal: discord.TextChannel = None):
        """📋 Başvuruların ve kararların düşeceği log kanalı (kanal yazmazsan kapatır)"""
        a = ayar(ctx.guild.id)
        a["log"] = kanal.id if kanal else None
        a["log_oto"] = False
        kaydet()
        await ctx.send(f"✅ Kayıt logu {kanal.mention} kanalında." if kanal else "✅ Kayıt log kanalı kapatıldı.")

    @commands.hybrid_command(name="kayitkilitle", usage="evet")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def kayitkilitle(self, ctx, onay: str = ""):
        """🔒 Kayıtsızlara tüm kanalları kapat (mevcut üyelere Kayıtlı rolü verilir)"""
        g = ctx.guild
        a = ayar(g.id)
        kayitli, kayitsiz = g.get_role(a["kayitli"] or 0), g.get_role(a["kayitsiz"] or 0)
        if not (a["kanal"] and kayitli and kayitsiz):
            return await ctx.send("❌ Önce `td!kayitkur` ile kurulumu yap.")
        if onay.lower() != "evet":
            return await ctx.send(embed=emb(
                "🔒 Kilitleme — emin misin?",
                f"Bu işlem şunu yapar:\n"
                f"• **Şu an sunucudaki herkese** {kayitli.mention} rolü verilir (kanalları görmeye devam etsinler)\n"
                f"• `@everyone` için **Kanalları Gör** yetkisi kapatılır, {kayitli.mention} için açılır\n"
                f"• Yeni gelenler sadece kayıt ve kayıtsız sohbet kanalını görür\n\n"
                f"Üye sayısına göre birkaç dakika sürebilir. Onaylıyorsan: `td!kayitkilitle evet`\n"
                f"Geri almak için: `td!kayitkilidiac`", 0xFEE75C))
        m = await ctx.send("⏳ Mevcut üyelere Kayıtlı rolü veriliyor...")
        uyeler = [u for u in g.members if not u.bot and kayitli not in u.roles and kayitsiz not in u.roles]
        verilen = 0
        for i, u in enumerate(uyeler, 1):
            try:
                await u.add_roles(kayitli, reason="Kayıt sistemi kilitlendi: mevcut üye")
                verilen += 1
            except discord.HTTPException:
                pass
            await asyncio.sleep(0.4)
            if i % 25 == 0:
                try:
                    await m.edit(content=f"⏳ Rol veriliyor... {i}/{len(uyeler)}")
                except discord.HTTPException:
                    pass
        try:
            p = g.default_role.permissions
            p.update(view_channel=False)
            await g.default_role.edit(permissions=p, reason=f"{ctx.author} kayıt kilidi")
            p2 = kayitli.permissions
            p2.update(view_channel=True, read_message_history=True)
            await kayitli.edit(permissions=p2, reason=f"{ctx.author} kayıt kilidi")
        except discord.HTTPException as e:
            return await m.edit(content=f"❌ Yetkileri değiştiremedim (`{str(e)[:120]}`). Botun yetkisi/rolü yetmiyor olabilir.")
        temizlenen = 0
        for c in g.channels:                                  # kanalda @everyone'a özel "görebilir" izni varsa kilidi deler
            if c.id in (a["kanal"], a["sohbet"]):
                continue
            ow = c.overwrites_for(g.default_role)
            if ow.view_channel is True:
                ow.view_channel = None
                try:
                    await c.set_permissions(g.default_role, overwrite=ow, reason="Kayıt kilidi")
                    temizlenen += 1
                except discord.HTTPException:
                    pass
                await asyncio.sleep(0.3)
        a["kilit"] = True
        kaydet()
        await m.edit(content=f"🔒 **Kilitlendi!** {verilen} mevcut üyeye {kayitli.mention} verildi. Artık kayıtsızlar sadece "
                             f"<#{a['kanal']}> ve <#{a['sohbet']}> kanallarını görür.")

    @commands.hybrid_command(name="kayitkilidiac")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def kayitkilidiac(self, ctx):
        """🔓 Kilidi kaldır: @everyone yine tüm kanalları görür"""
        g = ctx.guild
        a = ayar(g.id)
        try:
            p = g.default_role.permissions
            p.update(view_channel=True)
            await g.default_role.edit(permissions=p, reason=f"{ctx.author} kayıt kilidini kaldırdı")
        except discord.HTTPException as e:
            return await ctx.send(f"❌ Yetkiyi değiştiremedim: `{str(e)[:120]}`")
        a["kilit"] = False
        kaydet()
        await ctx.send("🔓 Kilit kaldırıldı. Herkes yine kanalları görebilir (kayıt soruları devam eder).")

    @commands.hybrid_command(name="kayitsistem", usage="ac | kapat")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def kayitsistem(self, ctx, durum: str = ""):
        """🔘 Kayıt sorularını aç/kapat (kilit ayrıdır)"""
        a = ayar(ctx.guild.id)
        if durum.lower() in ("ac", "aç"):
            a["aktif"] = True
        elif durum.lower() == "kapat":
            a["aktif"] = False
        else:
            return await ctx.send(f"Kayıt şu an **{'açık' if a['aktif'] else 'kapalı'}**. `td!kayitsistem ac` / `kapat`")
        kaydet()
        await ctx.send(f"✅ Kayıt sistemi **{'açıldı' if a['aktif'] else 'kapatıldı'}**.")

    @commands.hybrid_command(name="kayitsil", usage="evet")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def kayitsil(self, ctx, onay: str = ""):
        """🗑️ Kayıt sistemini tamamen kaldır: kayıt kanalları, kayıtsız/kayıtlı rolleri, kilit"""
        g = ctx.guild
        a = ayar(g.id)
        kanallar = [c for c in (g.get_channel(a["kanal"] or 0), g.get_channel(a["sohbet"] or 0)) if c]
        roller = [r for r in (g.get_role(a["kayitsiz"] or 0), g.get_role(a["kayitli"] or 0)) if r and not r.is_default() and not r.managed]
        if not (kanallar or roller or a["kilit"]):
            return await ctx.send("ℹ️ Silinecek bir kayıt kurulumu yok.")
        if onay.lower() != "evet":
            return await ctx.send(embed=emb(
                "🗑️ Kayıt sistemi silinecek — emin misin?",
                "Bu işlem şunları yapar:\n"
                + (f"• Kilit varsa **önce kaldırılır** (kimse kanalları görmeden kalmaz)\n" if a["kilit"] else "")
                + ("• Kanallar silinir: " + ", ".join(c.mention for c in kanallar) + "\n" if kanallar else "")
                + ("• Roller silinir: " + ", ".join(r.mention for r in roller) + "\n" if roller else "")
                + "• Boş kalan **📝 KAYIT** kategorisi silinir\n"
                "• Bekleyen başvurular temizlenir\n\n"
                "⚠️ Roller/kanallar `kayitkur`'a **kendi verdiğin** olsa bile silinir. Bu işlem geri alınamaz.\n"
                "Onaylıyorsan: `td!kayitsil evet`", 0xED4245))
        m = await ctx.send("⏳ Kayıt sistemi kaldırılıyor...")
        rapor = []
        # 1) Önce kilidi aç: Kayıtlı rolü silinince kimse kanalları görmeden kalmasın
        if a["kilit"]:
            try:
                p = g.default_role.permissions
                p.update(view_channel=True)
                await g.default_role.edit(permissions=p, reason=f"{ctx.author} kayıt sistemini sildi")
                a["kilit"] = False
                kaydet()
                rapor.append("🔓 Kilit kaldırıldı")
            except discord.HTTPException as e:
                return await m.edit(content=f"❌ Kilidi kaldıramadım, güvenlik için **hiçbir şey silinmedi** (`{str(e)[:120]}`).")
        # 2) Kanallar
        kategoriler = {c.category for c in kanallar if c.category}
        silinen_kanal = 0
        for c in kanallar:
            try:
                await c.delete(reason=f"{ctx.author} kayıt sistemini sildi")
                silinen_kanal += 1
            except discord.HTTPException:
                rapor.append(f"⚠️ #{c.name} silinemedi")
            await asyncio.sleep(0.5)
        k_sayi = 0
        for kat in kategoriler:
            if kat.name == "📝 KAYIT" and not kat.channels:
                try:
                    await kat.delete(reason=f"{ctx.author} kayıt sistemini sildi")
                    k_sayi += 1
                except discord.HTTPException:
                    pass
        # 3) Roller
        silinen_rol = 0
        for r in roller:
            try:
                await r.delete(reason=f"{ctx.author} kayıt sistemini sildi")
                silinen_rol += 1
            except discord.HTTPException:
                rapor.append(f"⚠️ @{r.name} silinemedi (botun rolü bunun üstünde olmalı)")
            await asyncio.sleep(0.5)
        # 4) Veriyi temizle
        for k in [k for k, v in veri["bekleyen"].items() if v.get("gid") == g.id]:
            veri["bekleyen"].pop(k, None)
        for k in [k for k in self.oturum if k[0] == g.id]:
            self.oturum.pop(k, None)
        a.update({"kanal": None, "sohbet": None, "kayitsiz": None, "kayitli": None, "kilit": False, "aktif": False})
        kaydet()
        metin = (f"✅ **Kayıt sistemi kaldırıldı.**\n🗑️ {silinen_kanal} kanal, {silinen_rol} rol"
                 + (f", {k_sayi} kategori" if k_sayi else "") + " silindi.\n"
                 + ("\n".join(rapor) + "\n" if rapor else "")
                 + "Yeniden kurmak için `td!kayitkur`.")
        try:
            await m.edit(content=metin)
        except discord.HTTPException:
            try:                                   # komutun yazıldığı kanal silinmiş olabilir
                await ctx.author.send(metin)
            except discord.HTTPException:
                pass

    @commands.hybrid_command(name="kayitkontrol")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def kayitkontrol(self, ctx):
        """🔍 Yeni gelenler neden kanalları görüyor? Kilidi ve izinleri kontrol eder"""
        g = ctx.guild
        a = ayar(g.id)
        kayitli, kayitsiz = g.get_role(a["kayitli"] or 0), g.get_role(a["kayitsiz"] or 0)
        sorun = []
        if not (a["kanal"] and kayitli and kayitsiz):
            sorun.append("❌ Kayıt kurulu değil → `td!kayitkur`")
        if not a["kilit"]:
            sorun.append("🔓 **Kilit kapalı.** Yeni gelenler bu yüzden her kanalı görüyor → `td!kayitkilitle evet`")
        if g.default_role.permissions.administrator:
            sorun.append("🚨 @everyone rolünde **Yönetici** yetkisi açık!")
        if a["kilit"] and g.default_role.permissions.view_channel:
            sorun.append("⚠️ @everyone rolünde **Kanalları Gör** hâlâ açık → `td!kayitkilitle evet` tekrar yaz")
        if kayitsiz is not None:
            if kayitsiz.permissions.administrator or kayitsiz.permissions.view_channel:
                sorun.append(f"⚠️ {kayitsiz.mention} rolünde Yönetici/Kanalları Gör açık, kapat")
            if g.me.top_role <= kayitsiz or not g.me.guild_permissions.manage_roles:
                sorun.append(f"⚠️ Botun rolü {kayitsiz.mention} rolünün **üstünde** değil ya da Rolleri Yönet yok: yeni gelene rol verilemiyor")
        acik = [c.mention for c in g.channels
                if not isinstance(c, discord.CategoryChannel) and c.id not in (a["kanal"], a["sohbet"])
                and c.overwrites_for(g.default_role).view_channel is True]
        if acik and a["kilit"]:
            sorun.append("⚠️ Şu kanallarda @everyone'a özel görme izni var (kilidi deliyor): " + ", ".join(acik[:10]) + " → `td!kayitkilitle evet`")
        roller = [r.mention for r in g.roles if not r.is_default() and not r.managed and r != kayitli and r != kayitsiz
                  and (r.permissions.administrator or r.permissions.view_channel)]
        if roller and a["kilit"]:
            sorun.append("ℹ️ Şu rollerde Kanalları Gör açık, yeni üyeye otomatik rol (otorol) veriyorsan bunlardan biri olmasın: "
                         + ", ".join(roller[:10]))
        e = emb("🔍 Kayıt kontrolü", "\n".join(sorun) if sorun else "✅ Sorun bulunamadı. Kilit açık, izinler doğru.",
                0xED4245 if sorun else 0x57F287)
        await ctx.send(embed=e, allowed_mentions=NO_PING)

    @commands.hybrid_command(name="kayitistatistik")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def kayitistatistik(self, ctx):
        """📈 Kayıt istatistikleri: onay/red, ortalama bekleme, en aktif yetkililer"""
        g = ctx.guild
        st = ayar(g.id).get("ist") or {}
        onay, red = st.get("onay", 0), st.get("red", 0)
        toplam = onay + red
        if not toplam:
            return await ctx.send("📈 Henüz sonuçlanmış kayıt başvurusu yok.")
        dk, sn = divmod(int(st.get("bekleme", 0) / toplam), 60)
        sira = sorted((st.get("yetkili") or {}).items(), key=lambda x: -x[1])[:5]
        yet = "\n".join(f"**{i}.** <@{u}> • {n} karar" for i, (u, n) in enumerate(sira, 1)) or "—"
        bekleyen = sum(1 for k in veri["bekleyen"].values() if k["gid"] == g.id)
        e = emb("📈 Kayıt istatistikleri", color=0x5865F2)
        e.add_field(name="Sonuçlanan", value=f"✅ {onay} onay • ❌ {red} red • %{int(onay * 100 / toplam)} onay oranı", inline=False)
        e.add_field(name="⏱️ Ortalama bekleme", value=f"{dk} dk {sn} sn", inline=True)
        e.add_field(name="⏳ Bekleyen", value=str(bekleyen), inline=True)
        e.add_field(name="🏅 En aktif yetkililer", value=yet, inline=False)
        await ctx.send(embed=e, allowed_mentions=NO_PING)

    @commands.hybrid_command(name="kayitdurum")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def kayitdurum(self, ctx):
        """📊 Kayıt sisteminin durumu ve bekleyen başvurular"""
        g = ctx.guild
        a = ayar(g.id)
        bekleyen = [k for k in veri["bekleyen"].values() if k["gid"] == g.id]
        yet = ", ".join([f"<@&{r}>" for r in a["yetkili_roller"]] + [f"<@{u}>" for u in a["yetkili_uyeler"]]) or "⚠️ yok (`kayityetkili`)"
        satir = lambda x: (f"<#{x}>" if x else "—")
        e = emb("📊 Kayıt sistemi", color=0x5865F2)
        e.add_field(name="Durum", value=f"{'🟢 açık' if a['aktif'] else '🔴 kapalı'} • {'🔒 kilitli' if a['kilit'] else '🔓 kilitsiz'}", inline=False)
        e.add_field(name="Kanallar", value=f"Kayıt: {satir(a['kanal'])}\nSohbet: {satir(a['sohbet'])}\nLog: {satir(a['log'])}", inline=True)
        e.add_field(name="Roller", value=f"Kayıtsız: {'<@&%d>' % a['kayitsiz'] if a['kayitsiz'] else '—'}\n"
                                         f"Kayıtlı: {'<@&%d>' % a['kayitli'] if a['kayitli'] else '—'}", inline=True)
        e.add_field(name="Yetkililer", value=yet[:1000], inline=False)
        e.add_field(name="Sorular", value=str(len(a["sorular"])), inline=True)
        e.add_field(name="Bekleyen başvuru", value="\n".join(f"<@{k['uid']}>" for k in bekleyen[:15]) or "yok", inline=True)
        await ctx.send(embed=e, allowed_mentions=NO_PING)

    @commands.hybrid_command(name="kayit")
    @commands.guild_only()
    async def kayit(self, ctx):
        """📝 Kayıt sorularını baştan başlat"""
        a = ayar(ctx.guild.id)
        kanal = ctx.guild.get_channel(a["kanal"] or 0)
        kayitli = ctx.guild.get_role(a["kayitli"] or 0)
        if not a["aktif"] or kanal is None:
            return await ctx.send("❌ Kayıt sistemi şu an kapalı.")
        if kayitli is not None and kayitli in ctx.author.roles:
            return await ctx.send("✅ Zaten kayıtlısın.")
        if f"{ctx.guild.id}:{ctx.author.id}" in veri["bekleyen"]:
            return await ctx.send("⏳ Başvurun zaten yetkililerde, onay bekliyor.")
        if a.get("buton"):
            return await ctx.send(f"✅ Kayıt için {kanal.mention} kanalındaki **Doğrula** butonuna bas.")
        await self.oturum_baslat(ctx.author, kanal)
        await ctx.send(f"📝 Sorular {kanal.mention} kanalında başladı.")

    # ------------------------------------------------------------------ doğrula butonu paneli
    async def panel_gonder(self, guild, kanal):
        """Kayıt kanalına 'Doğrula' butonlu paneli koyar ve butonlu modu açar."""
        a = ayar(guild.id)
        e = discord.Embed(
            title="✅ Kayıt / Doğrulama",
            description=("Sunucuya girmek için aşağıdaki **Doğrula** butonuna bas.\n\n"
                         "📝 Birkaç soruya cevap vereceksin\n"
                         "👮 Cevapların yetkililere ve sunucu sahibine gider\n"
                         "🎉 Onaylanınca tüm kanallar açılır, sana DM ile haber veririm"),
            color=0x57F287)
        v = discord.ui.View(timeout=None)
        v.add_item(KayitBaslaButon())
        msg = await kanal.send(embed=e, view=v)
        eski = a.get("panel")
        if eski and eski[1] != msg.id:
            try:
                ek = guild.get_channel(eski[0])
                if ek is not None:
                    await ek.get_partial_message(eski[1]).delete()
            except discord.HTTPException:
                pass
        a["panel"] = [kanal.id, msg.id]
        a["buton"] = True
        kaydet()
        return msg

    async def buton_basla(self, interaction):
        guild, uye = interaction.guild, interaction.user
        if guild is None or not isinstance(uye, discord.Member):
            return await interaction.response.send_message("❌ Bu buton sadece sunucuda çalışır.", ephemeral=True)
        a = ayar(guild.id)
        if not a["aktif"]:
            return await interaction.response.send_message("❌ Kayıt sistemi şu an kapalı.", ephemeral=True)
        if self.yetkili_mi(uye):
            return await interaction.response.send_message("👮 Sen yetkilisin, kayıt olmana gerek yok.", ephemeral=True)
        kayitli = guild.get_role(a["kayitli"] or 0)
        if kayitli is not None and kayitli in uye.roles:
            return await interaction.response.send_message("✅ Zaten kayıtlısın.", ephemeral=True)
        anahtar = f"{guild.id}:{uye.id}"
        if anahtar in veri["bekleyen"]:
            return await interaction.response.send_message("⏳ Başvurun zaten yetkililerde, onay bekliyor.", ephemeral=True)
        bekle = RED_BEKLEME - (time.time() - veri["ret"].get(anahtar, 0))
        if bekle > 0:
            return await interaction.response.send_message(
                f"⏳ Yeniden başvurmak için **{int(bekle) // 60 + 1} dakika** beklemelisin.", ephemeral=True)
        sorular = list(a["sorular"])
        if not sorular:
            return await interaction.response.send_message("❌ Kayıt soruları ayarlanmamış, bir yetkiliye haber ver.", ephemeral=True)
        await interaction.response.send_modal(KayitModal(self, sorular, 0, []))

    async def modal_bitir(self, interaction, sorular, cevaplar):
        guild, uye = interaction.guild, interaction.user
        anahtar = f"{guild.id}:{uye.id}"
        if anahtar in veri["bekleyen"]:
            return await interaction.response.send_message("⏳ Başvurun zaten yetkililerde.", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)      # DM gönderimi 3 saniyeden uzun sürebilir
        self.oturum.pop((guild.id, uye.id), None)
        kayit = {"gid": guild.id, "uid": uye.id, "sorular": sorular, "cevaplar": cevaplar,
                 "zaman": time.time(), "dmler": [], "log_mesaj": None}
        veri["bekleyen"][anahtar] = kayit
        kaydet()
        ulasti = await self.yetkililere_gonder(guild, kayit)
        if ulasti == 0:
            veri["bekleyen"].pop(anahtar, None)               # kimseye ulaşmadıysa başvuru takılı kalmasın, tekrar deneyebilsin
            kaydet()
            return await interaction.followup.send(
                "⚠️ Başvurun yetkililere ulaştırılamadı. Bir yetkiliye haber ver, sonra **Doğrula** butonuna tekrar bas.", ephemeral=True)
        await interaction.followup.send(
            "✅ Cevapların **yetkililere iletildi**. Onaylanınca sunucunun tüm kanalları açılacak, "
            "sana DM ile haber vereceğim. ⏳ (DM'lerin açık olsun)", ephemeral=True)

    @commands.hybrid_command(name="kayitpanel", usage="[#kanal]")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def kayitpanel(self, ctx, kanal: discord.TextChannel = None):
        """✅ Kayıt kanalına 'Doğrula' butonlu paneli koyar (butona basınca sorular kutuda açılır)"""
        a = ayar(ctx.guild.id)
        kanal = kanal or ctx.guild.get_channel(a["kanal"] or 0)
        if kanal is None:
            return await ctx.send("❌ Önce `td!kayitkur` ile kayıt sistemini kur ya da `td!kayitpanel #kanal` yaz.")
        try:
            await self.panel_gonder(ctx.guild, kanal)
        except discord.HTTPException:
            return await ctx.send("❌ Panel gönderilemedi. Botun o kanalda **Mesaj Gönder** ve **Bağlantı Yerleştir** yetkisi var mı?")
        await ctx.send(f"✅ Doğrula paneli {kanal.mention} kanalına konuldu. Başvurular yetkililere ve sunucu sahibine DM gelir, "
                       f"oradan **Onayla / Reddet** butonuyla karar verilir.")

    @commands.hybrid_command(name="kayitpanelkapat")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def kayitpanelkapat(self, ctx):
        """🔕 Butonlu kaydı kapatır, eski sohbetle soru sorma yöntemine döner"""
        a = ayar(ctx.guild.id)
        eski = a.get("panel")
        a["buton"] = False
        a["panel"] = None
        kaydet()
        if eski:
            try:
                ek = ctx.guild.get_channel(eski[0])
                if ek is not None:
                    await ek.get_partial_message(eski[1]).delete()
            except discord.HTTPException:
                pass
        await ctx.send("✅ Butonlu kayıt kapatıldı, yeni üyelere sorular yine sohbetle sorulacak.")

    async def manuel_karar(self, ctx, uye, onay):
        kayit = veri["bekleyen"].get(f"{ctx.guild.id}:{uye.id}")
        if kayit is None:
            return await ctx.send("❌ Bu kişinin bekleyen başvurusu yok.")
        if not self.yetkili_mi(ctx.author):
            return await ctx.send("❌ Yetkin yok.")
        a = ayar(ctx.guild.id)
        if onay:
            kayitli, kayitsiz = ctx.guild.get_role(a["kayitli"] or 0), ctx.guild.get_role(a["kayitsiz"] or 0)
            try:
                if kayitli is not None:
                    await uye.add_roles(kayitli)
                if kayitsiz is not None and kayitsiz in uye.roles:
                    await uye.remove_roles(kayitsiz)
            except discord.HTTPException:
                return await ctx.send("⚠️ Rolü veremedim, botun rolü Kayıtlı/Kayıtsız rollerinin üstünde olmalı.")
            durum, renk = f"✅ **{ctx.author.display_name}** onayladı", 0x57F287
        else:
            durum, renk = f"❌ **{ctx.author.display_name}** reddetti", 0xED4245
            veri["ret"][f"{ctx.guild.id}:{uye.id}"] = time.time()
        veri["bekleyen"].pop(f"{ctx.guild.id}:{uye.id}", None)
        kaydet()
        await self.diger_mesajlari_guncelle(ctx.guild, kayit, self.basvuru_embed(ctx.guild, kayit, durum, renk), None)
        try:
            await uye.send(f"🎉 **{ctx.guild.name}** kaydın onaylandı!" if onay else f"😕 **{ctx.guild.name}** kayıt başvurun reddedildi.")
        except discord.HTTPException:
            pass
        await ctx.send(f"{durum} → {uye.mention}", allowed_mentions=NO_PING)

    @commands.hybrid_command(name="kayitonay", usage="@kişi")
    @commands.guild_only()
    async def kayitonay(self, ctx, uye: discord.Member):
        """✅ Bekleyen başvuruyu komutla onayla (DM butonu çalışmazsa)"""
        await self.manuel_karar(ctx, uye, True)

    @commands.hybrid_command(name="kayitred", usage="@kişi")
    @commands.guild_only()
    async def kayitred(self, ctx, uye: discord.Member):
        """❌ Bekleyen başvuruyu komutla reddet"""
        await self.manuel_karar(ctx, uye, False)


YARDIM = {
    "📝 Kayıt Sistemi": [
        "`kayitkur [@kayıtsız] [@kayıtlı]` Roller + kayıt ve kayıtsız sohbet kanalını kurar",
        "`kayityetkili @rol/@kişi` Başvuruların DM ile gideceği yetkililer (butonla onay/red)",
        "`kayitsoru liste|ekle|sil|sifirla` Kayıt sorularını yönet  •  `kayitlog #kanal` Yedek log kanalı",
        "`kayitkilitle evet` Kayıtsızlar sadece kayıt/sohbet kanalını görür  •  `kayitkilidiac` Geri al",
        "`kayitsistem ac|kapat`  •  `kayitdurum`  •  `kayitistatistik` Onay/red ve yetkili istatistiği  •  `kayitkontrol` Yeni gelen neden her kanalı görüyor?  •  `kayitonay @kişi`  •  `kayitred @kişi`  •  `kayit` Kendi kaydını başlat",
        "`kayitpanel [#kanal]` ✅ Doğrula butonlu kayıt paneli koyar: butona basınca sorular kutuda açılır, başvuru yetkililere ve sunucu sahibine DM gelir, onaylayınca üye girer  •  `kayitpanelkapat` Eski sohbetle kayda dön",
    ],
}


async def kur(bot, g):
    yukle()
    bot.add_dynamic_items(KararButon, KayitBaslaButon)
    cog = V24(bot, g)
    await bot.add_cog(cog)
    cog.gorev = asyncio.create_task(cog.temizlik())
    g["EK_KATEGORILER"].update(YARDIM)
