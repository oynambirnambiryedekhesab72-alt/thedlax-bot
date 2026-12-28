# -*- coding: utf-8 -*-
"""THEDLAX BOT - v62: bota küfür/hakaret edenlere ortak (tüm sunucular) uyarı. Bot sahibine uyarı verilmez. Veri: veri_v62.json"""
import os
import re
import json
import time
import sys
import random
import asyncio

import discord
from discord.ext import commands

DOSYA = "veri_v62.json"
LIMIT = 3
BEKLEME = 15          # aynı kişiye iki uyarı arası en az saniye
_HIKAYE = {}          # (kanal, kişi) -> [devam sayısı, son zaman]
HIKAYE_ISTE = re.compile(r"\b(hikaye|hikayeyi|masal|oyku|oykuyu)\b.*\b(anlat|yaz|oku|soyle)|\b(anlat|yaz|oku)\b.*\b(hikaye|masal|oyku)")
DEVAM = re.compile(r"^(devam|devam et|devamet|devami|devamini anlat|devam et lutfen|devam et abi|devam et kanka)$")
KITAP = "biraz kitap oku amınevladı beni çok yoruyon"


def hikaye_kontrol(kanal_id, uid, soru):
    """True dönerse kişi hikayede 4'ten fazla kez 'devam et' demiştir."""
    t = sadelestir(soru)
    k = (kanal_id, uid)
    z = time.time()
    if HIKAYE_ISTE.search(t):
        _HIKAYE[k] = [0, z]
        return False
    kayit = _HIKAYE.get(k)
    if not kayit or z - kayit[1] > 1800 or not DEVAM.match(t):
        return False
    kayit[0] += 1
    kayit[1] = z
    if kayit[0] > 4:
        _HIKAYE.pop(k, None)
        return True
    return False


# ---------------------------------------------------------------- 📖 kitap modu
KITAP_SISTEM = ("Sen usta bir Türk yazarsın. Kullanıcının isteğine göre TAM 10 SAYFALIK bir hikaye (mini kitap) yaz. "
                "Hikayenin girişi, gelişmesi, doruk noktası ve sonu olsun; akıcı, edebi, doğru Türkçe kullan; küfür ve müstehcenlik olmasın. "
                "Biçim KESİN şöyle olacak: ilk satır 'BAŞLIK: <kitap adı>' sonra her sayfadan önce tek başına bir satırda ###SAYFA yaz. "
                "Her sayfa 550-700 karakter olsun (toplam 10 sayfa). Sayfa numarası, açıklama ya da başka bir şey ekleme.")
_KITAP_SON = {}       # kişi -> son kitap isteği zamanı
_KITAP_ISLEM = set()
KITAP_BEKLEME = 90


class KitapView(discord.ui.View):
    def __init__(self, baslik, sayfalar, yazar_id):
        super().__init__(timeout=900)
        self.baslik, self.sayfalar, self.yazar_id, self.i = baslik, sayfalar, yazar_id, 0

    def embed(self):
        e = discord.Embed(title=f"📖 {self.baslik}", description=self.sayfalar[self.i], color=0xF1C40F)
        e.set_footer(text=f"Sayfa {self.i + 1}/{len(self.sayfalar)}")
        return e

    async def interaction_check(self, it):
        if it.user.id != self.yazar_id:
            await it.response.send_message("❌ Bu kitabı sadece isteyen kişi çevirebilir.", ephemeral=True)
            return False
        return True

    @discord.ui.button(emoji="⏮️", style=discord.ButtonStyle.secondary)
    async def basa(self, it, b):
        self.i = 0
        await it.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(emoji="◀️", style=discord.ButtonStyle.primary)
    async def geri(self, it, b):
        self.i = (self.i - 1) % len(self.sayfalar)
        await it.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(emoji="▶️", style=discord.ButtonStyle.primary)
    async def ileri(self, it, b):
        self.i = (self.i + 1) % len(self.sayfalar)
        await it.response.edit_message(embed=self.embed(), view=self)


def kitap_coz(metin):
    baslik = "Hikaye"
    m = re.search(r"BAŞLIK\s*:\s*(.+)", metin)
    if m:
        baslik = m.group(1).strip(" *#\"")[:200] or baslik
    parcalar = [p.strip() for p in metin.split("###SAYFA")[1:] if len(p.strip()) > 30]
    return baslik, [p[:3800] for p in parcalar[:10]]


async def kitap_gonder(kanal, yazar, konu, mesaj=None):
    if yazar.id in _KITAP_ISLEM:
        return
    _KITAP_ISLEM.add(yazar.id)
    _KITAP_SON[yazar.id] = time.time()
    try:
        v37 = sys.modules.get("v37")
        if v37 is None:
            return
        async with kanal.typing():
            metin, hata = await asyncio.to_thread(v37.gemini_metin, f"Hikaye isteği: {konu[:300]}", KITAP_SISTEM, v37.anahtar_sec(False))
        baslik, sayfalar = kitap_coz(metin or "")
        if len(sayfalar) < 3:
            _KITAP_SON.pop(yazar.id, None)
            txt = f"kitabı yazamadım ({hata or 'cevap bozuk geldi'}) birazdan tekrar dene"
            return await (mesaj.reply(txt, mention_author=False) if mesaj else kanal.send(txt))
        v = KitapView(baslik, sayfalar, yazar.id)
        if mesaj:
            await mesaj.reply(embed=v.embed(), view=v, mention_author=False)
        else:
            await kanal.send(embed=v.embed(), view=v)
    except Exception as e:
        print(f"v62 kitap hatası: {e!r}")
    finally:
        _KITAP_ISLEM.discard(yazar.id)


SERT = (
    ("Ağzını topla amk, ben seni ne güzel seviyordum 😒", "Sen kimsin lan bota laf atıyorsun, önce kendi suratına bak oç 😤", "Tatlı tatlı yaşıyordum, geldin pisliğini bulaştırdın aptal 🙄"),
    ("Hâlâ susmadın mı lan beyinsiz? Klavyeye değil, aynaya küfret oç 😡", "Sende o zeka olsa bot olurdum zaten, defol git ezik 🖕", "Sövüp sövüp kendi değerini düşürüyorsun salak, devam et bakalım 😈"),
    ("Üçüncü kez geldin it herif, artık tatlılık yok: ağzını bozan seni bot değil herkes unutur, defol git götveren oç 🔥", "Bu bota sövecek kadar boşsun, yazık sana zavallı. Bir daha yaz da gör amk 🖕", "Seni bu kadar ciddiye alan botu dua et, yoksa şimdiye çoktan alay konusu olmuştun şerefsiz 💀"),
)
veri = {"u": {}, "ab": {}, "muaf": []}      # kullanıcı id -> uyarı sayısı (ortak, tüm sunucularda geçerli)
_son = {}
kirli = False

_TR = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i", "û": "u"})
HAKARET = re.compile(r"\b(les|cop|rezil|berbat|boktan|bok|igrenc|rezalet|aptal|salak|gerizekali|geri zekali|mal|ezik|siktir|sikik|orospu|amk|aq|amina|fos|beyinsiz|dandik|rezil|pislik|haysiyetsiz|yavsak|kahpe|serefsiz|pic)\b")
SEN_MISIN = re.compile(r"\bsen\b.*(m[iu](sin|sun)|m[iu]sunuz|m[iu]siniz)(\s+(la|lan|ya|abi|abla|kanka|be))?\s*$")
CIDDI_MI = re.compile(r"\b(ciddi\s*misin|ciddi\s*mi|saka\s*mi|saka\s*misin|dalga\s*mi\s*geciyorsun|ironi\s*mi|espri\s*mi|alay\s*mi)\b")
SUS = re.compile(r"\b(sus|susar misin|sussana|sus la|sus lan|kapa ceneni|kapa agzini|kapa cene|kes sesini|gevezelik etme|konusma lan|konusma artik)\b")
_BOT_SON = {}
_sus_son = {}
OLUMSUZ = re.compile(r"\b(degil|degilmis|degildir)\b")
BOT_KELIME = re.compile(r"\b(bot|botu|botun|bota|botlar|botum|dlax|thedlax)\b")


def yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d.get("u"), dict):
            veri["u"] = {str(k): int(v) for k, v in d["u"].items()}
        if isinstance(d.get("ab"), dict):
            veri["ab"] = d["ab"]
        if isinstance(d.get("muaf"), list):
            veri["muaf"] = [str(x) for x in d["muaf"]]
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
        print(f"v62 kayıt hatası: {e!r}")


def sadelestir(t):
    t = t.replace("İ", "i").replace("I", "ı").lower().translate(_TR)
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    t = re.sub(r"(.)\1+", r"\1", t)          # leeeş -> les
    return " ".join(t.split())


def hakaret_var(t):
    return bool(HAKARET.search(t)) and not OLUMSUZ.search(t)


class V62Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, msg):
        global kirli
        if msg.author.id == self.bot.user.id and msg.guild is not None:
            _BOT_SON[msg.channel.id] = time.time()          # botun bu kanalda en son konuştuğu an
            return
        if msg.author.bot or msg.guild is None or not msg.content:
            return
        if msg.content.lower().startswith(("td!", "td/")):
            return
        t = sadelestir(msg.content)
        if not hakaret_var(t):
            await self.sus_kontrol(msg, t)
            return
        bota = self.bot.user in msg.mentions
        cevap_botta = False
        ref = msg.reference
        if ref is not None:
            r = ref.resolved or getattr(ref, "cached_message", None)
            cevap_botta = isinstance(r, discord.Message) and r.author.id == self.bot.user.id
        baska_kisi = any((not u.bot) and u.id != msg.author.id for u in msg.mentions)
        kelime = bool(BOT_KELIME.search(t))
        if not (bota or cevap_botta or (kelime and not baska_kisi)):
            return
        if await self.sahip_muaf(msg.author):
            return
        z = time.time()
        if z - _son.get(msg.author.id, 0) < BEKLEME:
            return
        _son[msg.author.id] = z
        uid = str(msg.author.id)
        n = min(veri["u"].get(uid, 0) + 1, LIMIT)
        veri["u"][uid] = n
        kirli = True
        kaydet()
        try:
            await msg.reply(f"{random.choice(SERT[n - 1])}\nai banı götüne sokarım uyarı {n}/{LIMIT}", mention_author=False)
        except discord.HTTPException:
            pass

    async def sus_kontrol(self, msg, t):
        """Birisi bota 'sus' derse: kıskanma kanzi"""
        if not SUS.search(t):
            return
        bota = self.bot.user in msg.mentions
        cevap_botta = False
        ref = msg.reference
        if ref is not None:
            r = ref.resolved or getattr(ref, "cached_message", None)
            cevap_botta = isinstance(r, discord.Message) and r.author.id == self.bot.user.id
        baska_kisi = any((not u.bot) and u.id != msg.author.id for u in msg.mentions)
        yeni_konustu = time.time() - _BOT_SON.get(msg.channel.id, 0) < 90 and ref is None and not baska_kisi
        if not (bota or cevap_botta or yeni_konustu or (BOT_KELIME.search(t) and not baska_kisi)):
            return
        z = time.time()
        if z - _sus_son.get(msg.author.id, 0) < 20:
            return
        _sus_son[msg.author.id] = z
        try:
            await msg.reply("kıskanma kanzi😭✌️", mention_author=False)
        except discord.HTTPException:
            pass

    async def sahip_muaf(self, kisi):
        """Bot sahibi (takımsa tüm takım üyeleri) ve muaf listesindekiler uyarılmaz."""
        try:
            if await self.bot.is_owner(kisi):
                return True
        except Exception:
            pass
        v29 = sys.modules.get("v29")
        if v29 is not None and kisi.id in getattr(v29, "SAHIPLER", set()):
            return True
        return str(kisi.id) in veri["muaf"]

    @commands.command(name="botuyarimuaf", usage="@kişi")
    @commands.is_owner()
    async def botuyarimuaf(self, ctx, uye: discord.User):
        """(Bot sahibi) Bir kişiyi bota hakaret uyarısından muaf tutar / muafı kaldırır"""
        u = str(uye.id)
        if u in veri["muaf"]:
            veri["muaf"].remove(u)
            durum = "muaflıktan çıkarıldı"
        else:
            veri["muaf"].append(u)
            veri["u"].pop(u, None)
            durum = "artık muaf"
        kaydet()
        await ctx.send(f"✅ {uye.mention} {durum}.", allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="fuck", usage="@kişi", hidden=True)
    async def fuck_saka(self, ctx, uye: discord.Member = None):
        """Şaka komutu 😏"""
        if uye is None:
            return await ctx.send(f"{ctx.author.mention} kime lan bi kişi etiketle önce 😒", allowed_mentions=discord.AllowedMentions.none())
        await ctx.send(f"{ctx.author.mention} oha o koca taşşaklarını {uye.mention} kişisine deydirmeye utanmıyor musun?",
                       allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="kitap", aliases=["hikayekitap"], usage="<konu>")
    @commands.guild_only()
    async def kitap(self, ctx, *, konu: str = ""):
        """10 sayfalık hikaye kitabı yazar, butonlarla sayfa çevirirsin. Örnek: td!kitap uzayda kaybolan bir kedi"""
        if not konu.strip():
            return await ctx.send("Konu yaz: `td!kitap uzayda kaybolan bir kedi` (ya da sohbette \"bana hikaye anlat\" de, otomatik kitap yazarım)")
        kalan = KITAP_BEKLEME - (time.time() - _KITAP_SON.get(ctx.author.id, 0))
        if kalan > 0 and not await self.bot.is_owner(ctx.author):
            return await ctx.send(f"⏳ Kitap yazmak yorucu, **{int(kalan)} sn** sonra tekrar iste.")
        await ctx.send("📖 10 sayfalık kitabın yazılıyor, birazcık bekle...")
        await kitap_gonder(ctx.channel, ctx.author, konu, ctx.message)

    @commands.command(name="premiumiade", aliases=["premiumrefund"])
    async def premiumiade(self, ctx):
        """PREMIUM'u satın aldıktan sonraki 24 saat içinde parasını geri alırsın"""
        u = str(ctx.author.id)
        a = veri["ab"].get(u)
        if not a or time.time() - a.get("alim", 0) > IADE_SURE:
            return await ctx.send("❌ İade hakkın yok: iade sadece satın almadan sonraki **24 saat** içinde yapılır.")
        if not a.get("odenen"):
            return await ctx.send("❌ Bu alım iade edilemez (X Coin ile alındı ya da otomatik yenileme).")
        v20, v15 = _m("v20"), _m("v15")
        v15.eko_ekle(0, ctx.author.id, a["odenen"])
        if a.get("onceki") is None:
            v20.veri["genel"].pop(u, None)
            v20.veri["gk"].pop(u, None)
        else:
            v20.veri["genel"][u] = a["onceki"]
            if a.get("onceki_k") is not None:
                v20.veri["gk"][u] = a["onceki_k"]
        v20.isaretle20()
        veri["ab"].pop(u, None)
        kaydet()
        await ctx.send(f"✅ İade yapıldı: **{_para(a['odenen'])} 🪙** cüzdanına geri yatırıldı, abonelik kapandı.")

    @commands.command(name="borcum", aliases=["premiumborc"])
    async def borcum(self, ctx):
        """PREMIUM aboneliğin, yenileme tarihin ve varsa borcun"""
        u = str(ctx.author.id)
        a = veri["ab"].get(u)
        if not a:
            return await ctx.send("ℹ️ Otomatik yenilenen bir PREMIUM aboneliğin yok.")
        exp = _m("v20").veri["genel"].get(u) or 0
        if a.get("borc"):
            return await ctx.send(f"⚠️ Borcun: **{_para(a['borc'])} 🪙** • icra <t:{int(a['vade'])}:R>. Cüzdanına para yatır, otomatik tahsil edilir.")
        await ctx.send(f"🔁 Abonelik aktif • sonraki yenileme <t:{int(exp)}:R> • çekilecek: **{_para(_fiyat(a['k']))} 🪙**")

    @commands.command(name="botuyari", usage="[@kişi]")
    @commands.is_owner()
    async def botuyari(self, ctx, uye: discord.User = None):
        """(Bot sahibi) Bota hakaret uyarılarına bak: kişi verirsen onun sayısı, vermezsen en çok uyarı alanlar"""
        if uye is not None:
            return await ctx.send(f"{uye.mention}: **{veri['u'].get(str(uye.id), 0)}/{LIMIT}** uyarı", allowed_mentions=discord.AllowedMentions.none())
        top = sorted(veri["u"].items(), key=lambda x: -x[1])[:15]
        if not top:
            return await ctx.send("Henüz uyarı alan yok.")
        await ctx.send("\n".join(f"<@{u}> — {n}/{LIMIT}" for u, n in top), allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="botuyarisifirla", usage="@kişi")
    @commands.is_owner()
    async def botuyarisifirla(self, ctx, uye: discord.User):
        """(Bot sahibi) Bir kişinin bota hakaret uyarılarını sıfırlar"""
        veri["u"].pop(str(uye.id), None)
        kaydet()
        await ctx.send(f"✅ {uye.mention} uyarıları sıfırlandı.", allowed_mentions=discord.AllowedMentions.none())


# ---------------------------------------------------------------- 💳 PREMIUM otomatik yenileme, borç ve icra
ULTRA_BITIS = 1797185615      # Ultra %25 indirim bu zamana kadar (3 saat)
ULTRA_NORMAL, ULTRA_INDIRIMLI = 500_000, 375_000


def ultra_fiyat_ayarla():
    v20 = _m("v20")
    if v20 is None:
        return
    for k, taban in ((1, 100_000), (2, 200_000), (3, ULTRA_NORMAL)):
        if k == 3 and time.time() < ULTRA_BITIS:
            taban = ULTRA_INDIRIMLI
        v20.KADEMELER[k]["fiyat"] = zam(taban)


async def ultra_dongu():
    while True:
        try:
            ultra_fiyat_ayarla()
        except Exception as ex:
            print(f"v62 ultra fiyat hatası: {ex!r}")
        await asyncio.sleep(30)


AY = 30 * 86400
VADE = 3 * 86400          # yenileme parası yoksa borç süresi
IADE_SURE = 24 * 3600     # satın almadan sonra iade hakkı


def _m(ad):
    return sys.modules.get(ad)


def _fiyat(kademe):
    v20 = _m("v20")
    f = v20.KADEMELER[kademe]["fiyat"]
    v51 = _m("v51")
    return v51.kampanya(f) if v51 is not None and hasattr(v51, "kampanya") else f


def _para(n):
    return f"{int(n):,}".replace(",", ".")


async def _dm(bot, uid, metin):
    try:
        u = bot.get_user(int(uid)) or await bot.fetch_user(int(uid))
        await u.send(metin)
    except Exception:
        pass


def _cuzdan(uid):
    return _m("v15").eko(0, uid)


def _uzat(uid, kademe):
    v20 = _m("v20")
    u = str(uid)
    mevcut = v20.veri["genel"].get(u)
    z = time.time()
    baslangic = mevcut if (mevcut and mevcut > z) else z
    v20.veri["genel"][u] = baslangic + AY
    v20.veri["gk"][u] = kademe
    v20.isaretle20()


async def abonelik_kontrol(bot):
    v20, v15 = _m("v20"), _m("v15")
    z = time.time()
    for uid, a in list(veri["ab"].items()):
        try:
            exp = v20.veri["genel"].get(uid)
            if exp == 0:                    # sahip kalıcı verdi: abonelik biter
                veri["ab"].pop(uid, None)
                continue
            k = a.get("k", 1)
            borc = a.get("borc", 0)
            if borc:
                e = _cuzdan(uid)
                if e["bakiye"] >= borc:     # borç para gelince otomatik tahsil edilir
                    e["bakiye"] -= borc
                    v15.isaretle()
                    _uzat(uid, k)
                    a["borc"], a["vade"] = 0, 0
                    await _dm(bot, uid, f"✅ PREMIUM borcun (**{_para(borc)} 🪙**) cüzdanından tahsil edildi, üyeliğin 1 ay uzadı.")
                elif z >= a.get("vade", 0):
                    alinan = int(e["bakiye"])
                    e["bakiye"] = 0
                    v15.isaretle()
                    v18 = _m("v18")
                    if v18 is not None:
                        b = v18.veri["banka"].get("global", {}).get(uid)
                        if b and b.get("para", 0) > 0:
                            alinan += int(b["para"])
                            b["para"] = 0
                            v18.isaretle18()
                    veri["ab"].pop(uid, None)
                    await _dm(bot, uid, f"⚖️ **İCRA!** PREMIUM borcun (**{_para(borc)} 🪙**) vadesinde ödenmedi. İcra memurları cüzdanın ve bankandaki **{_para(alinan)} 🪙** tutarının tamamına el koydu. Abonelik sona erdi.")
                continue
            if exp is None:
                veri["ab"].pop(uid, None)
                continue
            if exp - z < 86400 and exp > z and a.get("uyari") != exp:      # 1 gün kala hatırlat
                a["uyari"] = exp
                await _dm(bot, uid, f"🔔 PREMIUM üyeliğin yarın **otomatik yenilenecek**: **{_para(_fiyat(k))} 🪙** cüzdanından çekilir. Hazır tut! Yetmezse 3 gün içinde ödemezsen icra gelir.")
            if exp <= z:
                f = _fiyat(k)
                e = _cuzdan(uid)
                if e["bakiye"] >= f:
                    e["bakiye"] -= f
                    v15.isaretle()
                    _uzat(uid, k)
                    a["alim"] = z
                    a["odenen"] = 0         # otomatik yenilemede iade yok
                    await _dm(bot, uid, f"🔁 PREMIUM otomatik yenilendi: **{_para(f)} 🪙** çekildi, 1 ay uzadı.")
                else:
                    a["borc"], a["vade"] = f, z + VADE
                    await _dm(bot, uid, f"⚠️ PREMIUM yenileme parası yok! **{_para(f)} 🪙** borçlandın. <t:{int(a['vade'])}:R> öncesinde cüzdanına para yatır, yoksa icra memurları cüzdanındaki ve bankandaki her şeye el koyar. (`td!borcum`)")
        except Exception as ex:
            print(f"v62 abonelik hatası: {ex!r}")
    kaydet()


async def abonelik_dongu(bot):
    await bot.wait_until_ready()
    while not bot.is_closed():
        try:
            await abonelik_kontrol(bot)
        except Exception as ex:
            print(f"v62 abonelik döngü hatası: {ex!r}")
        await asyncio.sleep(600)


def abonelik_yama(bot):
    v36 = _m("v36")
    if v36 is None:
        return
    for ad in dir(v36):
        sinif = getattr(v36, ad)
        if isinstance(sinif, type) and "satin_al" in sinif.__dict__ and not getattr(sinif, "_v62", False):
            orj = sinif.satin_al

            async def satin_al(self, uye, ay, kademe=1, odeme="dlax", _orj=orj):
                v20 = _m("v20")
                u = str(uye.id)
                onceki = v20.veri["genel"].get(u)
                onceki_k = v20.veri["gk"].get(u)
                once_bakiye = int(_cuzdan(uye.id)["bakiye"])
                ok, msg = await _orj(self, uye, ay, kademe, odeme)
                if ok:
                    odenen = max(0, once_bakiye - int(_cuzdan(uye.id)["bakiye"])) if odeme != "xcoin" else 0
                    eski = veri["ab"].get(u, {})
                    veri["ab"][u] = {"k": kademe, "alim": time.time(), "odenen": odenen, "onceki": onceki, "onceki_k": onceki_k,
                                     "borc": eski.get("borc", 0), "vade": eski.get("vade", 0)}
                    kaydet()
                    msg += ("\n🧾 Fiyata %10 TDV dahildir."
                            "\n⚠️ **Dikkat:** PREMIUM her ay **otomatik yenilenir**, iptal yok. İlk **24 saat** içinde `td!premiumiade` ile iade alabilirsin. "
                            "Yenileme parasını ödemezsen **3 gün** sonra icra memurları cüzdanındaki ve bankandaki her şeye el koyar.")
                return ok, msg

            sinif.satin_al = satin_al
            sinif._v62 = True


async def kur(bot, g):
    yukle()
    await bot.add_cog(V62Cog(bot))
    abonelik_yama(bot)
    ultra_fiyat_ayarla()
    bot.loop.create_task(ultra_dongu())
    bot.loop.create_task(abonelik_dongu(bot))
    m = sys.modules.get("v20_ai")
    if m is not None and hasattr(m, "HizliAI") and not getattr(m.HizliAI, "_v62", False):
        orj = m.HizliAI.ai_cevapla

        async def ai_cevapla(self, kullanici, kanal_id, soru, *a, **kw):
            if len(soru or "") <= 60 and re.search(r"be[ğg]enmedim|k[öo]t[üu] (bir )?cevap|cevab[ıi]n (çok )?k[öo]t[üu]", (soru or "").lower()):
                return "Modelimi değiştirebilirim👍🤑 (`td!model`)"
            try:
                if len(soru or "") <= 150:
                    _t = sadelestir(soru or "")
                    if SEN_MISIN.search(_t):
                        return "evet"
                    if CIDDI_MI.search(_t):
                        return "evet ciddiyim"
                if hikaye_kontrol(kanal_id, kullanici.id, soru or ""):
                    return KITAP
                ms = kw.get("mesaj")
                if (ms is not None and HIKAYE_ISTE.search(sadelestir(soru or "")) and len(soru) <= 200
                        and kullanici.id not in _KITAP_ISLEM
                        and time.time() - _KITAP_SON.get(kullanici.id, 0) >= KITAP_BEKLEME):
                    asyncio.get_running_loop().create_task(kitap_gonder(ms.channel, kullanici, soru, ms))
                    return "bi dakka bekle sana 10 sayfalık kitap yazıyom"
            except Exception:
                pass
            c = await orj(self, kullanici, kanal_id, soru, *a, **kw)
            if not getattr(c, "ok", False):
                return c
            yeni = type(c)(str(c) + "\n-# DlaxBot hata yapabilir.")
            yeni.__dict__.update(c.__dict__)
            return yeni

        m.HizliAI.ai_cevapla = ai_cevapla
        m.HizliAI._v62 = True
