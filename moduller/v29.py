# -*- coding: utf-8 -*-
"""
THEDLAX BOT v2.9 - Bot sahibi araçları, kara liste, bakım modu, yapay zeka emoji ayarı ve ses DM

  🔔 Sunucu bildirimi : bot bir sunucuya eklenince ya da çıkarılınca bot sahibine DM atar
  🚪 td!sunucuayril <sunucu ID> [evet]      (bot sahibi) botu o sunucudan çıkarır
  ⛔ td!karaliste liste | ekle kullanici/sunucu <ID> [sebep] | cikar <ID>   (bot sahibi)
        kullanıcı: mesajları ve slash komutları yok sayılır
        sunucu   : bot o sunucudan çıkar, tekrar eklenirse yine çıkar
  🛠️ td!bakim [ac | kapat]                 (bot sahibi) açıkken bot sadece sahibine cevap verir
  🤖 td!aiemoji [ac | kapat]                (Sunucuyu Yönet) yapay zeka cevaplarında emoji aç (varsayılan kapalı)
  🔊 td!sesdm [ac | kapat | mesaj <yazı> | mesaj sil | test]   (Yönetici) sese girip çıkanlara DM
  🔕 td!sesdmben [ac | kapat]               herkes kendi ses DM'lerini kapatabilir

Veri: veri_v29.json
"""
import re
import json
import os
import time
import asyncio

import discord
from discord.ext import commands

DOSYA = "veri_v29.json"
NO_PING = discord.AllowedMentions.none()
PREFIXLER = ("td/", "td!")
SES_DM_KATILMA_BEKLEME = 30      # aynı kişiye "katıldın" DM'i en sık bu kadar saniyede bir
SES_DM_MIN_SURE = 10             # bundan kısa kalışlarda "ayrıldın" DM'i atılmaz (saniye)
SES_DM_CIKIS_BEKLEME = 300      # aynı kişiye "ayrıldın" DM\'i en sık bu kadar saniyede bir (spam koruması)
MESAJ_MAX = 300

veri = {
    "kara_kullanici": {},        # {"id": "sebep"}
    "kara_sunucu": {},           # {"id": "sebep"}
    "ekleyen": {},               # {"sunucu_id": {"uid": botu ekleyen, "ad": str, "zaman": int}}  (zincir ban için)
    "zincir_acik": True,         # bot bir sunucudan atılınca/banlanınca ekleyeni otomatik kara listeye al
    "suphe_acik": True,          # bot atılınca o sunucunun sahibi/yöneticileri geçici engellensin
    "suphe_gun": 3,              # geçici engel süresi (gün)
    "gecici_ban": {},            # {"kullanici_id": {"bitis": zaman, "sebep": str}}
    "suphe_aday": {},            # {"sunucu_id": {"ad": str, "idler": [sahip + yöneticiler]}} (bot atılmadan önceki kayıt)
    "bakim": False,
    "ai_emoji_acik": [],         # emojiyi AÇIK tutan sunucular (varsayılan: kapalı)
    "sesdm": {},                 # {"sunucu_id": {"aktif": bool, "mesaj": str}}
    "sesdm_kapali_uye": [],      # [kullanici_id (str)]
    "ses_toplam": {},            # {"sunucu_id": {"kullanici_id": saniye}}
}
G = {}
SAHIPLER = set()                 # bot sahibi (takımsa tüm takım üyeleri) kimlikleri
DURUM = {"kirli": False, "bakim_uyari": {}}


# ---------------------------------------------------------------------- veri
def yukle():
    if os.path.exists(DOSYA):
        try:
            with open(DOSYA, encoding="utf-8") as f:
                veri.update(json.load(f))
        except (OSError, ValueError) as e:
            print(f"v29 verisi okunamadı: {e!r}")
    veri.setdefault("kara_kullanici", {})
    veri.setdefault("kara_sunucu", {})
    veri.setdefault("bakim", False)
    veri.setdefault("ai_emoji_acik", [])
    veri.setdefault("sesdm", {})
    veri.setdefault("sesdm_kapali_uye", [])
    veri.setdefault("ses_toplam", {})


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v29 verisi kaydedilemedi: {e!r}")


def isaretle():
    DURUM["kirli"] = True


async def kaydet_dongusu():
    while True:
        await asyncio.sleep(30)
        if DURUM["kirli"]:
            kaydet()


def sure_yaz(sn):
    sn = int(sn)
    gun, sn = divmod(sn, 86400)
    saat, sn = divmod(sn, 3600)
    dk, sn = divmod(sn, 60)
    parca = []
    if gun:
        parca.append(f"{gun} gün")
    if saat:
        parca.append(f"{saat} sa")
    if dk:
        parca.append(f"{dk} dk")
    if sn or not parca:
        parca.append(f"{sn} sn")
    return " ".join(parca[:3])


def kimlik(metin):
    s = re.sub(r"\D", "", metin or "")
    return s or None


# ---------------------------------------------------------------------- bot sahibi
async def sahip_yukle(bot):
    """Bot sahibini Discord'dan öğrenir (kimlik ile kontrol: isim/profil taklit edilemez)."""
    try:
        bilgi = await bot.application_info()
    except Exception as e:
        print(f"v29: bot sahibi öğrenilemedi: {e!r}")
        return
    kimlikler = set()
    takim = getattr(bilgi, "team", None)
    if takim:
        kimlikler |= {m.id for m in takim.members}
        G["sahip_dm_id"] = takim.owner_id
    elif bilgi.owner:
        kimlikler.add(bilgi.owner.id)
        G["sahip_dm_id"] = bilgi.owner.id
    SAHIPLER.clear()
    SAHIPLER.update(kimlikler)


async def sahibe_dm(bot, embed):
    uid = G.get("sahip_dm_id")
    if uid is None:
        await sahip_yukle(bot)
        uid = G.get("sahip_dm_id")
    if uid is None:
        return False
    try:
        kisi = bot.get_user(uid) or await bot.fetch_user(uid)
        await kisi.send(embed=embed)
        return True
    except (discord.HTTPException, AttributeError):
        return False


# ---------------------------------------------------------------------- kara liste ve bakım
SUPHE_MAX_YETKILI = 10           # bir sunucuda bundan fazla yönetici varsa sadece sunucu sahibi işaretlenir


def kara_mi(uid):
    """Kalıcı kara liste ya da süresi dolmamış geçici (şüpheli) engel varsa sebebini döner, yoksa None."""
    u = str(uid)
    if u in veri["kara_kullanici"]:
        return veri["kara_kullanici"][u] or "kara liste"
    g = veri["gecici_ban"].get(u)
    if g:
        if g["bitis"] > time.time():
            return g["sebep"]
        veri["gecici_ban"].pop(u, None)
    return None


def engel_sebebi(m):
    """None = serbest, 'kara' = engelli, 'bakim' = bakım modu."""
    if m.author.bot or m.author.id in SAHIPLER:
        return None
    if kara_mi(m.author.id) is not None:
        return "kara"
    if m.guild is not None and str(m.guild.id) in veri["kara_sunucu"]:
        return "kara"
    if veri["bakim"]:
        return "bakim"
    return None


def bakim_uyar(m):
    icerik = (m.content or "").lower()
    if not icerik.startswith(PREFIXLER):
        return
    simdi = time.time()
    if simdi - DURUM["bakim_uyari"].get(m.channel.id, 0) < 20:
        return
    DURUM["bakim_uyari"][m.channel.id] = simdi

    async def gonder():
        try:
            await m.channel.send("🛠️ Bot şu an bakımda, birazdan döneceğim.", delete_after=8)
        except discord.HTTPException:
            pass
    asyncio.ensure_future(gonder())


def dispatch_yama(bot):
    """Engelli kullanıcı/sunucu ve bakım modunda mesaj olaylarını hiçbir modüle ulaştırmaz."""
    if getattr(bot, "_v29_yama", False):
        return
    orj = bot.dispatch

    def yeni(olay, *a, **kw):
        if olay == "message" and a and SAHIPLER:
            try:
                sebep = engel_sebebi(a[0])
                if sebep == "bakim":
                    bakim_uyar(a[0])
            except Exception as e:
                print(f"v29 engel kontrolü hatası: {e!r}")
                sebep = None
            if sebep:
                return None
        return orj(olay, *a, **kw)

    bot.dispatch = yeni
    try:
        bot._connection.dispatch = yeni      # Discord olayları buradan geçer
    except AttributeError:
        print("v29: UYARI, kara liste / bakım modu tam çalışmayabilir (discord.py sürümü farklı).")
    bot._v29_yama = True


async def tree_kontrol(interaction):
    """Slash komutları için aynı engel kontrolü."""
    kisi = interaction.user
    if kisi.id in SAHIPLER:
        return True
    kara = (kara_mi(kisi.id) is not None
            or (interaction.guild_id and str(interaction.guild_id) in veri["kara_sunucu"]))
    if kara or veri["bakim"]:
        try:
            await interaction.response.send_message(
                "🚫 Bu botu kullanman engellendi." if kara else "🛠️ Bot şu an bakımda, birazdan döneceğim.",
                ephemeral=True)
        except discord.HTTPException:
            pass
        return False
    return True


def emoji_kapali_mi(gid):
    return str(gid) not in veri["ai_emoji_acik"]


# ---------------------------------------------------------------------- ses DM metinleri
def yerlestir(metin, uye, kanal_adi):
    return (metin.replace("{sunucu}", uye.guild.name)
                 .replace("{kanal}", kanal_adi)
                 .replace("{uye}", uye.display_name))


def katilma_embed(uye, kanal_adi, sahne, kisi, ayar):
    if sahne:
        baslik, satir = "🎤 Sahneye katıldın", f"**{uye.guild.name}** sunucusunda **{kanal_adi}** sahne kanalına girdin."
    else:
        baslik, satir = "🔊 Sese katıldın", f"**{uye.guild.name}** sunucusunda **{kanal_adi}** kanalına girdin."
    aciklama = satir + f"\n👥 Şu an kanalda **{kisi}** kişi var."
    ozel = (ayar.get("mesaj") or "").strip()
    if ozel:
        aciklama += "\n\n📢 " + yerlestir(ozel, uye, kanal_adi)
    e = discord.Embed(title=baslik, description=aciklama[:4000], color=0x57F287)
    e.set_footer(text="Bu mesajları kapatmak için: td!sesdmben kapat")
    return e


def ayrilma_embed(uye, kanal_adi, bu_sefer, toplam):
    aciklama = (f"**{uye.guild.name}** sunucusunda **{kanal_adi}** kanalından ayrıldın.\n"
                f"⏱️ Bu sefer **{sure_yaz(bu_sefer)}** seslide kaldın.\n"
                f"📊 Bu sunucuda toplam: **{sure_yaz(toplam)}**")
    e = discord.Embed(title="🔇 Sesten ayrıldın", description=aciklama, color=0xED4245)
    e.set_footer(text="Bu mesajları kapatmak için: td!sesdmben kapat")
    return e


# ---------------------------------------------------------------------- cog
class V29Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.giris = {}      # {(sunucu_id, kullanici_id): sese giriş zamanı}
        self.son_dm = {}     # {(sunucu_id, kullanici_id): son "katıldın" DM zamanı}
        self.son_cikis = {}  # {(sunucu_id, kullanici_id): son "ayrıldın" DM zamanı}
        self.dm_kilit = asyncio.Lock()   # DM\'ler sırayla gider (hız sınırı koruması)
        self.dm_bekleyen = 0
        self.dm_engelli = {}  # {kullanici_id: DM\'leri kapalı, şu zamana kadar deneme}
        self.kendi_cikis = set()   # bizim isteğimizle çıkılan sunucular (zincir ban uygulanmaz)
        self.tarama_basladi = False

    async def sahip_mi(self, kisi):
        try:
            return await self.bot.is_owner(kisi)
        except Exception:
            return False

    # ---------------- olaylar
    @commands.Cog.listener()
    async def on_ready(self):
        await sahip_yukle(self.bot)
        for g in list(self.bot.guilds):
            if str(g.id) in veri["kara_sunucu"]:
                await self.engelli_sunucudan_cik(g)
            else:
                self.sese_tohumla(g)
                self.suphe_kaydet(g)
        if not self.tarama_basladi:
            self.tarama_basladi = True
            asyncio.ensure_future(self.ekleyen_tara())
            asyncio.ensure_future(self.sahip_ban_tara())

    # ---------------- dokunulmazlık: sahip banlanırsa ban otomatik açılır
    async def sahip_ban_kaldir(self, guild, user):
        me = guild.me
        if me is None or not me.guild_permissions.ban_members:
            return False
        try:
            await guild.unban(user, reason="🛡️ Bot sahibi dokunulmazdır: ban otomatik kaldırıldı")
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            return False
        print(f"🛡️ Sahip ({user.id}) '{guild.name}' sunucusunda banlanmıştı, ban kaldırıldı")
        return True

    @commands.Cog.listener()
    async def on_member_ban(self, guild, user):
        if user.id not in SAHIPLER:
            return
        ok = await self.sahip_ban_kaldir(guild, user)
        yapan = await denetim_ara(guild, discord.AuditLogAction.ban, user.id)
        sonuc = ("✅ Ban otomatik kaldırıldı." if ok else
                 "⚠️ Ban kaldırılamadı: botun **Üyeleri Yasakla** yetkisi yok ya da hata oldu.")
        await sahip_haber(self.bot, guild, user.id, yapan, "seni **banladı**", sonuc, davet=ok)

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        if member.id not in SAHIPLER:
            return
        yapan = await denetim_ara(member.guild, discord.AuditLogAction.kick, member.id)
        if yapan is None:                       # kendi çıktı ya da ban (ban kendi olayında)
            return
        await sahip_haber(self.bot, member.guild, member.id, yapan, "seni **attı (kick)**", "ℹ️ Sunucudan atıldın.", davet=True)

    @commands.Cog.listener()
    async def on_member_update(self, before, after):
        if after.id not in SAHIPLER or after.timed_out_until is None or before.timed_out_until == after.timed_out_until:
            return
        if after.timed_out_until <= discord.utils.utcnow():
            return
        try:
            await after.timeout(None, reason="🛡️ Bot sahibi dokunulmazdır: susturma kaldırıldı")
            sonuc = "✅ Susturma otomatik kaldırıldı."
        except (discord.Forbidden, discord.HTTPException):
            sonuc = "⚠️ Susturma kaldırılamadı: botun **Üyeleri Sustur** yetkisi yok ya da rolün botun üstünde."
        yapan = await denetim_ara(after.guild, discord.AuditLogAction.member_update, after.id)
        await sahip_haber(self.bot, after.guild, after.id, yapan, "seni **susturdu (timeout)**", sonuc)

    async def sahip_ban_tara(self):
        """Bot kapalıyken sahibe atılan banları açılışta yavaş yavaş tarayıp kaldırır."""
        await asyncio.sleep(60)
        for g in list(self.bot.guilds):
            me = g.me
            if me is None or not me.guild_permissions.ban_members:
                continue
            for uid in list(SAHIPLER):
                try:
                    await g.fetch_ban(discord.Object(id=uid))
                except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                    continue
                await self.sahip_ban_kaldir(g, discord.Object(id=uid))
            await asyncio.sleep(1)

    # ---------------- zincir ban: botu kim ekledi?
    async def ekleyen_bul(self, guild, bekle=0):
        """Denetim kaydından botu bu sunucuya ekleyen kişiyi bulur (yetki yoksa ya da kayıt yoksa None)."""
        if bekle:
            await asyncio.sleep(bekle)
        me = guild.me
        if me is None or not me.guild_permissions.view_audit_log:
            return None
        try:
            async for giris in guild.audit_logs(limit=25, action=discord.AuditLogAction.bot_add):
                hedef = getattr(giris, "target", None)
                if hedef is not None and getattr(hedef, "id", None) == self.bot.user.id and giris.user is not None:
                    return giris.user
        except (discord.Forbidden, discord.HTTPException):
            return None
        return None

    def ekleyen_kaydet(self, gid, kisi):
        veri["ekleyen"][str(gid)] = {"uid": kisi.id, "ad": str(kisi)[:40], "zaman": int(time.time())}
        kaydet()

    async def ekleyen_tara(self):
        """Açılışta ekleyeni bilinmeyen sunucuları (denetim kaydı yetkisi varsa) yavaş yavaş tarar."""
        await asyncio.sleep(30)
        for g in list(self.bot.guilds):
            if str(g.id) in veri["ekleyen"]:
                continue
            kisi = await self.ekleyen_bul(g)
            if kisi is not None:
                self.ekleyen_kaydet(g.id, kisi)
            await asyncio.sleep(1.5)

    def yetkili_idler(self, guild):
        """Sunucu sahibi + yöneticiler (çok yönetici varsa sadece sahip). Botlar ve bot sahibi hariç."""
        idler = set()
        if guild.owner_id:
            idler.add(guild.owner_id)
        adaylar = [m for m in guild.members if not m.bot and m.guild_permissions.administrator]
        if len(adaylar) <= SUPHE_MAX_YETKILI:
            idler |= {m.id for m in adaylar}
        return idler

    def suphe_kaydet(self, guild):
        """Bot atılmadan önce sahip/yönetici listesini saklar (atılınca üye listesi güvenilmez olabilir)."""
        idler = self.yetkili_idler(guild)
        if idler:
            veri["suphe_aday"][str(guild.id)] = {"ad": guild.name[:60], "idler": sorted(idler)}
            isaretle()

    async def suphe_isle(self, guild):
        """Bot atıldı/banlandıysa sunucunun sahibini ve yöneticilerini geçici olarak engeller."""
        gid = str(guild.id)
        if gid in veri["kara_sunucu"] or not veri.get("suphe_acik", True):
            return
        idler = set(self.yetkili_idler(guild)) or set(veri["suphe_aday"].get(gid, {}).get("idler", []))
        veri["suphe_aday"].pop(gid, None)
        gun = max(1, int(veri.get("suphe_gun", 3)))
        bitis = int(time.time() + gun * 86400)
        ad = guild.name[:60]
        yeni = []
        for uid in idler:
            u = str(uid)
            if int(u) in SAHIPLER or int(u) == self.bot.user.id or u in veri["kara_kullanici"]:
                continue
            eski = veri["gecici_ban"].get(u)
            if eski and eski["bitis"] >= bitis:
                continue
            veri["gecici_ban"][u] = {"bitis": bitis, "sebep": f"şüpheli: '{ad}' ({gid}) sunucusu botu attı/banladı"}
            yeni.append(u)
        kaydet()
        if yeni:
            satir = "\n".join(f"<@{u}> (`{u}`)" for u in yeni[:20])
            await sahibe_dm(self.bot, discord.Embed(
                title="🕵️ Şüpheliler geçici engellendi", color=0xFEE75C,
                description=f"**{discord.utils.escape_markdown(ad)}** (`{gid}`) botu attı/banladı.\n"
                            f"Sahip ve yöneticileri **{gun} gün** engellendi:\n{satir}\n\n"
                            "Kaldırmak için: `td!suphe temizle <id>` • Liste: `td!suphe liste`"))

    async def zincir_ban(self, guild):
        """Bot bu sunucudan atıldı/banlandıysa botu ekleyen kişiyi kara listeye alır."""
        if guild.id in self.kendi_cikis:
            self.kendi_cikis.discard(guild.id)
            return
        gid = str(guild.id)
        if gid in veri["kara_sunucu"] or not veri.get("zincir_acik", True):
            return
        kayit = veri["ekleyen"].pop(gid, None)
        if not kayit:
            return
        uid = str(kayit["uid"])
        if int(uid) in SAHIPLER or int(uid) == self.bot.user.id or uid in veri["kara_kullanici"]:
            kaydet()
            return
        ad = guild.name[:60]
        veri["kara_kullanici"][uid] = f"zincir ban: botu eklediği '{ad}' ({gid}) sunucusu botu attı/banladı"
        kaydet()
        await sahibe_dm(self.bot, discord.Embed(
            title="⛓️ Zincir ban uygulandı", color=0xED4245,
            description=f"<@{uid}> (`{uid}`) kara listeye alındı.\nSebep: botu eklediği **{discord.utils.escape_markdown(ad)}** (`{gid}`) sunucusu botu attı/banladı.\n"
                        f"Yanlışsa: `td!karaliste cikar {uid}`"))
        try:
            kisi = self.bot.get_user(int(uid)) or await self.bot.fetch_user(int(uid))
            await kisi.send(f"🚫 Botu eklediğin **{discord.utils.escape_markdown(ad)}** sunucusu botu attığı/banladığı için bot kullanımından engellendin.")
        except (discord.HTTPException, AttributeError):
            pass

    def sese_tohumla(self, g):
        """Şu an seste olanların giriş zamanını bu ana ayarlar (süre buradan itibaren sayılır)."""
        ayar = veri["sesdm"].get(str(g.id))
        if not ayar or not ayar.get("aktif"):
            return
        simdi = time.time()
        for vc in list(g.voice_channels) + list(g.stage_channels):
            for m in vc.members:
                if not m.bot:
                    self.giris.setdefault((g.id, m.id), simdi)

    async def engelli_sunucudan_cik(self, g):
        ad, gid = g.name, g.id
        self.kendi_cikis.add(gid)
        try:
            await g.leave()
        except discord.HTTPException:
            return
        sebep = veri["kara_sunucu"].get(str(gid)) or "sebep yok"
        await sahibe_dm(self.bot, discord.Embed(
            title="⛔ Kara listedeki sunucudan çıkıldı",
            description=f"**{ad}** (`{gid}`)\nSebep: {sebep}", color=0xED4245))

    @commands.Cog.listener()
    async def on_guild_join(self, guild):
        if str(guild.id) in veri["kara_sunucu"]:
            return await self.engelli_sunucudan_cik(guild)
        ekleyen = await self.ekleyen_bul(guild, bekle=4)
        if ekleyen is not None:
            self.ekleyen_kaydet(guild.id, ekleyen)
        self.suphe_kaydet(guild)
        e = discord.Embed(title="➕ Yeni sunucuya eklendim", color=0x57F287,
                          description=f"**{discord.utils.escape_markdown(guild.name)}**")
        e.add_field(name="Ekleyen", value=f"<@{ekleyen.id}> (`{ekleyen.id}`)" if ekleyen else "bilinmiyor (Denetim Kaydını Gör yetkisi yok)")
        e.add_field(name="ID", value=f"`{guild.id}`")
        e.add_field(name="Üye", value=str(guild.member_count or "?"))
        e.add_field(name="Sahip", value=f"<@{guild.owner_id}> (`{guild.owner_id}`)" if guild.owner_id else "?")
        e.set_footer(text=f"Toplam {len(self.bot.guilds)} sunucu • td!sunucuayril {guild.id}")
        await sahibe_dm(self.bot, e)

    @commands.Cog.listener()
    async def on_guild_remove(self, guild):
        kendi = guild.id in self.kendi_cikis          # zincir_ban bunu temizler, önce bakıyoruz
        try:
            await self.zincir_ban(guild)
            if not kendi:
                await self.suphe_isle(guild)
        except Exception as ex:
            print(f"v29 zincir ban / şüpheli hatası: {ex!r}")
        e = discord.Embed(title="➖ Bir sunucudan ayrıldım / atıldım", color=0xED4245,
                          description=f"**{discord.utils.escape_markdown(guild.name)}**")
        e.add_field(name="ID", value=f"`{guild.id}`")
        e.add_field(name="Üye", value=str(guild.member_count or "?"))
        e.set_footer(text=f"Kalan toplam {len(self.bot.guilds)} sunucu")
        await sahibe_dm(self.bot, e)

    # ---------------- ses DM
    async def dm_gonder(self, uye, embed):
        """DM sırayla, aralıklı gider; DM'i kapalı kişi 24 saat denenmez; kuyruk şişerse yeni DM atlanır."""
        if self.dm_engelli.get(uye.id, 0) > time.time() or self.dm_bekleyen >= 100:
            return
        self.dm_bekleyen += 1
        try:
            async with self.dm_kilit:
                try:
                    await uye.send(embed=embed)
                except discord.Forbidden:
                    self.dm_engelli[uye.id] = time.time() + 86400
                except discord.HTTPException:
                    pass
                await asyncio.sleep(1.2)
        finally:
            self.dm_bekleyen -= 1

    @commands.Cog.listener()
    async def on_voice_state_update(self, uye, once, sonra):
        if uye.bot:
            return
        gid = uye.guild.id
        anahtar = (gid, uye.id)
        ayar = veri["sesdm"].get(str(gid))
        if not ayar or not ayar.get("aktif"):
            self.giris.pop(anahtar, None)
            return
        if veri["bakim"] or str(uye.id) in veri["kara_kullanici"]:
            return
        if str(uye.id) in veri["sesdm_kapali_uye"]:
            self.giris.pop(anahtar, None)
            return
        simdi = time.time()

        if once.channel is None and sonra.channel is not None:           # sese girdi
            self.giris[anahtar] = simdi
            if simdi - self.son_dm.get(anahtar, 0) >= SES_DM_KATILMA_BEKLEME:
                self.son_dm[anahtar] = simdi
                kanal = sonra.channel
                kisi = len([m for m in kanal.members if not m.bot])
                sahne = isinstance(kanal, discord.StageChannel)
                asyncio.ensure_future(self.dm_gonder(uye, katilma_embed(uye, kanal.name, sahne, kisi, ayar)))

        elif once.channel is not None and sonra.channel is None:         # sesten çıktı
            bas = self.giris.pop(anahtar, None)
            if bas is None:
                return
            sure = simdi - bas
            toplamlar = veri["ses_toplam"].setdefault(str(gid), {})
            toplamlar[str(uye.id)] = int(toplamlar.get(str(uye.id), 0) + sure)
            isaretle()
            if sure >= SES_DM_MIN_SURE and simdi - self.son_cikis.get(anahtar, 0) >= SES_DM_CIKIS_BEKLEME:
                self.son_cikis[anahtar] = simdi
                asyncio.ensure_future(self.dm_gonder(
                    uye, ayrilma_embed(uye, once.channel.name, sure, toplamlar[str(uye.id)])))

        elif once.channel is not None and sonra.channel is not None and once.channel.id != sonra.channel.id:
            self.giris.setdefault(anahtar, simdi)                         # kanal değiştirdi: sayaç devam eder

    @commands.command(name="sesdm", usage="[ac | kapat | mesaj <yazı> | mesaj sil | test]")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def sesdm(self, ctx, islem: str = "", *, metin: str = ""):
        """🔊 Sese girip çıkanlara DM at: katıldın, ne kadar seslide kaldın (varsayılan kapalı)"""
        ayar = veri["sesdm"].setdefault(str(ctx.guild.id), {"aktif": False, "mesaj": ""})
        islem = islem.lower()
        if islem in ("ac", "aç"):
            ayar["aktif"] = True
            self.sese_tohumla(ctx.guild)
            kaydet()
            return await ctx.send("✅ Ses DM'leri **açıldı**. Sese girenlere ve çıkanlara DM atacağım "
                                  "(isteyen `td!sesdmben kapat` ile kendi DM'lerini kapatabilir).")
        if islem == "kapat":
            ayar["aktif"] = False
            kaydet()
            return await ctx.send("🔕 Ses DM'leri **kapatıldı**.")
        if islem == "mesaj":
            if metin.strip().lower() in ("sil", "kapat", "yok"):
                ayar["mesaj"] = ""
                kaydet()
                return await ctx.send("🗑️ Duyuru mesajı silindi.")
            if not metin.strip():
                return await ctx.send("Kullanım: `td!sesdm mesaj <yazı>` • `{sunucu}` `{kanal}` `{uye}` kullanabilirsin.")
            ayar["mesaj"] = metin.strip()[:MESAJ_MAX]
            kaydet()
            return await ctx.send(f"✅ Sese girenlere giderken DM'e şu duyuru eklenecek:\n> {ayar['mesaj']}")
        if islem == "test":
            kanal = ctx.author.voice.channel if ctx.author.voice and ctx.author.voice.channel else None
            ad = kanal.name if kanal else "Örnek Ses Kanalı"
            sahne = isinstance(kanal, discord.StageChannel)
            await self.dm_gonder(ctx.author, katilma_embed(ctx.author, ad, sahne, 1, ayar))
            await self.dm_gonder(ctx.author, ayrilma_embed(ctx.author, ad, 754, 3725))
            return await ctx.send("📨 Sana örnek bir giriş ve bir çıkış DM'i gönderdim (DM'in kapalıysa gelmez).")
        await ctx.send(
            f"🔊 **Ses DM**: **{'açık' if ayar['aktif'] else 'kapalı'}**\n"
            f"📢 Duyuru mesajı: {ayar['mesaj'] or '—'}\n"
            "`td!sesdm ac` • `kapat` • `mesaj <yazı>` • `mesaj sil` • `test`", allowed_mentions=NO_PING)

    @commands.command(name="sesdmben", usage="[ac | kapat]")
    async def sesdmben(self, ctx, islem: str = ""):
        """🔕 Sese girip çıkınca gelen DM'leri kendin için aç/kapat"""
        uid = str(ctx.author.id)
        kapali = veri["sesdm_kapali_uye"]
        islem = islem.lower()
        if islem == "kapat":
            if uid not in kapali:
                kapali.append(uid)
            kaydet()
            return await ctx.send("🔕 Artık sana ses DM'i atmayacağım.")
        if islem in ("ac", "aç"):
            if uid in kapali:
                kapali.remove(uid)
            kaydet()
            return await ctx.send("🔔 Ses DM'leri senin için **açıldı** (sunucuda açıksa gelir).")
        await ctx.send(f"Ses DM'lerin şu an **{'kapalı' if uid in kapali else 'açık'}**. "
                       "`td!sesdmben kapat` / `td!sesdmben ac`")

    # ---------------- yapay zeka emoji
    @commands.command(name="aiemoji", usage="[ac | kapat]")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def aiemoji(self, ctx, islem: str = ""):
        """Yapay zeka cevaplarında emoji kullanımını aç/kapat (varsayılan: kapalı)"""
        gid = str(ctx.guild.id)
        islem = islem.lower()
        if islem in ("ac", "aç"):
            if gid not in veri["ai_emoji_acik"]:
                veri["ai_emoji_acik"].append(gid)
            kaydet()
            return await ctx.send("Yapay zeka cevaplarında artık **emoji kullanabilir**.")
        if islem == "kapat":
            if gid in veri["ai_emoji_acik"]:
                veri["ai_emoji_acik"].remove(gid)
            kaydet()
            return await ctx.send("Yapay zeka cevaplarında **emoji kullanmayacak**.")
        await ctx.send(f"Yapay zeka emojisi: **{'açık' if gid in veri['ai_emoji_acik'] else 'kapalı'}**. "
                       "`td!aiemoji ac` / `td!aiemoji kapat`")

    # ---------------- bot sahibi komutları
    @commands.command(name="sunucuayril", aliases=["guildleave", "sunucudancik"], usage="<sunucu ID> [evet]")
    async def sunucuayril(self, ctx, sunucu_id: str = "", onay: str = ""):
        """🚪 Botu bir sunucudan çıkar (bot sahibi)"""
        if not await self.sahip_mi(ctx.author):
            return await ctx.send("❌ Bu komutu sadece bot sahibi kullanabilir.")
        gid = kimlik(sunucu_id)
        if not gid:
            return await ctx.send("Kullanım: `td!sunucuayril <sunucu ID> evet` (ID'leri `td!sunucular` gösterir)")
        g = self.bot.get_guild(int(gid))
        if g is None:
            return await ctx.send("❌ Bot bu ID'li bir sunucuda değil. `td!sunucular` ile bak.")
        if onay.lower() != "evet":
            return await ctx.send(f"⚠️ **{discord.utils.escape_markdown(g.name)}** ({g.member_count} üye) sunucusundan çıkacağım. "
                                  f"Onaylıyorsan: `td!sunucuayril {g.id} evet`")
        ad = g.name
        self.kendi_cikis.add(g.id)
        try:
            await g.leave()
        except discord.HTTPException as e:
            self.kendi_cikis.discard(g.id)
            return await ctx.send(f"❌ Çıkamadım: {e}")
        metin = f"🚪 **{discord.utils.escape_markdown(ad)}** sunucusundan çıktım."
        try:
            await ctx.send(metin)
        except discord.HTTPException:
            try:
                await ctx.author.send(metin)
            except discord.HTTPException:
                pass

    @commands.command(name="karaliste", aliases=["blacklist", "engelle"],
                      usage="liste | ekle kullanici/sunucu <ID> [sebep] | cikar <ID>")
    async def karaliste(self, ctx, islem: str = "liste", *, metin: str = ""):
        """⛔ Kullanıcı/sunucu kara listesi (bot sahibi)"""
        if not await self.sahip_mi(ctx.author):
            return await ctx.send("❌ Bu komutu sadece bot sahibi kullanabilir.")
        islem = islem.lower()

        if islem == "ekle":
            parca = metin.split(None, 2)
            if len(parca) < 2 or not kimlik(parca[1]):
                return await ctx.send("Kullanım: `td!karaliste ekle kullanici <ID/@kişi> [sebep]` ya da "
                                      "`td!karaliste ekle sunucu <ID> [sebep]`")
            tur, hedef = parca[0].lower(), kimlik(parca[1])
            sebep = parca[2][:200] if len(parca) > 2 else "sebep yok"
            if tur in ("kullanici", "kullanıcı", "uye", "üye", "user", "kisi", "kişi"):
                if int(hedef) in SAHIPLER or int(hedef) == self.bot.user.id:
                    return await ctx.send("❌ Bot sahibini ya da botun kendisini kara listeye alamazsın.")
                veri["kara_kullanici"][hedef] = sebep
                kaydet()
                return await ctx.send(f"⛔ <@{hedef}> (`{hedef}`) kara listeye alındı: {sebep}", allowed_mentions=NO_PING)
            if tur in ("sunucu", "guild", "server"):
                veri["kara_sunucu"][hedef] = sebep
                kaydet()
                g = self.bot.get_guild(int(hedef))
                ek = ""
                if g is not None:
                    await self.engelli_sunucudan_cik(g)
                    ek = f"\n🚪 **{discord.utils.escape_markdown(g.name)}** sunucusundan çıktım."
                return await ctx.send(f"⛔ Sunucu `{hedef}` kara listeye alındı: {sebep}{ek}")
            return await ctx.send("❌ Tür `kullanici` ya da `sunucu` olmalı.")

        if islem in ("cikar", "çıkar", "sil", "kaldir", "kaldır"):
            hedef = kimlik(metin.split()[0]) if metin.split() else None
            if not hedef:
                return await ctx.send("Kullanım: `td!karaliste cikar <ID>`")
            silinen = []
            if veri["kara_kullanici"].pop(hedef, None) is not None:
                silinen.append("kullanıcı")
            if veri["kara_sunucu"].pop(hedef, None) is not None:
                silinen.append("sunucu")
            if not silinen:
                return await ctx.send("❌ Bu ID kara listede yok.")
            kaydet()
            return await ctx.send(f"✅ `{hedef}` kara listeden çıkarıldı ({', '.join(silinen)}).")

        k, s = veri["kara_kullanici"], veri["kara_sunucu"]
        if not k and not s:
            return await ctx.send("📭 Kara liste boş. `td!karaliste ekle kullanici <ID> [sebep]`")
        satir = []
        for uid, sebep in list(k.items())[:25]:
            satir.append(f"👤 `{uid}` — {sebep}")
        for gid, sebep in list(s.items())[:25]:
            g = self.bot.get_guild(int(gid))
            satir.append(f"🏠 `{gid}`{' (' + discord.utils.escape_markdown(g.name) + ')' if g else ''} — {sebep}")
        await ctx.send(embed=discord.Embed(title=f"⛔ Kara liste ({len(k)} kullanıcı, {len(s)} sunucu)",
                                           description="\n".join(satir)[:4000], color=0xED4245))

    @commands.command(name="suphe", aliases=["süphe", "supheli"], usage="[ac | kapat | gun <1-30> | liste | temizle <ID|hepsi>]")
    async def suphe(self, ctx, islem: str = "", *, metin: str = ""):
        """🕵️ Botu atan sunucunun sahip/yöneticilerini geçici engelleme sistemi (bot sahibi)"""
        if not await self.sahip_mi(ctx.author):
            return await ctx.send("❌ Bu komutu sadece bot sahibi kullanabilir.")
        islem = islem.lower()
        simdi = time.time()
        aktif = {u: g for u, g in veri["gecici_ban"].items() if g["bitis"] > simdi}
        if islem in ("ac", "aç", "on"):
            veri["suphe_acik"] = True
            kaydet()
        elif islem in ("kapat", "off"):
            veri["suphe_acik"] = False
            kaydet()
        elif islem in ("gun", "gün"):
            try:
                n = int(metin.strip())
            except ValueError:
                return await ctx.send("Kullanım: `td!suphe gun <1-30>`")
            if not 1 <= n <= 30:
                return await ctx.send("❌ Süre 1 ile 30 gün arasında olmalı.")
            veri["suphe_gun"] = n
            kaydet()
        elif islem == "liste":
            if not aktif:
                return await ctx.send("📭 Geçici engelli kimse yok.")
            satir = [f"`{u}` — <t:{int(g['bitis'])}:R> — {g['sebep']}" for u, g in list(aktif.items())[:25]]
            return await ctx.send(embed=discord.Embed(title=f"🕵️ Geçici engeller ({len(aktif)})", description="\n".join(satir)[:4000], color=0xFEE75C))
        elif islem in ("temizle", "sil", "cikar", "çıkar"):
            if metin.strip().lower() == "hepsi":
                n = len(veri["gecici_ban"])
                veri["gecici_ban"].clear()
                kaydet()
                return await ctx.send(f"✅ {n} geçici engel kaldırıldı.")
            hedef = kimlik(metin.split()[0]) if metin.split() else None
            if not hedef or veri["gecici_ban"].pop(hedef, None) is None:
                return await ctx.send("❌ Bu ID geçici engelli değil. `td!suphe liste`")
            kaydet()
            return await ctx.send(f"✅ `{hedef}` geçici engeli kaldırıldı.")
        await ctx.send(f"🕵️ Şüpheli sistemi: **{'açık' if veri.get('suphe_acik', True) else 'kapalı'}** • Süre: **{veri.get('suphe_gun', 3)} gün** • "
                       f"Şu an engelli: **{len(aktif)}**\n"
                       "Bot bir sunucudan atılınca/banlanınca o sunucunun **sahibi ve yöneticileri** (en fazla 10) geçici engellenir.\n"
                       "`ac` • `kapat` • `gun <n>` • `liste` • `temizle <ID|hepsi>`")

    @commands.command(name="zincirban", usage="[ac | kapat]")
    async def zincirban(self, ctx, islem: str = ""):
        """⛓️ Botu atan/banlayan sunucunun ekleyenini otomatik kara listeye al (bot sahibi)"""
        if not await self.sahip_mi(ctx.author):
            return await ctx.send("❌ Bu komutu sadece bot sahibi kullanabilir.")
        islem = islem.lower()
        if islem in ("ac", "aç", "on"):
            veri["zincir_acik"] = True
            kaydet()
        elif islem in ("kapat", "off"):
            veri["zincir_acik"] = False
            kaydet()
        await ctx.send(f"⛓️ Zincir ban: **{'açık' if veri.get('zincir_acik', True) else 'kapalı'}** • "
                       f"Ekleyeni bilinen sunucu: **{len(veri['ekleyen'])}** / {len(self.bot.guilds)}\n"
                       "`td!zincirban ac` / `td!zincirban kapat` • `td!ekleyen <sunucu ID>`\n"
                       "ℹ️ Ekleyeni bulmak için botun sunucuda **Denetim Kaydını Gör** yetkisi olmalı.")

    @commands.command(name="ekleyen", usage="<sunucu ID>")
    async def ekleyen(self, ctx, sunucu_id: str = ""):
        """🔎 Botu bir sunucuya kimin eklediğini göster (bot sahibi)"""
        if not await self.sahip_mi(ctx.author):
            return await ctx.send("❌ Bu komutu sadece bot sahibi kullanabilir.")
        gid = kimlik(sunucu_id)
        if not gid:
            return await ctx.send("Kullanım: `td!ekleyen <sunucu ID>`")
        k = veri["ekleyen"].get(gid)
        if not k:
            g = self.bot.get_guild(int(gid))
            kisi = await self.ekleyen_bul(g) if g else None
            if kisi is None:
                return await ctx.send("❓ Ekleyen bilinmiyor (denetim kaydı yetkisi yok ya da kayıt çok eski).")
            self.ekleyen_kaydet(int(gid), kisi)
            k = veri["ekleyen"][gid]
        await ctx.send(f"🔎 Sunucu `{gid}` ekleyeni: <@{k['uid']}> (`{k['uid']}`) • <t:{k['zaman']}:R> kaydedildi",
                       allowed_mentions=NO_PING)

    @commands.command(name="bakim", aliases=["bakım", "maintenance"], usage="[ac | kapat]")
    async def bakim(self, ctx, islem: str = ""):
        """🛠️ Bakım modu: açıkken bot sadece bot sahibine cevap verir (bot sahibi)"""
        if not await self.sahip_mi(ctx.author):
            return await ctx.send("❌ Bu komutu sadece bot sahibi kullanabilir.")
        islem = islem.lower()
        if islem in ("ac", "aç"):
            veri["bakim"] = True
            kaydet()
            return await ctx.send("🛠️ Bakım modu **açıldı**. Bot şu an sadece sana cevap veriyor.\n"
                                  "⚠️ Bu sırada başkalarının mesajları hiçbir modüle ulaşmaz (otomod, XP, yapay zeka dahil).")
        if islem == "kapat":
            veri["bakim"] = False
            kaydet()
            return await ctx.send("✅ Bakım modu **kapandı**, bot herkese cevap veriyor.")
        await ctx.send(f"🛠️ Bakım modu: **{'açık' if veri['bakim'] else 'kapalı'}**. `td!bakim ac` / `td!bakim kapat`")


# ---------------------------------------------------------------------- tema (yeşil-siyah)
TEMA_ANA = 0x12B02A      # koyu yeşil (çoğu embed)
TEMA_UYARI = 0x17E51F    # parlak yeşil (orijinali kırmızı olan hata/uyarı embed'leri)
TEMA_KOYU = 0x0A2B0F     # siyaha yakın koyu yeşil (orijinali koyu olanlar)


def tema_renk(deger):
    """Gelen embed rengini temaya çevirir; hiç renk verilmemişse ana rengi verir."""
    if deger is None:
        return TEMA_ANA
    v = deger.value if isinstance(deger, discord.Colour) else deger
    if not isinstance(v, int):
        return TEMA_ANA
    r, g, b = (v >> 16) & 255, (v >> 8) & 255, v & 255
    if r >= 170 and g <= 110 and b <= 110:
        return TEMA_UYARI
    if max(r, g, b) < 64:
        return TEMA_KOYU
    return TEMA_ANA


def tema_yama():
    """discord.Embed renk ayarını sarar: bot içindeki TÜM embed'ler (şimdiki ve gelecekteki) temayı alır."""
    if getattr(discord.Embed, "_v29_tema", False):
        return
    orj = discord.Embed.colour

    def al(self):
        return orj.fget(self)

    def ver(self, deger):
        orj.fset(self, tema_renk(deger))

    ozellik = property(al, ver)
    discord.Embed.colour = ozellik
    discord.Embed.color = ozellik
    discord.Embed._v29_tema = True


# ---------------------------------------------------------------------- sahibe gizli bildirim
_HABER_SON = {}


async def davet_olustur(guild):
    """Sahibin geri dönebilmesi için 1 saatlik, tek kullanımlık davet (yetki yoksa None)."""
    me = guild.me
    if me is None:
        return None
    for ch in guild.text_channels:
        if ch.permissions_for(me).create_instant_invite:
            try:
                return (await ch.create_invite(max_age=3600, max_uses=1, unique=True, reason="Bot sahibi için tek kullanımlık davet")).url
            except (discord.Forbidden, discord.HTTPException):
                return None
    return None


async def denetim_ara(guild, eylem, hedef_id, bekle=2):
    """Denetim kaydından işlemi yapan kişiyi bulur (yetki yoksa ya da kayıt yoksa None)."""
    me = guild.me
    if me is None or not me.guild_permissions.view_audit_log:
        return None
    await asyncio.sleep(bekle)
    try:
        async for e in guild.audit_logs(limit=8, action=eylem):
            if e.target is not None and getattr(e.target, "id", None) == hedef_id \
                    and (discord.utils.utcnow() - e.created_at).total_seconds() < 30:
                return e.user
    except (discord.Forbidden, discord.HTTPException):
        pass
    return None


async def sahip_haber(bot, guild, hedef_id, yapan, eylem, sonuc, davet=False):
    """Bot sahibine gizlice DM: hangi sunucuda, kim, kime, ne yapmaya çalıştı ve ne oldu."""
    anahtar = (guild.id, hedef_id, getattr(yapan, "id", None), eylem)
    simdi = time.time()
    if simdi - _HABER_SON.get(anahtar, 0) < 60:          # aynı olay için DM yağmuru olmasın
        return
    _HABER_SON[anahtar] = simdi
    if len(_HABER_SON) > 500:
        for k in [k for k, t in _HABER_SON.items() if simdi - t > 300]:
            _HABER_SON.pop(k, None)
    kim = f"{yapan.mention} (`{yapan.id}`)" if getattr(yapan, "id", None) else "bilinmiyor (Denetim Kaydını Gör yetkisi yok)"
    e = discord.Embed(
        title="🕵️ Sahibe işlem denemesi", color=0xED4245,
        description=f"**{discord.utils.escape_markdown(guild.name)}** (`{guild.id}`) sunucusunda\n"
                    f"👤 {kim} {eylem}\n🎯 Hedef: <@{hedef_id}>\n{sonuc}")
    if davet:
        link = await davet_olustur(guild)
        if link:
            e.add_field(name="🔗 Geri dönmek için (1 saat, 1 kullanım)", value=link, inline=False)
    await sahibe_dm(bot, e)


# ---------------------------------------------------------------------- dokunulmazlık
def dokunulmaz_mi(hedef):
    """Bot sahibi ve takım/ek sahipler hiçbir cezaya uğratılamaz."""
    uid = hedef if isinstance(hedef, int) else getattr(hedef, "id", None)
    return isinstance(uid, int) and uid in SAHIPLER


def dokunulmazlik_yama():
    """Susturma/atma/banlama işlemlerini en alt katmanda keser: komut, otomod, raid koruması, yapay zeka... hiçbiri sahibe işlemez."""
    if getattr(discord.Member, "_v46_dokunulmaz", False):
        return

    def sarmal(sinif, ad, hedef_konum):
        asil = getattr(sinif, ad)

        async def yeni(self, *a, **k):
            hedef = self if hedef_konum is None else (a[hedef_konum] if len(a) > hedef_konum else k.get("user"))
            if dokunulmaz_mi(hedef):
                if not (ad == "timeout" and a and a[0] is None):      # susturmayı KALDIRMAK serbest
                    print(f"🛡️ Dokunulmazlık: {getattr(hedef, 'id', hedef)} için {ad} engellendi")
                    return None
            return await asil(self, *a, **k)
        yeni.__name__, yeni.__doc__ = asil.__name__, asil.__doc__
        setattr(sinif, ad, yeni)

    sarmal(discord.Member, "timeout", None)
    sarmal(discord.Member, "kick", None)
    sarmal(discord.Member, "ban", None)
    sarmal(discord.Guild, "ban", 0)
    sarmal(discord.Guild, "kick", 0)

    asil_edit = discord.Member.edit

    async def edit(self, *a, **k):
        if dokunulmaz_mi(self) and k.get("timed_out_until") is not None:
            k.pop("timed_out_until")
            print(f"🛡️ Dokunulmazlık: {self.id} için susturma engellendi")
            if not k and not a:
                return None
        return await asil_edit(self, *a, **k)
    edit.__name__, edit.__doc__ = asil_edit.__name__, asil_edit.__doc__
    discord.Member.edit = edit

    asil_bb = getattr(discord.Guild, "bulk_ban", None)
    if asil_bb is not None:
        async def bulk_ban(self, users, *a, **k):
            users = [u for u in users if not dokunulmaz_mi(u)]
            if not users:
                return None
            return await asil_bb(self, users, *a, **k)
        discord.Guild.bulk_ban = bulk_ban
    discord.Member._v46_dokunulmaz = True


# ---------------------------------------------------------------------- yükleme
async def kur(bot, g):
    G["g"] = g
    yukle()
    await bot.add_cog(V29Cog(bot))
    g["AI_EMOJI_KAPALI"] = emoji_kapali_mi         # v20_ai cevap üretirken buna bakar
    dispatch_yama(bot)
    tema_yama()
    dokunulmazlik_yama()
    try:
        bot.tree.interaction_check = tree_kontrol
    except Exception as e:
        print(f"v29: slash engel kontrolü bağlanamadı: {e!r}")
    bot._v29_kayit = asyncio.create_task(kaydet_dongusu())
    asyncio.create_task(sahip_yukle(bot))

    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🛠️ Sahip, Ses DM ve Ayarlar (v2.9)"] = [
            "`sesdm [ac|kapat|mesaj <yazı>|test]` Sese girip çıkanlara DM: katıldın, ne kadar kaldın (Yönetici)",
            "`sesdmben [ac|kapat]` Ses DM'lerini kendin için aç/kapat",
            "`aiemoji [ac|kapat]` Yapay zeka cevaplarında emoji aç (varsayılan kapalı, Sunucuyu Yönet)",
            "`sunucuayril <ID> evet` Botu bir sunucudan çıkar  •  `karaliste` Kullanıcı/sunucu engelle  •  `bakim [ac|kapat]` Bakım modu (bot sahibi)",
            "`zincirban [ac|kapat]` Botu atan sunucunun ekleyenini otomatik engelle  •  `ekleyen <sunucu ID>` Botu kim ekledi (bot sahibi)",
            "`suphe [ac|kapat|gun|liste|temizle]` Botu atan sunucunun sahip/yöneticilerini geçici engelle (bot sahibi)",
            "🛡️ Bot sahibi ve takım üyeleri **dokunulmazdır**: ban, atma, susturma, uyarı komutları ve otomatik moderasyon onlara işlemez; başka yöntemle banlanırlarsa ban otomatik kalkar",
        ]
