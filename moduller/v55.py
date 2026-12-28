# -*- coding: utf-8 -*-
"""
THEDLAX BOT v5.0 - Toksiklik uyarısı (ceza vermez), yapay zeka özellikleri: kural özeti, günlük haber özeti, AI quiz.
AI çağrıları v37.gemini_metin üzerinden; kota bittiğinde nazik hata verir, komutlar çökmez. Veri: veri_v55.json
"""
import os
import sys
import json
import time
import random
import asyncio
import datetime
import urllib.request
import xml.etree.ElementTree as ET

import discord
from discord.ext import commands

DOSYA = "veri_v55.json"
TR = datetime.timezone(datetime.timedelta(hours=3))
DURUM = {"kirli": False}
veri = {"toksik": {}, "haber": {"guild": [], "gun": ""}, "hk": {}}
HABER_RSS = "https://feeds.bbci.co.uk/turkce/rss.xml"
HAKARET = ["aptal", "salak", "gerizekalı", "gerzek", "dangalak", "ahmak", "embesil", "defol", "geber", "şerefsiz", "pislik", "çöp insan"]
son_uyari = {}
son_ozet = {}


def m(ad):
    return sys.modules[ad]


def para(n):
    return f"{int(n):,}".replace(",", ".")


def bugun():
    return datetime.datetime.now(TR).strftime("%Y-%m-%d")


def hafta():
    t = datetime.datetime.now(TR).isocalendar()
    return f"{t[0]}-W{t[1]:02d}"


def isaretle():
    DURUM["kirli"] = True


def ver(uid, n):
    m("v15").eko_ekle(0, int(uid), int(n))
    m("v15").isaretle()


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
        print(f"v55 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v55 verisi kaydedilemedi: {e!r}")


async def kaydet_dongusu():
    while True:
        await asyncio.sleep(60)
        if DURUM["kirli"]:
            kaydet()


async def ai(istem, sistem):
    """(metin, hata) döner; hata None ise metin geçerli."""
    try:
        mod = m("v37")
        return await asyncio.to_thread(mod.gemini_metin, istem, sistem, mod.anahtar_sec(False))
    except Exception as e:
        return None, type(e).__name__


# ======================================================================= toksiklik
def toksik_puan(metin):
    ic = metin.lower()
    p = 0
    if any(k in ic for k in HAKARET):
        p += 2
    try:
        if sys.modules["__main__"].kufur_var_mi(metin):
            p += 2
    except Exception:
        pass
    harf = [c for c in metin if c.isalpha()]
    if len(harf) >= 12 and sum(1 for c in harf if c.isupper()) / len(harf) > 0.7:
        p += 1
    if metin.count("!") >= 4:
        p += 1
    return p


# ======================================================================= haber
HABER_KAYNAKLARI = [("BBC Türkçe", "https://feeds.bbci.co.uk/turkce/rss.xml"),
                    ("TRT Haber", "https://www.trthaber.com/sondakika.rss"),
                    ("CNN Türk", "https://www.cnnturk.com/feed/rss/all/news")]
_haber_onbellek = {"zaman": 0, "veri": None}


def rss_cek():
    """(kaynak adı, [(başlık, link), ...]) — ilk çalışan kaynak kullanılır."""
    son = None
    for ad, url in HABER_KAYNAKLARI:
        try:
            r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(r, timeout=10) as c:
                kok = ET.fromstring(c.read())
            liste = [((i.findtext("title") or "").strip(), (i.findtext("link") or "").strip()) for i in kok.iter("item")]
            liste = [x for x in liste if x[0]][:8]
            if liste:
                return ad, liste
        except Exception as e:
            son = e
            print(f"v55 haber kaynağı başarısız ({ad}): {e!r}")
    raise RuntimeError(f"hiçbir haber kaynağı açılmadı: {son!r}")


async def haber_metni():
    """(metin, kaynak) döner. Yapay zeka 15 sn içinde yanıt vermezse başlıkları bağlantılı gösterir. 20 dk önbellek."""
    if _haber_onbellek["veri"] and time.time() - _haber_onbellek["zaman"] < 1200:
        return _haber_onbellek["veri"]
    try:
        kaynak, liste = await asyncio.to_thread(rss_cek)
    except Exception as e:
        print(f"v55 haber alınamadı: {e!r}")
        return None
    baslik_yazi = "\n".join(f"▸ [{b[:110]}]({l})" if l else f"▸ {b[:110]}" for b, l in liste[:7])
    ozet = None
    try:
        ozet, hata = await asyncio.wait_for(
            ai("Başlıklar:\n" + "\n".join(f"- {b}" for b, _ in liste),
               "Verilen haber başlıklarını Türkçe, tarafsız ve kısa 5 maddede özetle. Başlıkta olmayan bilgi ekleme, yorum yapma."), 15)
    except Exception:
        ozet = None
    if ozet and ozet.strip():
        metin = "**🤖 Kısa özet**\n" + ozet.strip()[:1700] + "\n\n**📌 Başlıklar**\n" + baslik_yazi
    else:
        metin = baslik_yazi
    sonuc = (metin[:3900], kaynak)
    _haber_onbellek["zaman"], _haber_onbellek["veri"] = time.time(), sonuc
    return sonuc


async def haber_embed():
    t = await haber_metni()
    if t is None:
        return None
    metin, kaynak = t
    e = discord.Embed(title="📰 Günün haber özeti", description=metin, color=0xFFCC00)
    e.set_footer(text=f"Kaynak: {kaynak} • td!haber")
    return e


_MEDYA = "{http://search.yahoo.com/mrss/}"


def _og_resim(link):
    import re
    try:
        r = urllib.request.Request(link, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(r, timeout=8) as c:
            html = c.read(200000).decode("utf-8", "ignore")
        mm = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html) or \
            re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image', html)
        return mm.group(1) if mm else None
    except Exception:
        return None


KATEGORILER = {
    "gundem": ("🇹🇷 Gündem", [("TRT Haber", "https://www.trthaber.com/gundem_articles.rss"), ("CNN Türk", "https://www.cnnturk.com/feed/rss/turkiye/news"), ("Hürriyet", "https://www.hurriyet.com.tr/rss/gundem")]),
    "ekonomi": ("💰 Ekonomi", [("TRT Haber", "https://www.trthaber.com/ekonomi_articles.rss"), ("CNN Türk", "https://www.cnnturk.com/feed/rss/ekonomi/news"), ("Hürriyet", "https://www.hurriyet.com.tr/rss/ekonomi")]),
    "spor": ("⚽ Spor", [("TRT Haber", "https://www.trthaber.com/spor_articles.rss"), ("CNN Türk", "https://www.cnnturk.com/feed/rss/spor/news"), ("Hürriyet", "https://www.hurriyet.com.tr/rss/spor")]),
    "dunya": ("🌍 Dünya", [("BBC Türkçe", "https://feeds.bbci.co.uk/turkce/rss.xml"), ("TRT Haber", "https://www.trthaber.com/dunya_articles.rss"), ("CNN Türk", "https://www.cnnturk.com/feed/rss/dunya/news")]),
    "teknoloji": ("💻 Teknoloji", [("TRT Haber", "https://www.trthaber.com/bilim_teknoloji_articles.rss"), ("Hürriyet", "https://www.hurriyet.com.tr/rss/teknoloji")]),
    "saglik": ("🩺 Sağlık", [("TRT Haber", "https://www.trthaber.com/saglik_articles.rss"), ("CNN Türk", "https://www.cnnturk.com/feed/rss/saglik/news")]),
    "magazin": ("🎬 Magazin", [("CNN Türk", "https://www.cnnturk.com/feed/rss/magazin/news"), ("Hürriyet", "https://www.hurriyet.com.tr/rss/magazin")]),
}


def haberler_cek(kaynaklar=None):
    """Resimli haber listesi: [{baslik, link, ozet, resim, kaynak}]. İlk çalışan kaynak kullanılır."""
    import re
    son = None
    for ad, url in (kaynaklar or HABER_KAYNAKLARI):
        try:
            r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(r, timeout=10) as c:
                kok = ET.fromstring(c.read())
            liste = []
            for i in kok.iter("item"):
                b = (i.findtext("title") or "").strip()
                if not b:
                    continue
                res = None
                for et in (_MEDYA + "thumbnail", _MEDYA + "content", "enclosure", "image"):
                    x = i.find(et)
                    if x is not None and (x.get("url") or (x.text or "").startswith("http")):
                        res = x.get("url") or x.text.strip()
                        break
                ham = i.findtext("description") or ""
                d = " ".join(re.sub(r"<[^>]+>", " ", ham).split())
                if res is None:
                    mm = re.search(r'<img[^>]+src=["\']([^"\']+)', ham)
                    res = mm.group(1) if mm else None
                liste.append({"baslik": b, "link": (i.findtext("link") or "").strip(), "ozet": d[:300], "resim": res, "kaynak": ad})
                if len(liste) >= 30:
                    break
            if liste:
                return liste
        except Exception as e:
            son = e
            print(f"v55 haber kaynağı başarısız ({ad}): {e!r}")
    raise RuntimeError(f"hiçbir haber kaynağı açılmadı: {son!r}")


async def haber_sec(gorulen, kategori=None, havuz=None):
    """Görülmemiş rastgele bir haber döner (kategori verilmezse rastgele kategori). Yoksa None."""
    kat = kategori if kategori in KATEGORILER else random.choice(list(havuz or KATEGORILER))
    ad, kaynaklar = KATEGORILER[kat]
    kaynaklar = list(kaynaklar)
    random.shuffle(kaynaklar)
    try:
        liste = await asyncio.to_thread(haberler_cek, kaynaklar)
    except Exception as e:
        print(f"v55 haber alınamadı ({kat}): {e!r}")
        return None
    yeni = [h for h in liste if not (h["link"] and h["link"] in gorulen)]
    if not yeni:
        return None
    h = random.choice(yeni[:12])
    if h["link"]:       # RSS küçük resim verir; sayfadaki büyük resim varsa onu kullan
        buyuk = await asyncio.to_thread(_og_resim, h["link"])
        h["resim"] = buyuk or h["resim"]
    h["kategori"] = ad
    return h


def tek_haber_embed(h):
    e = discord.Embed(title=("📰 " + h["baslik"])[:250], url=h["link"] or None, description=h["ozet"] or None, color=0xFFCC00)
    if h["resim"]:
        e.set_image(url=h["resim"])
    e.set_footer(text=f"{h.get('kategori', '')} • Kaynak: {h['kaynak']} • td!haber • td!haberkur")
    return e


async def saatlik_dongu(bot):
    await bot.wait_until_ready()
    while True:
        try:
            zaman = int(time.time() // 3600)
            for gid, a in list(veri["hk"].items()):
                if a.get("saat") == zaman:
                    continue
                ch = bot.get_channel(a.get("kanal", 0))
                if ch is None:
                    continue
                h = await haber_sec(a.setdefault("gorulen", []), None, a.get("kat") or None)
                a["saat"] = zaman
                isaretle()
                if h is None:
                    continue
                a["gorulen"] = (a["gorulen"] + [h["link"]])[-30:]
                try:
                    await ch.send(embed=tek_haber_embed(h))
                except discord.HTTPException:
                    pass
                await asyncio.sleep(2)
        except asyncio.CancelledError:
            raise
        except Exception as ex:
            print(f"v55 saatlik haber hatası: {ex!r}")
        await asyncio.sleep(120)


async def dongu(bot):
    await bot.wait_until_ready()
    while True:
        try:
            z = datetime.datetime.now(TR)
            h = veri["haber"]
            if z.hour >= 9 and h["gun"] != bugun():
                h["gun"] = bugun()
                isaretle()
                kaydet()
                if h["guild"]:
                    e = await haber_embed()
                    if e is not None:
                        for gid in list(h["guild"]):
                            g = bot.get_guild(int(gid))
                            ch = m("v41").kanal_sec(g) if g else None
                            if ch is not None:
                                try:
                                    await ch.send(embed=e)
                                except discord.HTTPException:
                                    pass
                            await asyncio.sleep(1)
        except asyncio.CancelledError:
            raise
        except Exception as ex:
            print(f"v55 döngü hatası: {ex!r}")
        await asyncio.sleep(300)


class HaberView(discord.ui.View):
    def __init__(self, cog, kanal_id):
        super().__init__(timeout=300)
        self.cog, self.kanal_id = cog, kanal_id
        for k, (ad, _) in KATEGORILER.items():
            b = discord.ui.Button(label=ad.split(" ", 1)[1], emoji=ad.split(" ", 1)[0], row=0 if len(self.children) < 4 else 1)
            b.callback = self._cb(k)
            self.add_item(b)
        r = discord.ui.Button(label="Rastgele", emoji="🎲", style=discord.ButtonStyle.primary, row=1)
        r.callback = self._cb(None)
        self.add_item(r)

    async def getir(self, kat):
        gorulen = self.cog.son_gosterilen.setdefault(self.kanal_id, [])
        h = await haber_sec(gorulen, kat)
        if h is None and gorulen:
            gorulen.clear()
            h = await haber_sec(gorulen, kat)
        if h is None:
            return None
        gorulen.append(h["link"])
        del gorulen[:-40]
        return tek_haber_embed(h)

    def _cb(self, kat):
        async def cb(it):
            await it.response.defer()
            e = await self.getir(kat)
            if e is None:
                return await it.followup.send("😴 Haber alınamadı, biraz sonra dene.", ephemeral=True)
            await it.message.edit(embed=e, view=self)
        return cb


class HaberKatView(discord.ui.View):
    def __init__(self, sahip, gid):
        super().__init__(timeout=180)
        self.sahip, self.gid = sahip, gid
        sec = discord.ui.Select(placeholder="Kategoriler...", min_values=0, max_values=len(KATEGORILER),
                                options=[discord.SelectOption(label=ad.split(" ", 1)[1], emoji=ad.split(" ", 1)[0], value=k) for k, (ad, _) in KATEGORILER.items()])
        sec.callback = self._sec
        self.sec = sec
        self.add_item(sec)

    async def interaction_check(self, it):
        if it.user.id != self.sahip:
            await it.response.send_message("Bunu komutu yazan kullanabilir.", ephemeral=True)
            return False
        return True

    async def _sec(self, it):
        a = veri["hk"].get(self.gid)
        if a is not None:
            a["kat"] = list(self.sec.values)
            isaretle()
        await it.response.edit_message(content="✅ Kaydedildi: " + (", ".join(KATEGORILER[k][0] for k in self.sec.values) or "hepsi sırayla"), view=None)


class V55Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.son_gosterilen = {}

    @commands.Cog.listener()
    async def on_message(self, mesaj):
        if mesaj.author.bot or mesaj.guild is None or not mesaj.content:
            return
        t = veri["toksik"].get(str(mesaj.guild.id))
        if not t or not t["ac"]:
            return
        if toksik_puan(mesaj.content) < t["esik"]:
            return
        w = t["hafta"]
        if w.get("_h") != hafta():
            w.clear()
            w["_h"] = hafta()
        w[str(mesaj.author.id)] = w.get(str(mesaj.author.id), 0) + 1
        isaretle()
        if time.time() - son_uyari.get(mesaj.author.id, 0) > 300:
            son_uyari[mesaj.author.id] = time.time()
            try:
                await mesaj.reply("🕊️ Sakin kalalım, herkes için saygılı bir ortam olsun. (Bu sadece bir hatırlatma, ceza değil.)", mention_author=False, delete_after=15)
            except discord.HTTPException:
                pass

    @commands.command(name="toksik", usage="ac|kapat|esik <1-4>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def toksik(self, ctx, islem: str = "", sayi: int = 2):
        """🕊️ Toksik dil uyarısı: hakaret/küfür/BAĞIRMA tespit edince nazik hatırlatma yapar (silmez, ceza vermez)"""
        t = veri["toksik"].setdefault(str(ctx.guild.id), {"ac": False, "esik": 2, "hafta": {}})
        if islem.lower() == "ac":
            t["ac"] = True
        elif islem.lower() in ("kapat", "kapa"):
            t["ac"] = False
        elif islem.lower() == "esik":
            t["esik"] = max(1, min(4, sayi))
        isaretle()
        await ctx.send(f"🕊️ Toksik dil uyarısı: **{'AÇIK' if t['ac'] else 'KAPALI'}** • Hassasiyet eşiği: {t['esik']} (1 çok hassas, 4 az) • `td!toksikrapor`")

    @commands.command(name="toksikrapor")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def toksikrapor(self, ctx):
        """📋 Bu hafta en çok uyarı alan üyeler"""
        t = veri["toksik"].get(str(ctx.guild.id))
        w = {k: v for k, v in (t["hafta"].items() if t else []) if k != "_h"}
        if not w:
            return await ctx.send("📋 Bu hafta uyarı yok. 🕊️")
        top = sorted(w.items(), key=lambda x: -x[1])[:10]
        await ctx.send("📋 **Bu hafta toksik dil uyarıları**\n" + "\n".join(f"{i + 1}. <@{u}> — {n}" for i, (u, n) in enumerate(top)), allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="kuralozet", aliases=["kuralozeti"], usage="[#kanal]")
    @commands.guild_only()
    async def kuralozet(self, ctx, kanal: discord.TextChannel = None):
        """📜 Kural kanalını yapay zekayla 5 maddede özetler"""
        if time.time() - son_ozet.get(ctx.guild.id, 0) < 60:
            return await ctx.send("⏳ Dakikada bir kez kullanılabilir.")
        kanal = kanal or next((c for c in ctx.guild.text_channels if "kural" in c.name.lower()), None)
        if kanal is None:
            return await ctx.send("❌ Kural kanalı bulunamadı. `td!kuralozet #kanal` yaz.")
        if not kanal.permissions_for(ctx.guild.me).read_message_history or not kanal.permissions_for(ctx.author).read_messages:
            return await ctx.send("❌ O kanalı okuyamıyorum ya da sen göremiyorsun.")
        son_ozet[ctx.guild.id] = time.time()
        parca = []
        async for x in kanal.history(limit=15, oldest_first=True):
            if x.clean_content:
                parca.append(x.clean_content)
            for e in x.embeds:
                parca.append(f"{e.title or ''} {e.description or ''}")
        metin = "\n".join(parca).strip()[:4000]
        if not metin:
            return await ctx.send("❌ Kanalda okunacak metin yok.")
        async with ctx.typing():
            ozet, hata = await ai(metin, "Aşağıdaki sunucu kurallarını Türkçe, en fazla 5 kısa madde halinde özetle. Metinde olmayan kural ekleme.")
        if not ozet:
            return await ctx.send("😴 Yapay zeka şu an yanıt vermiyor (kota/yoğunluk). Kuralları doğrudan buradan okuyabilirsin: " + kanal.mention)
        await ctx.send(embed=discord.Embed(title=f"📜 {ctx.guild.name} kuralları (özet)", description=ozet.strip()[:3800], color=0xFFCC00))

    @commands.command(name="haber", aliases=["haberler", "sonhaber"], usage="[gundem|ekonomi|spor|dunya|teknoloji|saglik|magazin|ozet]")
    @commands.guild_only()
    async def haber(self, ctx, islem: str = ""):
        """📰 Resimli haber: butonlarla kategori seç (gündem, ekonomi, spor, dünya, teknoloji, sağlık, magazin) • `td!haber ozet` liste+özet"""
        islem = islem.lower().translate(str.maketrans("ğüşıöç", "gusioc"))
        if islem in ("ozet", "liste"):
            async with ctx.typing():
                e = await haber_embed()
            if e is None:
                return await ctx.send("😴 Haberler şu an alınamadı, biraz sonra tekrar dene.")
            return await ctx.send(embed=e)
        v = HaberView(self, ctx.channel.id)
        async with ctx.typing():
            e = await v.getir(islem if islem in KATEGORILER else None)
        if e is None:
            return await ctx.send("😴 Haberler şu an alınamadı, biraz sonra tekrar dene.")
        await ctx.send(embed=e, view=v)

    @commands.command(name="haberkategori", usage="[kategoriler]")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def haberkategori(self, ctx):
        """📰 Saatlik haber kanalında hangi kategoriler paylaşılsın? (menüden seç)"""
        if str(ctx.guild.id) not in veri["hk"]:
            return await ctx.send("❌ Önce `td!haberkur` ile haber kanalını aç.")
        v = HaberKatView(ctx.author.id, str(ctx.guild.id))
        await ctx.send("Saatlik haberde paylaşılacak kategorileri seç (hiçbiri seçili değilse hepsi sırayla gelir):", view=v)

    @commands.command(name="haberkur", usage="[#kanal]")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def haberkur(self, ctx, kanal: discord.TextChannel = None):
        """📰 Haber kanalı açar: saatte bir resimli haber paylaşılır (kanal yoksa kendisi oluşturur)"""
        if kanal is None:
            kanal = next((c for c in ctx.guild.text_channels if c.name.endswith("haberler") or c.name.endswith("haber")), None)
        if kanal is None:
            if not ctx.guild.me.guild_permissions.manage_channels:
                return await ctx.send("❌ Kanal açma iznim yok. Kanalı kendin açıp `td!haberkur #kanal` yaz.")
            try:
                kanal = await ctx.guild.create_text_channel("📰・haberler", topic="Saatte bir güncel haber (td!haberkur)", reason="td!haberkur")
            except discord.HTTPException:
                return await ctx.send("❌ Kanal açılamadı. Kanalı kendin açıp `td!haberkur #kanal` yaz.")
        if not kanal.permissions_for(ctx.guild.me).send_messages:
            return await ctx.send("❌ O kanala yazma iznim yok.")
        veri["hk"][str(ctx.guild.id)] = {"kanal": kanal.id, "gorulen": [], "saat": 0}
        isaretle()
        await ctx.send(f"📰 Haber kanalı: {kanal.mention} — saatte bir haber paylaşacağım, ilk haber hemen geliyor. Kapatmak için `td!haberkapat`.")

    @commands.command(name="haberkapat")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def haberkapat(self, ctx):
        """📰 Saatlik haber paylaşımını kapatır"""
        veri["hk"].pop(str(ctx.guild.id), None)
        isaretle()
        await ctx.send("📰 Saatlik haber kapatıldı. (Kanalı silmedim.)")


async def kur(bot, g):
    yukle()
    await bot.add_cog(V55Cog(bot))
    bot._v55_kayit = asyncio.create_task(kaydet_dongusu())
    bot._v55_dongu = asyncio.create_task(dongu(bot))
    bot._v55_saatlik = asyncio.create_task(saatlik_dongu(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🧠 AI & Güvenli ortam (v5.0)"] = [
            "`haber` resimli haber (`haber ozet` liste)  •  `haberkur [#kanal]` saatlik haber kanalı  •  `haberkategori`  •  `haberkapat`  •  `kuralozet [#kanal]` Kural özeti",
            "`toksik ac|kapat|esik` Nazik toksik dil uyarısı (ceza vermez)  •  `toksikrapor` Haftalık uyarı listesi",
        ]
