# -*- coding: utf-8 -*-
"""
v2.8 — Depolama, açılış/kapanış duyurusu ve sunucu şablonu

  💾 Depolama   : td!depolama                  disk + klasör boyutları (en büyükten küçüğe)
                  td!depolama temizle          eski geri yükleme zip'leri (en yeni 3 kalır), __pycache__, *.tmp
                  td!depolama limit <MB>       bot klasörü bu boyuta yaklaşınca uyar (kapat = limit yok)
                  Arka planda 30 dakikada bir kontrol eder; yer azsa önce kendisi temizler,
                  yetmezse hata kanalına (yoksa bot sahibine DM) uyarı atar.
  📢 Duyuru     : Bot açılınca ve (SIGTERM/Ctrl+C ile) kapanırken sunucunun duyuru kanalına haber verir.
                  td!botduyuru [ac | kapat | #kanal | test]
                  Kanal seçilmezse adında "duyuru" geçen kanal kullanılır.
  🗂️ Şablon     : td!sunucusablon liste | kaydet <ad> | goster <ad> | uygula <ad> evet | sil <ad>
                  Sunucudaki TÜM kategori ve kanallar (izinleriyle) şablon olarak kaydedilir.
                  Uygulama hiçbir şeyi silmez, sadece eksik olanları oluşturur.

Veri: veri_v28.json (otomatik yedeğe girer). Son çalışma zamanı: son_nefes.txt (yedeğe girmez).
"""
import os
import sys
import json
import glob
import time
import shutil
import signal
import asyncio
import datetime

import discord
from discord.ext import commands

DOSYA = "veri_v28.json"
NEFES = "son_nefes.txt"
NO_PING = discord.AllowedMentions.none()
MB = 1024 * 1024
SABLON_MAX = 20
BEKCI_ARALIK = 30 * 60           # depolama kontrolü (saniye)
UYARI_ARALIK = 6 * 3600          # aynı uyarı en sık bu kadar sürede bir
KAPANIS_SURE = 5                 # kapanış duyurusu için en fazla bekleme (saniye)

veri = {"sablonlar": {}, "duyuru": {}, "limit_mb": None}
G = {}


# ---------------------------------------------------------------------- veri
def yukle():
    if os.path.exists(DOSYA):
        try:
            with open(DOSYA, encoding="utf-8") as f:
                veri.update(json.load(f))
        except (OSError, ValueError) as e:
            print(f"v28 verisi okunamadı: {e!r}")
    veri.setdefault("sablonlar", {})
    veri.setdefault("duyuru", {})
    veri.setdefault("limit_mb", None)


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
    except OSError as e:
        print(f"v28 verisi kaydedilemedi: {e!r}")


def emb28(baslik, aciklama="", renk=0x5865F2):
    return discord.Embed(title=baslik, description=aciklama, color=renk)


# ---------------------------------------------------------------------- depolama
def insan(n):
    n = float(n)
    for birim in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or birim == "TB":
            return f"{n:.0f} {birim}" if birim == "B" else f"{n:.1f} {birim}"
        n /= 1024


def boyut(yol):
    """Dosya ya da klasörün toplam boyutu (sembolik bağlara girmez)."""
    try:
        if os.path.islink(yol):
            return 0
        if os.path.isfile(yol):
            return os.path.getsize(yol)
        toplam = 0
        for kok, _klasorler, dosyalar in os.walk(yol):
            for d in dosyalar:
                p = os.path.join(kok, d)
                try:
                    if not os.path.islink(p):
                        toplam += os.path.getsize(p)
                except OSError:
                    pass
        return toplam
    except OSError:
        return 0


def klasor_ozet():
    """Bot klasöründeki her öğenin boyutu, büyükten küçüğe: [(ad, bayt)]"""
    satirlar = []
    try:
        for ad in os.listdir("."):
            satirlar.append((ad + ("/" if os.path.isdir(ad) else ""), boyut(ad)))
    except OSError:
        pass
    satirlar.sort(key=lambda x: x[1], reverse=True)
    return satirlar


def disk_durumu():
    try:
        t, k, b = shutil.disk_usage(".")
        return t, k, b
    except OSError:
        return 0, 0, 0


def temizlik_yap():
    """Güvenle silinebilenleri siler. (silinen_adet, kurtarilan_bayt, [ayrıntı])"""
    adet, kurtarilan, ayrinti = 0, 0, []

    # 1) geri yüklemeden önce alınan eski kopyalar (en yeni 3 kalsın)
    zipler = sorted(glob.glob(os.path.join("yedekler", "onceki-*.zip")), key=os.path.getmtime, reverse=True)
    n = 0
    for p in zipler[3:]:
        try:
            b = os.path.getsize(p)
            os.remove(p)
            n += 1
            kurtarilan += b
        except OSError:
            pass
    if n:
        adet += n
        ayrinti.append(f"yedekler/: {n} eski zip")

    # 2) __pycache__
    n = 0
    for kok, klasorler, _ in os.walk("."):
        if "__pycache__" in klasorler:
            klasorler.remove("__pycache__")
            yol = os.path.join(kok, "__pycache__")
            b = boyut(yol)
            shutil.rmtree(yol, ignore_errors=True)
            if not os.path.exists(yol):
                n += 1
                kurtarilan += b
    if n:
        adet += n
        ayrinti.append(f"__pycache__: {n} klasör")

    # 3) artık geçici dosyalar (yazılmakta olanlara dokunmamak için 1 dakikadan eski olanlar)
    n = 0
    for p in glob.glob("*.tmp"):
        try:
            if time.time() - os.path.getmtime(p) > 60:
                b = os.path.getsize(p)
                os.remove(p)
                n += 1
                kurtarilan += b
        except OSError:
            pass
    if n:
        adet += n
        ayrinti.append(f"*.tmp: {n} dosya")
    return adet, kurtarilan, ayrinti


def sorunlari_bul():
    """Depolama sorunlarının listesi (boşsa sorun yok)."""
    sorun = []
    t, k, b = disk_durumu()
    if t and b < max(300 * MB, t * 0.10):
        sorun.append(f"Diskte sadece **{insan(b)}** boş kaldı (toplam {insan(t)}).")
    limit = veri.get("limit_mb")
    if limit:
        bb = boyut(".")
        if bb > limit * MB * 0.9:
            sorun.append(f"Bot klasörü **{insan(bb)}**, belirlenen limit {limit} MB'ın %90'ını geçti.")
    return sorun


async def yoneticiye_haber(bot, embed):
    """Önce hata kanalı, olmazsa bot sahibine DM."""
    v25 = sys.modules.get("v25")
    try:
        if v25 is not None:
            kid = v25.hata_kanal_id()
            kanal = await v25.kanal_getir(bot, kid) if kid else None
            if kanal is not None:
                await kanal.send(embed=embed)
                return True
    except Exception as e:
        print(f"v28 hata kanalına yazılamadı: {e!r}")
    try:
        app = await bot.application_info()
        await app.owner.send(embed=embed)
        return True
    except Exception as e:
        print(f"v28 sahibe DM atılamadı: {e!r}")
    return False


async def depolama_bekcisi(bot):
    await bot.wait_until_ready()
    son_uyari = 0
    while not bot.is_closed():
        try:
            sorun = await asyncio.to_thread(sorunlari_bul)
            if sorun:
                adet, kurtarilan, ayrinti = await asyncio.to_thread(temizlik_yap)
                if adet:
                    sorun = await asyncio.to_thread(sorunlari_bul)
                if sorun and time.time() - son_uyari > UYARI_ARALIK:
                    ozet = await asyncio.to_thread(klasor_ozet)
                    en_buyuk = "\n".join(f"• `{a}` — {insan(b)}" for a, b in ozet[:5])
                    e = emb28("⚠️ Depolama dolmak üzere",
                              "\n".join(sorun)
                              + (f"\n🧹 Otomatik temizlik: {insan(kurtarilan)} yer açıldı." if adet else "")
                              + f"\n\n**En büyükler:**\n{en_buyuk}\n\n`td!depolama` ile ayrıntıya bak.", 0xFEE75C)
                    if await yoneticiye_haber(bot, e):
                        son_uyari = time.time()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"v28 depolama bekçisi hatası: {e!r}")
        await asyncio.sleep(BEKCI_ARALIK)


# ---------------------------------------------------------------------- açılış / kapanış duyurusu
def nefes_yaz(temiz=False):
    try:
        with open(NEFES, "w", encoding="utf-8") as f:
            f.write(f"{int(time.time())} {'temiz' if temiz else 'calisiyor'}")
    except OSError:
        pass


def nefes_oku():
    try:
        with open(NEFES, encoding="utf-8") as f:
            ts, durum = f.read().split()
        return float(ts), durum == "temiz"
    except (OSError, ValueError):
        return None, False


async def nefes_dongusu(bot):
    while not bot.is_closed():
        if not getattr(bot, "_v28_kapaniyor", False):
            nefes_yaz(False)
        await asyncio.sleep(60)


def sure_yaz(sn):
    sn = int(sn)
    if sn < 90:
        return f"{sn} saniye"
    dk = sn // 60
    if dk < 120:
        return f"{dk} dakika"
    sa = dk // 60
    if sa < 48:
        return f"{sa} saat {dk % 60} dakika"
    return f"{sa // 24} gün"


def duyuru_kanali(g):
    d = veri["duyuru"].get(str(g.id), {})
    if d.get("aktif") is False:
        return None
    try:                                         # kanal ayarı gerekmez: sohbet kanalı otomatik seçilir
        k = __import__("sys").modules["v41"].kanal_sec(g)
        if k is not None:
            return k
    except Exception:
        pass
    k = g.get_channel(d.get("kanal") or 0)
    if k is None:
        adaylar = [c for c in g.text_channels if "duyuru" in c.name.lower() and "log" not in c.name.lower()]
        adaylar.sort(key=lambda c: (not c.is_news(), c.position))
        for c in adaylar:
            p = c.permissions_for(g.me)
            if p.view_channel and p.send_messages and p.embed_links:
                return c
        return None
    p = k.permissions_for(g.me)
    return k if (p.view_channel and p.send_messages and p.embed_links) else None


async def duyuru_at(g, embed):
    k = duyuru_kanali(g)
    if k is None:
        return False
    try:
        await k.send(embed=embed, allowed_mentions=NO_PING)
        return True
    except discord.HTTPException as e:
        print(f"v28 duyuru gönderilemedi ({g.name}): {e!r}")
        return False


def acilis_embed(onceki):
    son, temiz = onceki
    if son is None:
        ek = "Bot çevrimiçi, komutlar çalışıyor."
    else:
        fark = time.time() - son
        if fark < 90:
            ek = "Kısa bir yeniden başlatma yaptım, her şey çalışıyor."
        else:
            ek = (f"Yaklaşık **{sure_yaz(fark)}** kapalıydım, "
                  + ("bakım için kapatılmıştım." if temiz else "beklenmedik şekilde durmuştum.")
                  + " Şimdi geri döndüm, komutlar çalışıyor.")
    return emb28("🟢 Bot geri döndü", ek, 0x57F287)


async def kapanis(bot):
    if getattr(bot, "_v28_kapaniyor", False):
        return
    bot._v28_kapaniyor = True
    nefes_yaz(True)
    await bot.close()                            # "Bot kapanıyor" duyurusu kaldırıldı (istek üzerine)


def sinyal_bagla(bot):
    """SIGTERM / Ctrl+C gelince önce duyuru, sonra düzgün kapanış. Windows'ta sessizce atlanır."""
    loop = asyncio.get_running_loop()
    sinyaller = (signal.SIGTERM, signal.SIGINT)

    def tetik():
        for s in sinyaller:                        # ikinci Ctrl+C normal davransın
            try:
                loop.remove_signal_handler(s)
            except Exception:
                pass
        bot._v28_gorev = asyncio.create_task(kapanis(bot))

    for s in sinyaller:
        try:
            loop.add_signal_handler(s, tetik)
        except (NotImplementedError, RuntimeError, ValueError):
            pass


# ---------------------------------------------------------------------- sunucu şablonu
def ow_kaydet(kanal):
    liste = []
    for hedef, ow in kanal.overwrites.items():
        if isinstance(hedef, discord.Role):
            a, d = ow.pair()
            liste.append({"rol": hedef.name, "everyone": hedef.is_default(), "a": a.value, "d": d.value})
    return liste


def tip_adi(c):
    t = c.type
    if t == discord.ChannelType.news:
        return "news"
    if t == discord.ChannelType.voice:
        return "voice"
    if t == discord.ChannelType.stage_voice:
        return "stage"
    if t == discord.ChannelType.forum:
        return "forum"
    return "text"


def kanal_kaydet(c):
    return {
        "ad": c.name, "tip": tip_adi(c), "konu": getattr(c, "topic", None) or "",
        "nsfw": bool(getattr(c, "nsfw", False)), "yavas": int(getattr(c, "slowmode_delay", 0) or 0),
        "bitrate": int(getattr(c, "bitrate", 0) or 0), "limit": int(getattr(c, "user_limit", 0) or 0),
        "ow": ow_kaydet(c),
    }


def sablon_cek(g):
    kategoriler = []
    for kat in sorted(g.categories, key=lambda c: c.position):
        kanallar = sorted(kat.channels, key=lambda c: c.position)
        kategoriler.append({"ad": kat.name, "ow": ow_kaydet(kat), "kanallar": [kanal_kaydet(c) for c in kanallar]})
    basta = sorted((c for c in g.channels if not isinstance(c, discord.CategoryChannel) and c.category is None),
                   key=lambda c: c.position)
    return {"kategoriler": kategoriler, "kategorisiz": [kanal_kaydet(c) for c in basta]}


def sablon_say(s):
    kat = len(s["kategoriler"])
    kan = len(s["kategorisiz"]) + sum(len(k["kanallar"]) for k in s["kategoriler"])
    return kat, kan


def ow_olustur(g, liste):
    d = {}
    for o in liste:
        rol = g.default_role if o.get("everyone") else discord.utils.get(g.roles, name=o.get("rol"))
        if rol is None:
            continue
        d[rol] = discord.PermissionOverwrite.from_pair(discord.Permissions(o["a"]), discord.Permissions(o["d"]))
    return d


async def kanal_olustur(g, k, kat, sebep):
    ow = ow_olustur(g, k.get("ow", []))
    kw = {"overwrites": ow, "reason": sebep}
    if kat is not None:
        kw["category"] = kat
    tip = k["tip"]
    konu = k.get("konu") or None
    if tip == "voice":
        return await g.create_voice_channel(k["ad"], bitrate=min(k.get("bitrate") or 64000, g.bitrate_limit),
                                            user_limit=k.get("limit", 0), **kw)
    if tip == "stage":
        return await g.create_stage_channel(k["ad"], **kw)
    if tip == "forum":
        return await g.create_forum(k["ad"], topic=konu, **kw)
    if tip == "news":
        try:
            return await g.create_text_channel(k["ad"], topic=konu, nsfw=k.get("nsfw", False), news=True, **kw)
        except (TypeError, discord.HTTPException):
            pass                                    # topluluk kapalıysa duyuru kanalı açılamaz -> normal kanal
    return await g.create_text_channel(k["ad"], topic=konu, nsfw=k.get("nsfw", False),
                                       slowmode_delay=k.get("yavas", 0), **kw)


def _grup(tip):
    return "text" if tip in ("text", "news") else tip       # duyuru kanalı açılamazsa normal kanala düşer


def var_mi(kanallar, k):
    return any(c.name == k["ad"] and _grup(tip_adi(c)) == _grup(k["tip"]) for c in kanallar)


async def sablon_uygula(g, s, sebep, ilerleme=None):
    """Eksik kategori/kanalları oluşturur, olanlara dokunmaz. (olusan, atlanan, hatalar)"""
    olusan = atlanan = 0
    hatalar = []
    islenen = 0

    async def ilerle():
        if ilerleme and islenen % 10 == 0:
            try:
                await ilerleme(islenen)
            except Exception:
                pass

    async def tek(k, kat):
        nonlocal olusan, atlanan, islenen
        mevcut = kat.channels if kat is not None else [c for c in g.channels if not isinstance(c, discord.CategoryChannel) and c.category is None]
        islenen += 1
        if var_mi(mevcut, k):
            atlanan += 1
            return
        try:
            await kanal_olustur(g, k, kat, sebep)
            olusan += 1
        except discord.HTTPException as e:
            hatalar.append(f"{k['ad']}: {str(e)[:80]}")
        await asyncio.sleep(0.8)
        await ilerle()

    for kd in s["kategoriler"]:
        kat = discord.utils.get(g.categories, name=kd["ad"])
        islenen += 1
        if kat is None:
            try:
                kat = await g.create_category(kd["ad"], overwrites=ow_olustur(g, kd.get("ow", [])), reason=sebep)
                olusan += 1
            except discord.HTTPException as e:
                hatalar.append(f"[{kd['ad']}] kategori: {str(e)[:80]}")
                continue
            await asyncio.sleep(0.8)
        else:
            atlanan += 1
        for k in kd["kanallar"]:
            await tek(k, kat)
    for k in s["kategorisiz"]:
        await tek(k, None)
    return olusan, atlanan, hatalar


# ---------------------------------------------------------------------- komutlar
class V28Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # ---- açılış duyurusu
    @commands.Cog.listener()
    async def on_ready(self):
        if getattr(self.bot, "_v28_acildi", False):
            return
        self.bot._v28_acildi = True
        return                                   # "Bot geri döndü" duyurusu kaldırıldı (istek üzerine)

    # ---- depolama
    @commands.hybrid_command(name="depolama", usage="[temizle | limit <MB>]")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def depolama(self, ctx, islem: str = "", *, deger: str = ""):
        """💾 Depolama durumu, temizlik ve limit"""
        islem = islem.lower()
        if islem == "temizle":
            adet, kurtarilan, ayrinti = await asyncio.to_thread(temizlik_yap)
            if not adet:
                return await ctx.send("🧹 Silinecek bir şey bulamadım. En büyük dosyalar için `td!depolama` yaz.")
            return await ctx.send(embed=emb28("🧹 Temizlendi", f"**{insan(kurtarilan)}** yer açıldı.\n"
                                              + "\n".join(f"• {a}" for a in ayrinti)
                                              + "\n\nVeri dosyalarına, müziklere ve yedeklere dokunulmadı.", 0x57F287))
        if islem == "limit":
            d = deger.strip().lower()
            if d in ("kapat", "0", "yok", "sil"):
                veri["limit_mb"] = None
            elif d.isdigit() and int(d) > 0:
                veri["limit_mb"] = int(d)
            else:
                return await ctx.send("Kullanım: `td!depolama limit <MB>` ya da `td!depolama limit kapat`")
            kaydet()
            return await ctx.send(f"✅ Depolama limiti: **{veri['limit_mb']} MB**" if veri["limit_mb"] else "✅ Depolama limiti kaldırıldı.")
        if islem:
            return await ctx.send("Kullanım: `td!depolama` • `td!depolama temizle` • `td!depolama limit <MB>`")

        async with ctx.typing():
            ozet = await asyncio.to_thread(klasor_ozet)
        toplam = sum(b for _, b in ozet)
        t, k, b = disk_durumu()
        satirlar = "\n".join(f"`{a}` — **{insan(x)}**" for a, x in ozet[:10])
        e = emb28("💾 Depolama", "", 0x5865F2)
        e.add_field(name="Bot klasörü", value=f"**{insan(toplam)}**" + (f" / limit {veri['limit_mb']} MB" if veri["limit_mb"] else ""), inline=True)
        if t:
            e.add_field(name="Disk", value=f"boş **{insan(b)}** / toplam {insan(t)}", inline=True)
        e.add_field(name="En büyükler", value=satirlar[:1000] or "—", inline=False)
        e.set_footer(text="td!depolama temizle • td!depolama limit <MB>")
        await ctx.send(embed=e)

    # ---- duyuru ayarı
    @commands.hybrid_command(name="botduyuru", usage="[ac | kapat | #kanal | test]")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def botduyuru(self, ctx, *, hedef: str = ""):
        """📢 Botun açılış/kapanış duyurusu (kanal seç, aç/kapat, test)"""
        g = ctx.guild
        d = veri["duyuru"].setdefault(str(g.id), {"aktif": True, "kanal": None})
        h = hedef.strip()
        if h.lower() in ("kapat", "kapa"):
            d["aktif"] = False
        elif h.lower() in ("ac", "aç"):
            d["aktif"] = True
        elif h.lower() == "test":
            ok = await duyuru_at(g, acilis_embed((None, False)))
            return await ctx.send("✅ Test duyurusu gönderildi." if ok else
                                  "❌ Duyuru kanalı bulunamadı ya da yazma/embed yetkim yok. `td!botduyuru #kanal` ile seç.")
        elif h:
            try:
                kanal = await commands.TextChannelConverter().convert(ctx, h)
            except commands.BadArgument:
                return await ctx.send("❌ Kanal bulunamadı. Kullanım: `td!botduyuru #kanal`")
            d["kanal"] = kanal.id
            d["aktif"] = True
        kaydet()
        k = duyuru_kanali(g) if d.get("aktif", True) else None
        await ctx.send(f"📢 Açılış/kapanış duyurusu: **{'açık' if d.get('aktif', True) else 'kapalı'}**"
                       + (f" • kanal: {k.mention}" if k else (" • ⚠️ uygun kanal bulunamadı" if d.get("aktif", True) else ""))
                       + "\n`td!botduyuru #kanal` • `ac` • `kapat` • `test`", allowed_mentions=NO_PING)

    # ---- sunucu şablonu
    @commands.hybrid_command(name="sunucusablon", usage="liste | kaydet <ad> | goster <ad> | uygula <ad> evet | sil <ad>")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def sunucusablon(self, ctx, islem: str = "liste", *, metin: str = ""):
        """🗂️ Sunucudaki tüm kanal ve kategorileri şablon olarak kaydet / uygula"""
        g = ctx.guild
        islem = islem.lower()
        sahip = await self.bot.is_owner(ctx.author)
        erisilebilir = {ad: s for ad, s in veri["sablonlar"].items() if s.get("gid") == g.id or sahip}
        ad = metin.strip()

        if islem == "liste":
            if not erisilebilir:
                return await ctx.send("🗂️ Kayıtlı şablon yok. `td!sunucusablon kaydet <ad>` ile bu sunucununkini kaydet.")
            satir = []
            for a, s in erisilebilir.items():
                kat, kan = sablon_say(s["veri"])
                satir.append(f"**{a}** — {s.get('sunucu', '?')} • {kat} kategori, {kan} kanal • <t:{int(s.get('tarih', 0))}:d>")
            return await ctx.send(embed=emb28("🗂️ Sunucu şablonları", "\n".join(satir)[:3900]
                                              + "\n\n`kaydet <ad>` • `goster <ad>` • `uygula <ad> evet` • `sil <ad>`"))

        if islem == "kaydet":
            if not ad:
                return await ctx.send("Kullanım: `td!sunucusablon kaydet <ad>`")
            ad = ad[:40]
            mevcut = veri["sablonlar"].get(ad)
            if mevcut and mevcut.get("gid") != g.id and not sahip:
                return await ctx.send("❌ Bu isimde başka bir sunucuya ait şablon var, başka bir ad seç.")
            if not mevcut and len(veri["sablonlar"]) >= SABLON_MAX:
                return await ctx.send(f"❌ En fazla {SABLON_MAX} şablon tutulur. Eskilerden birini `sil` ile kaldır.")
            s = sablon_cek(g)
            veri["sablonlar"][ad] = {"gid": g.id, "sunucu": g.name, "tarih": time.time(), "veri": s}
            kaydet()
            kat, kan = sablon_say(s)
            return await ctx.send(f"✅ **{ad}** şablonu kaydedildi: **{kat} kategori, {kan} kanal** (izinleriyle birlikte).\n"
                                  f"Yeni/boş bir sunucuda `td!sunucusablon uygula {ad} evet` ile kurulur.")

        s = erisilebilir.get(ad)
        if islem in ("goster", "göster", "sil") and not s:
            return await ctx.send("❌ Böyle bir şablon yok. `td!sunucusablon liste`")

        if islem in ("goster", "göster"):
            satir = []
            for kd in s["veri"]["kategoriler"]:
                satir.append(f"📁 **{kd['ad']}**")
                for k in kd["kanallar"]:
                    satir.append(f"　{'🔊' if k['tip'] in ('voice', 'stage') else '#'} {k['ad']}")
            for k in s["veri"]["kategorisiz"]:
                satir.append(f"{'🔊' if k['tip'] in ('voice', 'stage') else '#'} {k['ad']}")
            metin_ = "\n".join(satir)
            if len(metin_) > 3800:
                metin_ = metin_[:3800] + "\n… (devamı kısaltıldı)"
            return await ctx.send(embed=emb28(f"🗂️ {ad}", metin_ or "boş"))

        if islem == "sil":
            veri["sablonlar"].pop(ad, None)
            kaydet()
            return await ctx.send(f"🗑️ **{ad}** şablonu silindi.")

        if islem == "uygula":
            parca = metin.rsplit(None, 1)
            onay = len(parca) == 2 and parca[1].lower() == "evet"
            ad = parca[0].strip() if onay else metin.strip()
            s = erisilebilir.get(ad)
            if not s:
                return await ctx.send("❌ Böyle bir şablon yok (ya da başka sunucuya ait). `td!sunucusablon liste`")
            if not g.me.guild_permissions.manage_channels:
                return await ctx.send("❌ Bende **Kanalları Yönet** yetkisi yok.")
            kat, kan = sablon_say(s["veri"])
            if not onay:
                return await ctx.send(embed=emb28(
                    "🗂️ Şablon uygulanacak — emin misin?",
                    f"**{ad}** ({s.get('sunucu', '?')}): {kat} kategori, {kan} kanal.\n"
                    "• Hiçbir kanal/kategori **silinmez**, sadece eksik olanlar oluşturulur\n"
                    "• Aynı isimli kanallar atlanır\n"
                    "• İzinler, adı aynı olan rollere bağlanır (rol yoksa o izin atlanır)\n"
                    "• Büyük şablonlar birkaç dakika sürebilir\n\n"
                    f"Onaylıyorsan: `td!sunucusablon uygula {ad} evet`", 0xFEE75C))
            m = await ctx.send("⏳ Şablon uygulanıyor...")

            async def ilerleme(n):
                try:
                    await m.edit(content=f"⏳ Şablon uygulanıyor... {n}/{kat + kan}")
                except discord.HTTPException:
                    pass

            olusan, atlanan, hatalar = await sablon_uygula(g, s["veri"], f"{ctx.author} şablon uyguladı: {ad}", ilerleme)
            metin_ = f"✅ **{ad}** uygulandı: **{olusan}** oluşturuldu, {atlanan} zaten vardı."
            if hatalar:
                metin_ += f"\n⚠️ {len(hatalar)} hata:\n" + "\n".join(f"• {h}" for h in hatalar[:5])
                metin_ += "\n(Stage/duyuru/forum kanalları için sunucuda **Topluluk** açık olmalı.)"
            try:
                await m.edit(content=metin_)
            except discord.HTTPException:
                try:
                    await ctx.author.send(metin_)
                except discord.HTTPException:
                    pass
            return

        await ctx.send("Kullanım: `td!sunucusablon liste | kaydet <ad> | goster <ad> | uygula <ad> evet | sil <ad>`")


async def kur(bot, g):
    G.update({"SURUM": g.get("SURUM")})
    yukle()
    G["onceki"] = nefes_oku()                       # son kez ne zaman çalıştığımı, nefes döngüsü başlamadan oku
    await bot.add_cog(V28Cog(bot))
    bot._v28_kapaniyor = False
    bot._v28_nefes = asyncio.create_task(nefes_dongusu(bot))
    bot._v28_bekci = asyncio.create_task(depolama_bekcisi(bot))
    sinyal_bagla(bot)

    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["💾 Depolama ve Şablon (v2.8)"] = [
            "`depolama` Disk + klasör boyutları  •  `depolama temizle`  •  `depolama limit <MB>` (dolunca otomatik uyarı)",
            "`botduyuru [ac|kapat|#kanal|test]` Bot açılınca/kapanınca duyuru kanalına haber verir",
            "`sunucusablon liste | kaydet <ad> | goster <ad> | uygula <ad> evet | sil <ad>` Tüm kanal + kategorileri şablon yap",
        ]
