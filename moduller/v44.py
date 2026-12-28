# -*- coding: utf-8 -*-
"""
THEDLAX BOT v44 - Kendini onarma

Botun kendi hatalarını çözmesi için 5 katman (bot kendi kodunu DEĞİŞTİRMEZ; sadece güvenli onarımlar yapar):
1) Döngü bekçisi: arka plan döngüleri (…_dongusu) çökerse kendiliğinden yeniden başlatılır (artan bekleme, en fazla 5 deneme).
2) Veri onarımı: açılışta bozuk veri*.json dosyaları yerel yedekten (3 saatte bir alınan kopyalar) geri yüklenir.
3) Devre kesici: bir komut 10 dakikada 5 kez KOD hatası verirse 30 dk (tekrarlarsa daha uzun) geçici kapatılır; sahibe haber gider.
4) Geçici hatalarda (Discord 5xx / zaman aşımı) komut bir kez otomatik yeniden denenir.
5) Yapay zeka teşhisi: kod hatalarında hata izi + kaynak satırları Gemini'ye sorulur; neden ve düzeltme önerisi hata kanalına/sahibe gelir.
Sahip komutları: saglik, komutac, hatacoz, veridenetle, yerelyedek.
"""
import os
import re
import sys
import json
import glob
import time
import shutil
import hashlib
import asyncio
import linecache
import traceback
import urllib.request
import collections

import discord
from discord.ext import commands, tasks

G = {}
YEREL_YEDEK = "yerel_yedek"
YEDEK_ARA = 3 * 3600             # yerel yedek sıklığı
YEDEK_SAKLA = 12                 # dosya başına saklanan kopya
MAX_YENIDEN = 5                  # bir döngü en fazla kaç kez kendiliğinden yeniden başlatılsın
BEKLE_TABAN = 5                  # yeniden başlatma bekleme tabanı (sn): 10, 20, 40, 80, 120
KARARLI_SN = 600                 # bu kadar süre sorunsuz çalışan döngünün deneme sayacı sıfırlanır
KESICI_ESIK, KESICI_PENCERE = 5, 600       # 10 dakikada 5 kod hatası → komut geçici kapanır
KESICI_SURELER = (1800, 3600, 7200, 21600, 43200)   # 30 dk, 1 sa, 2 sa, 6 sa, 12 sa
TESHIS_ARA = 6 * 3600            # aynı hata için en fazla 6 saatte bir yapay zeka teşhisi
TESHIS_GUNLUK = 8
KOD_HATALARI = (TypeError, KeyError, AttributeError, NameError, IndexError, ValueError, ZeroDivisionError,
                UnboundLocalError, AssertionError, LookupError)

GOZCU = {}                        # {döngü: {"yeniden": n, "son": str, "durum": str}}
KAPALI = {}                       # {komut: {"bitis": zaman, "neden": str}}
KESICI_KEZ = {}                   # {komut: kaç kez kapandı}
HATA_ZAMANLARI = {}               # {komut: [zaman]}
SON_HATALAR = collections.deque(maxlen=30)
TESHIS_SON = {}
TESHIS_GUN = [0, 0]               # [gün, adet]
ONARIM_RAPORU = []
DURUM = {"baslangic": time.time(), "yama": False, "yedek": 0}
_ORIJ = {}


# ====================================================================== 1) DÖNGÜ BEKÇİSİ
def _sarmala(coro):
    """Modüllerimizdeki '…dongu/dongusu/bekcisi' korutinlerini kendini yeniden başlatan bekçiyle sarar."""
    kod, fr = getattr(coro, "cr_code", None), getattr(coro, "cr_frame", None)
    if kod is None or fr is None:
        return coro
    if not re.match(r"^<v\d+\w*>$", kod.co_filename) or not kod.co_name.endswith(("dongu", "dongusu", "bekcisi")):
        return coro
    try:
        if kod.co_flags & 0x0C:                               # *args / **kwargs varsa güvenli değil
            return coro
        yerel = dict(fr.f_locals)
        n = kod.co_argcount
        argn = list(kod.co_varnames[:n])
        kwn = list(kod.co_varnames[n:n + kod.co_kwonlyargcount])
        args = [yerel[a] for a in argn]
        kwargs = {a: yerel[a] for a in kwn}
        fn = getattr(type(yerel["self"]), kod.co_name, None) if argn and argn[0] == "self" else fr.f_globals.get(kod.co_name)
        if fn is None:
            return coro
    except Exception:
        return coro
    return _bekci(coro, lambda: fn(*args, **kwargs), f"{kod.co_filename.strip('<>')}.{kod.co_name}")


async def _bekci(coro, fabrika, ad):
    bilgi = GOZCU.setdefault(ad, {"yeniden": 0, "son": "", "durum": "çalışıyor"})
    deneme, baslangic, cur = 0, time.time(), coro
    while True:
        try:
            await cur
            bilgi["durum"] = "bitti"
            return
        except asyncio.CancelledError:
            raise
        except Exception as e:
            if time.time() - baslangic > KARARLI_SN:
                deneme = 0
            deneme += 1
            bilgi["yeniden"] += 1
            bilgi["son"] = f"{type(e).__name__}: {str(e)[:120]}"
            v25 = sys.modules.get("v25")
            bot = G.get("bot")
            if v25 is not None and bot is not None:
                await v25.hata_raporla(bot, e, f"arka plan döngüsü '{ad}' çöktü (otomatik yeniden başlatma {deneme}/{MAX_YENIDEN})")
            else:
                traceback.print_exception(type(e), e, e.__traceback__)
            if deneme > MAX_YENIDEN:
                bilgi["durum"] = "durdu (yeniden başlatma hakkı bitti)"
                return
            bilgi["durum"] = f"yeniden başlatılacak ({deneme}/{MAX_YENIDEN})"
            await asyncio.sleep(min(BEKLE_TABAN * 2 ** deneme, 120))
            try:
                cur = fabrika()
            except Exception as ic:
                bilgi["durum"] = f"durdu (kurulamadı: {ic!r})"
                return
            baslangic = time.time()
            bilgi["durum"] = "çalışıyor (yeniden başlatıldı)"


async def tasks_loop_bekcisi(bot):
    """discord.ext.tasks döngüleri hata verince sessizce durur: durmuş (failed) olanları yeniden başlatır."""
    await bot.wait_until_ready()
    while True:
        await asyncio.sleep(120)
        for cog in list(bot.cogs.values()):
            for ad, x in list(vars(cog).items()):
                if not isinstance(x, tasks.Loop):
                    continue
                try:
                    if x.is_running() or not x.failed():
                        continue
                    hata = x.get_task().exception() if x.get_task() is not None and x.get_task().done() else None
                    anahtar = f"{type(cog).__name__}.{ad}"
                    bilgi = GOZCU.setdefault(anahtar, {"yeniden": 0, "son": "", "durum": "çalışıyor"})
                    if bilgi["yeniden"] >= MAX_YENIDEN:
                        bilgi["durum"] = "durdu (yeniden başlatma hakkı bitti)"
                        continue
                    bilgi["yeniden"] += 1
                    bilgi["son"] = f"{type(hata).__name__}: {str(hata)[:120]}" if hata else "bilinmiyor"
                    x.restart()
                    bilgi["durum"] = "çalışıyor (yeniden başlatıldı)"
                    v25 = sys.modules.get("v25")
                    if v25 is not None and hata is not None:
                        await v25.hata_raporla(bot, hata, f"tasks.loop '{anahtar}' durmuştu, otomatik yeniden başlatıldı ({bilgi['yeniden']}/{MAX_YENIDEN})")
                except Exception as e:
                    print(f"v44 tasks.loop bekçisi hatası: {e!r}")


def gozcu_yama():
    if DURUM["yama"]:
        return
    _ORIJ["create_task"], _ORIJ["ensure_future"] = asyncio.create_task, asyncio.ensure_future

    def create_task(coro, *a, **k):
        return _ORIJ["create_task"](_sarmala(coro) if asyncio.iscoroutine(coro) else coro, *a, **k)

    def ensure_future(obj, *a, **k):
        return _ORIJ["ensure_future"](_sarmala(obj) if asyncio.iscoroutine(obj) else obj, *a, **k)
    asyncio.create_task, asyncio.ensure_future = create_task, ensure_future
    DURUM["yama"] = True


# ====================================================================== 2) VERİ ONARIMI
def veri_dosyalari():
    d = set(glob.glob("veri*.json"))
    if os.path.exists("v30_veri.json"):
        d.add("v30_veri.json")
    return sorted(d)


def gecerli_mi(yol):
    try:
        with open(yol, "r", encoding="utf-8") as f:
            json.load(f)
        return True
    except (OSError, ValueError):
        return False


def veri_onar():
    """Bozuk (okunamayan / boş) veri dosyalarını yerel yedekten geri yükler. Rapor satırları döner."""
    rapor = []
    for yol in veri_dosyalari():
        if gecerli_mi(yol):
            continue
        ts = time.strftime("%Y%m%d-%H%M%S")
        adaylar = ([yol + ".tmp"] if os.path.exists(yol + ".tmp") else []) + \
            sorted(glob.glob(os.path.join(YEREL_YEDEK, os.path.basename(yol) + ".*")), reverse=True)
        kaynak = next((a for a in adaylar if gecerli_mi(a)), None)
        try:
            shutil.move(yol, f"{yol}.bozuk-{ts}")
        except OSError:
            pass
        if kaynak:
            try:
                shutil.copyfile(kaynak, yol)
                rapor.append(f"♻️ `{yol}` bozuktu → `{kaynak}` kopyasından geri yüklendi (bozuk dosya `.bozuk-{ts}` olarak saklandı).")
                continue
            except OSError:
                pass
        rapor.append(f"⚠️ `{yol}` bozuktu ve geçerli yedek bulunamadı. Bozuk dosya `.bozuk-{ts}` olarak saklandı, ilgili bölüm sıfırdan başlayacak.")
    return rapor


def yerel_yedek_al():
    """Geçerli her veri dosyasının, değiştiyse, zaman damgalı kopyasını alır. Alınan kopya sayısı döner."""
    os.makedirs(YEREL_YEDEK, exist_ok=True)
    zaman = time.strftime("%Y%m%d-%H%M")
    alinan = 0
    for yol in veri_dosyalari():
        if not gecerli_mi(yol):
            continue
        ad = os.path.basename(yol)
        eskiler = sorted(glob.glob(os.path.join(YEREL_YEDEK, ad + ".*")))
        try:
            with open(yol, "rb") as f:
                ic = f.read()
            if eskiler:
                with open(eskiler[-1], "rb") as f:
                    if hashlib.md5(f.read()).digest() == hashlib.md5(ic).digest():
                        continue
            with open(os.path.join(YEREL_YEDEK, f"{ad}.{zaman}"), "wb") as f:
                f.write(ic)
            alinan += 1
            for eski in sorted(glob.glob(os.path.join(YEREL_YEDEK, ad + ".*")))[:-YEDEK_SAKLA]:
                os.remove(eski)
        except OSError as e:
            print(f"v44 yerel yedek alınamadı ({yol}): {e!r}")
    DURUM["yedek"] = time.time()
    return alinan


async def yerel_yedek_dongusu():
    await asyncio.sleep(120)
    while True:
        await asyncio.to_thread(yerel_yedek_al)
        await asyncio.sleep(YEDEK_ARA)


# ====================================================================== 5) YAPAY ZEKA TEŞHİSİ
def kod_parcasi(hata):
    """Hatanın son modül karesindeki kaynak satırları (±8) ve konumu."""
    try:
        kareler = [f for f in traceback.extract_tb(hata.__traceback__) if f.filename.startswith("<v")]
        if not kareler:
            return None, ""
        f = kareler[-1]
        satirlar = linecache.getlines(f.filename)
        bas, son = max(0, f.lineno - 9), min(len(satirlar), f.lineno + 8)
        parca = "".join(f"{i + 1:5d}{'>' if i + 1 == f.lineno else ' '} {satirlar[i]}" for i in range(bas, son))
        return f"{f.filename}:{f.lineno} ({f.name})", parca
    except Exception:
        return None, ""


def _gemini_sor(istem):
    g = G.get("g", {})
    anahtar = g.get("GEMINI_KEY")
    if not anahtar:
        return None
    for model in list(g.get("AI_MODELLER") or ["gemini-2.5-flash"])[:3]:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            veri = {"contents": [{"parts": [{"text": istem}]}], "generationConfig": {"temperature": 0.2, "maxOutputTokens": 900}}
            req = urllib.request.Request(url, data=json.dumps(veri, ensure_ascii=False).encode("utf-8"),
                                         headers={"Content-Type": "application/json; charset=utf-8", "x-goog-api-key": anahtar}, method="POST")
            with urllib.request.urlopen(req, timeout=40) as r:
                cevap = json.loads(r.read().decode("utf-8"))
            metin = "".join(p.get("text", "") for p in (cevap.get("candidates") or [{}])[0].get("content", {}).get("parts", []))
            if metin.strip():
                return metin.strip()
        except Exception as e:
            print(f"v44 teşhis ({model}) başarısız: {e!r}")
    return None


async def teshis_yap(hata, nerede=""):
    """Hata izi + kaynak parçasıyla yapay zekadan neden/çözüm ister. Metin ya da None."""
    v25 = sys.modules.get("v25")
    temizle = v25.temizle if v25 is not None and hasattr(v25, "temizle") else (lambda x: x)
    konum, parca = kod_parcasi(hata)
    tb = temizle("".join(traceback.format_exception(type(hata), hata, hata.__traceback__)))[-2500:]
    istem = ("Sen deneyimli bir Python / discord.py uzmanısın. Aşağıdaki Discord botu hatasını incele.\n"
             "Şu biçimde, Türkçe ve kısa yanıt ver (en fazla 1200 karakter):\n"
             "**Neden:** (kök neden, 1-2 cümle)\n**Çözüm:** (küçük bir kod düzeltmesi; mümkünse `eski` → `yeni` göster)\n"
             "**Etki:** (kullanıcıya etkisi, 1 cümle)\n\n"
             f"Nerede: {nerede}\nKonum: {konum}\n\nKaynak parçası:\n{temizle(parca)}\n\nHata izi:\n{tb}")
    return await asyncio.to_thread(_gemini_sor, istem)


async def teshis_gonder(bot, hata, nerede="", zorla=False):
    """Teşhisi hata kanalına (yoksa sahibe DM) yollar. Hız sınırları: aynı hata 6 saatte 1, günde 8."""
    try:
        konum, _ = kod_parcasi(hata)
        if konum is None and not zorla:
            return False                                          # sadece kendi kodumuzdaki hatalar
        imza = (type(hata).__name__, konum or str(hata)[:60])
        simdi, gun = time.time(), time.strftime("%Y-%m-%d")
        if not zorla:
            if simdi - TESHIS_SON.get(imza, 0) < TESHIS_ARA:
                return False
            if TESHIS_GUN[0] != gun:
                TESHIS_GUN[:] = [gun, 0]
            if TESHIS_GUN[1] >= TESHIS_GUNLUK:
                return False
        TESHIS_SON[imza] = simdi
        TESHIS_GUN[0] = gun
        TESHIS_GUN[1] += 1
        metin = await teshis_yap(hata, nerede)
        if not metin:
            return False
        e = discord.Embed(title=f"🧠 Otomatik teşhis: {type(hata).__name__}", color=0x5865F2,
                          description=metin[:3800])
        e.add_field(name="Konum", value=f"`{konum or '?'}`", inline=False)
        e.set_footer(text="Bu bir YAPAY ZEKA önerisidir; bot kodunu kendisi değiştirmez. Uygulamadan önce kontrol et.")
        v25 = sys.modules.get("v25")
        kanal = await v25.kanal_getir(bot, v25.hata_kanal_id()) if v25 is not None else None
        if kanal is not None:
            await kanal.send(embed=e, allowed_mentions=discord.AllowedMentions.none())
        else:
            v29 = sys.modules.get("v29")
            if v29 is not None:
                await v29.sahibe_dm(bot, e)
        return True
    except Exception as ic:
        print(f"v44 teşhis gönderilemedi: {ic!r}")
        return False


def hata_raporla_yama():
    v25 = sys.modules.get("v25")
    if v25 is None or getattr(v25.hata_raporla, "_v44", False):
        return
    orij = v25.hata_raporla

    async def hata_raporla(bot, hata, nerede="", ctx=None):
        await orij(bot, hata, nerede, ctx)
        try:
            SON_HATALAR.append({"zaman": time.time(), "hata": hata, "nerede": nerede})
            if not isinstance(hata, asyncio.CancelledError):
                asyncio.ensure_future(teshis_gonder(bot, hata, nerede))
        except Exception as e:
            print(f"v44 rapor kancası hatası: {e!r}")
    hata_raporla._v44 = True
    v25.hata_raporla = hata_raporla


# ====================================================================== 3-4) DEVRE KESİCİ + YENİDEN DENEME
async def devre_kesici(ctx):
    """Global kontrol: geçici kapatılmış komutu engeller (bot sahibi hariç)."""
    ad = ctx.command.qualified_name if ctx.command else None
    k = KAPALI.get(ad)
    if not k:
        return True
    if time.time() >= k["bitis"]:
        KAPALI.pop(ad, None)
        return True
    if await ctx.bot.is_owner(ctx.author):
        return True
    try:
        await ctx.send(f"🔧 `{ad}` komutu bir hata yüzünden geçici olarak kapatıldı, <t:{int(k['bitis'])}:R> kendiliğinden açılacak. Sahibe haber verildi.")
    except discord.HTTPException:
        pass
    raise commands.CheckFailure("devre kesici")


def gecici_hata_mi(e):
    if isinstance(e, discord.HTTPException) and not isinstance(e, discord.Forbidden) and getattr(e, "status", 0) in (500, 502, 503, 504):
        return True
    return isinstance(e, (asyncio.TimeoutError, TimeoutError, ConnectionError))


class V44Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_command_error(self, ctx, error):
        if isinstance(error, commands.CommandNotFound):
            return
        if hasattr(commands, "HybridCommandError") and isinstance(error, commands.HybridCommandError):
            error = error.original
        if isinstance(error, commands.CommandInvokeError):
            error = error.original
        if ctx.command is None:
            return
        # 4) geçici ağ / Discord hatası: bir kez yeniden dene
        if (gecici_hata_mi(error) and not getattr(ctx, "_oto_denendi", False)
                and ctx.command.name in ("help", "rehber", "gsezon", "takvim", "haklarim")):   # sadece para işlemeyenler
            ctx._oto_denendi = True
            await asyncio.sleep(2)
            try:
                await ctx.reinvoke()
                return
            except Exception as ic:
                error = ic
        # 3) kod hatası: devre kesici
        if not isinstance(error, KOD_HATALARI):
            return
        ad, simdi = ctx.command.qualified_name, time.time()
        liste = [t for t in HATA_ZAMANLARI.get(ad, []) if simdi - t < KESICI_PENCERE] + [simdi]
        HATA_ZAMANLARI[ad] = liste
        if len(liste) >= KESICI_ESIK and ad not in KAPALI:
            kez = KESICI_KEZ.get(ad, 0)
            sure = KESICI_SURELER[min(kez, len(KESICI_SURELER) - 1)]
            KESICI_KEZ[ad] = kez + 1
            KAPALI[ad] = {"bitis": simdi + sure, "neden": f"{type(error).__name__}: {str(error)[:150]}"}
            HATA_ZAMANLARI[ad] = []
            v29 = sys.modules.get("v29")
            if v29 is not None:
                await v29.sahibe_dm(self.bot, discord.Embed(
                    title="🔧 Devre kesici: komut kapatıldı", color=0xFEE75C,
                    description=f"`{ad}` komutu {KESICI_PENCERE // 60} dakikada {KESICI_ESIK} kez kod hatası verdi.\n"
                                f"**{sure // 60} dakika** kapatıldı (<t:{int(simdi + sure)}:R> açılır).\nSon hata: `{KAPALI[ad]['neden']}`\n"
                                f"Hemen açmak için: `td!komutac {ad}` • Teşhis için: `td!hatacoz`"))

    # ------------------------------------------------------------ sahip komutları
    @commands.command(name="saglik", aliases=["sağlık", "health"])
    @commands.is_owner()
    async def saglik(self, ctx):
        """🩺 (Bot sahibi) Botun sağlık raporu: döngüler, hatalar, kapalı komutlar, veri dosyaları"""
        simdi = time.time()
        bozuk = [y for y in veri_dosyalari() if not gecerli_mi(y)]
        son24 = sum(1 for h in SON_HATALAR if simdi - h["zaman"] < 86400)
        e = discord.Embed(title="🩺 Bot sağlık raporu", color=0x57F287 if not bozuk and not KAPALI else 0xFEE75C)
        e.add_field(name="⏱️ Çalışma", inline=True, value=f"{int((simdi - DURUM['baslangic']) // 3600)} sa {int((simdi - DURUM['baslangic']) % 3600 // 60)} dk")
        e.add_field(name="📡 Gecikme", inline=True, value=f"{self.bot.latency * 1000:.0f} ms")
        e.add_field(name="🌐 Sunucu", inline=True, value=str(len(self.bot.guilds)))
        e.add_field(name="⚠️ Hata (son 24 sa)", inline=True, value=str(son24))
        e.add_field(name="💾 Veri dosyası", inline=True, value=f"{len(veri_dosyalari())} dosya, {len(bozuk)} bozuk")
        e.add_field(name="🗄️ Son yerel yedek", inline=True, value=f"<t:{int(DURUM['yedek'])}:R>" if DURUM["yedek"] else "henüz alınmadı")
        dongu = [f"`{a}` — {b['durum']} • {b['yeniden']} yeniden başlatma" for a, b in GOZCU.items() if b["yeniden"] or not b["durum"].startswith("çalışıyor")]
        e.add_field(name="🔁 Döngü bekçisi", inline=False, value="\n".join(dongu[:8]) or "Tüm döngüler sorunsuz çalışıyor.")
        e.add_field(name="🔧 Kapalı komutlar", inline=False,
                    value="\n".join(f"`{a}` — <t:{int(k['bitis'])}:R> açılır • {k['neden'][:60]}" for a, k in KAPALI.items()) or "Yok")
        if ONARIM_RAPORU:
            e.add_field(name="♻️ Açılışta onarılanlar", inline=False, value="\n".join(ONARIM_RAPORU)[:1000])
        await ctx.send(embed=e)

    @commands.command(name="komutac", usage="<komut>")
    @commands.is_owner()
    async def komutac(self, ctx, *, komut: str = ""):
        """🔓 (Bot sahibi) Devre kesicinin kapattığı komutu hemen aç"""
        komut = komut.strip().lower()
        if not komut:
            return await ctx.send("Kapalı komutlar: " + (", ".join(f"`{k}`" for k in KAPALI) or "yok") + "\nKullanım: `td!komutac <komut>`")
        if KAPALI.pop(komut, None) is None:
            return await ctx.send("ℹ️ Bu komut devre kesici tarafından kapatılmamış.")
        KESICI_KEZ.pop(komut, None)
        HATA_ZAMANLARI.pop(komut, None)
        await ctx.send(f"✅ `{komut}` yeniden açıldı.")

    @commands.command(name="hatacoz", aliases=["hataçöz"], usage="[kaçıncı son hata, 1 = en yeni]")
    @commands.is_owner()
    async def hatacoz(self, ctx, n: int = 1):
        """🧠 (Bot sahibi) Son hatalardan birini yapay zekayla teşhis et"""
        if not SON_HATALAR:
            return await ctx.send("📭 Kayıtlı hata yok (bot yeniden başladığından beri).")
        n = max(1, min(n, len(SON_HATALAR)))
        h = list(SON_HATALAR)[-n]
        await ctx.send(f"🧠 `{type(h['hata']).__name__}` ({h['nerede'][:80]}) teşhis ediliyor...")
        ok = await teshis_gonder(self.bot, h["hata"], h["nerede"], zorla=True)
        await ctx.send("✅ Teşhis hata kanalına/DM'e gönderildi." if ok else "❌ Teşhis alınamadı (API anahtarı ya da model hatası).")

    @commands.command(name="veridenetle", aliases=["veridenetim"])
    @commands.is_owner()
    async def veridenetle(self, ctx):
        """🗄️ (Bot sahibi) Tüm veri dosyalarını denetle, bozuk olanları yerel yedekten onar"""
        dosyalar = veri_dosyalari()
        rapor = await asyncio.to_thread(veri_onar)
        await ctx.send(f"🗄️ {len(dosyalar)} veri dosyası denetlendi.\n" + ("\n".join(rapor) if rapor else "✅ Hepsi sağlam."))

    @commands.command(name="yerelyedek")
    @commands.is_owner()
    async def yerelyedek(self, ctx):
        """💾 (Bot sahibi) Şimdi yerel yedek al"""
        n = await asyncio.to_thread(yerel_yedek_al)
        await ctx.send(f"💾 {n} dosyanın yeni kopyası alındı (değişmeyenler atlandı). Klasör: `{YEREL_YEDEK}/`")


def erken_baslat():
    """Modüller yüklenmeden ÖNCE: bozuk veriyi onar, döngü bekçisini devreye al."""
    try:
        ONARIM_RAPORU.extend(veri_onar())
        for satir in ONARIM_RAPORU:
            print(satir)
    except Exception as e:
        print(f"v44 veri onarımı hatası: {e!r}")
    gozcu_yama()


async def kur(bot, g):
    G["g"], G["bot"] = g, bot
    DURUM["baslangic"] = time.time()
    hata_raporla_yama()
    bot.add_check(devre_kesici)
    await bot.add_cog(V44Cog(bot))
    bot._v44_yedek = asyncio.create_task(yerel_yedek_dongusu())
    bot._v44_tasks = asyncio.create_task(tasks_loop_bekcisi(bot))
    if ONARIM_RAPORU:
        async def bildir():
            await bot.wait_until_ready()
            v29 = sys.modules.get("v29")
            if v29 is not None:
                await v29.sahibe_dm(bot, discord.Embed(title="♻️ Açılışta veri onarıldı", color=0xFEE75C, description="\n".join(ONARIM_RAPORU)[:3500]))
        asyncio.ensure_future(bildir())
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🩺 Kendini Onarma (v4.4)"] = [
            "`saglik` Botun sağlık raporu: döngüler, hatalar, kapalı komutlar, veri dosyaları (bot sahibi)",
            "`hatacoz [n]` Son hatayı yapay zekayla teşhis et  •  `komutac <komut>` Devre kesicinin kapattığı komutu aç",
            "`veridenetle` Bozuk veri dosyalarını yerel yedekten onar  •  `yerelyedek` Şimdi yerel yedek al",
            "Otomatik: çöken arka plan döngüleri yeniden başlar, bozuk veri açılışta onarılır, sürekli hata veren komut geçici kapanır, kod hatalarının teşhisi sahibe gelir",
        ]
