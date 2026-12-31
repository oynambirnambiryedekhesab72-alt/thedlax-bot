# -*- coding: utf-8 -*-
"""
THEDLAX BOT v5.0 - Koleksiyon kartları, oyuncu pazarı, emlak (pasif gelir), şirket/ortaklık. Hepsi global. Veri: veri_v54.json
"""
import os
import sys
import json
import time
import random
import asyncio

import discord
from discord.ext import commands

DOSYA = "veri_v54.json"
DURUM = {"kirli": False}
veri = {"kart": {}, "setodul": {}, "pazar": {"sayac": 0, "ilan": {}}, "emlak": {}, "sirket": {}, "uye": {}}

# ---------------------------------------------------------------- kartlar
SETLER = {
    "orman": ("🌲 Orman Dostları", ["Tavşan", "Sincap", "Kirpi", "Baykuş", "Geyik", "Tilki", "Kurt", "Ayı", "Kartal", "Anka Kuşu"]),
    "uzay": ("🪐 Uzay", ["Ay", "Mars", "Venüs", "Jüpiter", "Satürn", "Kuyruklu Yıldız", "Kara Delik", "Süpernova", "Galaksi", "Evren"]),
    "mitoloji": ("⚡ Efsaneler", ["Cüce", "Peri", "Ork", "Cadı", "Grifon", "Ejderha", "Fenrir", "Zeus", "Odin", "Ragnarök"]),
    "teknoloji": ("💾 Teknoloji", ["Disket", "Klavye", "Fare", "Telefon", "Dizüstü", "Robot", "Dron", "Süper Bilgisayar", "Yapay Zeka", "Kuantum"]),
}
NADIRLIK = [("Sıradan", "⚪", 100, 62), ("Nadir", "🔵", 300, 28), ("Epik", "🟣", 900, 8), ("Efsane", "🟡", 3000, 2)]
SET_ODUL = {"orman": 15_000, "uzay": 20_000, "mitoloji": 25_000, "teknoloji": 30_000}
PAKET_FIYAT, PAKET_ADET = 1500, 5
KARTLAR = {}
for sid, (sad, isimler) in SETLER.items():
    for i, ad in enumerate(isimler):
        r = 0 if i < 5 else 1 if i < 8 else 2 if i == 8 else 3
        KARTLAR[f"{sid}{i}"] = {"id": f"{sid}{i}", "set": sid, "ad": ad, "r": r}

# ---------------------------------------------------------------- emlak
EMLAKLAR = [("Çadır", "⛺", 5_000), ("Kulübe", "🛖", 20_000), ("Apartman Dairesi", "🏢", 80_000), ("Müstakil Ev", "🏡", 250_000),
            ("Villa", "🏖️", 800_000), ("Gökdelen", "🏙️", 3_000_000), ("Ada", "🏝️", 10_000_000), ("Uzay İstasyonu", "🛰️", 40_000_000)]
EMLAK_SAAT_ORAN = 1 / 168          # fiyatın %0,6'sı saat başı (≈7 günde amorti)
EMLAK_BIRIKIM_SAAT = 24

# ---------------------------------------------------------------- şirket
SIRKET_KUR, SIRKET_MAX_ORTAK, SIRKET_ORAN = 50_000, 6, (0.006, 0.016)
SIRKET_SERMAYE_MAX = 2_000_000


def m(ad):
    return sys.modules[ad]


def para(n):
    return f"{int(n):,}".replace(",", ".")


def isaretle():
    DURUM["kirli"] = True


def bak(uid):
    return int(m("v15").eko(0, int(uid))["bakiye"])


def ver(uid, n):
    m("v15").eko_ekle(0, int(uid), int(n))
    m("v15").isaretle()


def al(uid, n):
    n = int(n)
    if n < 0 or bak(uid) < n:
        return False
    m("v15").eko_ekle(0, int(uid), -n)
    m("v15").isaretle()
    return True


def yak(n):
    try:
        m("v49").veri["yakilan"] += int(n)
        m("v49").isaretle()
    except Exception:
        pass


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
        print(f"v54 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v54 verisi kaydedilemedi: {e!r}")


async def kaydet_dongusu():
    while True:
        await asyncio.sleep(60)
        if DURUM["kirli"]:
            kaydet()


def kart_deger(kid):
    return NADIRLIK[KARTLAR[kid]["r"]][2]


def kart_yaz(kid):
    c = KARTLAR[kid]
    n = NADIRLIK[c["r"]]
    return f"{n[1]} **{c['ad']}** `{kid}` ({n[0]})"


def paket_ac():
    agirlik = [x[3] for x in NADIRLIK]
    sonuc = []
    for _ in range(PAKET_ADET):
        r = random.choices(range(4), weights=agirlik)[0]
        adaylar = [k for k, c in KARTLAR.items() if c["r"] == r]
        sonuc.append(random.choice(adaylar))
    return sonuc


PAKET_KLASOR = os.path.abspath("paket_gif")
PAKETLER = []
try:
    with open(os.path.join(PAKET_KLASOR, "paketler.json"), "r", encoding="utf-8") as _f:
        PAKETLER = json.load(_f)
except Exception as _e:
    print(f"v54: paket tablosu okunamadı: {_e!r}")


def paket_sonuc():
    """30 hazır paket GIF'inden birini ağırlığına göre seçer: (paket, çıkan kart id'leri). Hangi GIF çıkarsa o ödül verilir."""
    p = random.choices(PAKETLER, weights=[x["agirlik"] for x in PAKETLER])[0]
    kartlar = []
    for r, n in enumerate(p["kart"]):
        adaylar = [k for k, c in KARTLAR.items() if c["r"] == r]
        kartlar += [random.choice(adaylar) for _ in range(n)]
    return p, kartlar


def paket_degeri(p):
    return p["coin"] + sum(a * b for a, b in zip(p["kart"], (30, 90, 270, 900)))


def sahip_olunan(uid):
    return veri["kart"].get(str(uid), {})


def set_kontrol(uid):
    """Tamamlanan setlerin bir kerelik ödülünü verir."""
    k = sahip_olunan(uid)
    alinan = veri["setodul"].setdefault(str(uid), [])
    yeni = []
    for sid in SETLER:
        if sid not in alinan and all(k.get(f"{sid}{i}", 0) > 0 for i in range(10)):
            alinan.append(sid)
            ver(uid, SET_ODUL[sid])
            yeni.append(sid)
    if yeni:
        isaretle()
    return yeni


# ---------------------------------------------------------------- emlak yardımcıları
def emlak_birikim(uid):
    e = veri["emlak"].get(str(uid))
    if not e:
        return 0
    saat = min(EMLAK_BIRIKIM_SAAT, (time.time() - e["son"]) / 3600)
    return int(sum(EMLAKLAR[i][2] * EMLAK_SAAT_ORAN for i in e["liste"]) * saat)


# ---------------------------------------------------------------- şirket yardımcıları
def sirket_guncelle(s):
    gun = int((time.time() - s["son"]) // 86400)
    if gun <= 0:
        return
    for _ in range(min(gun, 7)):
        oran = random.uniform(*SIRKET_ORAN)
        for u in s["pay"]:
            s["pay"][u] = int(s["pay"][u] * (1 + oran))
    s["son"] += gun * 86400
    isaretle()


def sirket_sermaye(s):
    return sum(s["pay"].values())


class V54Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # ================= kartlar
    @commands.command(name="kartpaketi", aliases=["kartpaket", "paketac", "kartac"], usage="[adet=1]")
    async def kartpaketi(self, ctx, adet: int = 1):
        """🃏 Kart paketi aç (animasyonlu): içinden coin + kartlar çıkar, GIF'te ne yazıyorsa onu kazanırsın (paket 1.500 🪙)"""
        if not PAKETLER:
            return await ctx.send("❌ Paket animasyonları yüklenemedi, biraz sonra tekrar dene.")
        adet = max(1, min(adet, 3))
        if not al(ctx.author.id, tdv(PAKET_FIYAT * adet)):
            return await ctx.send(f"❌ Paket **{para(tdv(PAKET_FIYAT))} 🪙** (TDV dahil), yetersiz altın.")
        k = veri["kart"].setdefault(str(ctx.author.id), {})
        sonuclar = [paket_sonuc() for _ in range(adet)]
        en_iyi = max(sonuclar, key=lambda x: paket_degeri(x[0]))[0]
        toplam_coin = sum(p["coin"] for p, _ in sonuclar)
        ver(ctx.author.id, toplam_coin)
        satirlar = [f"🧾 %10 TDV dahil: {para(tdv(PAKET_FIYAT * adet))} 🪙"]
        for p, kartlar in sonuclar:
            for kid in kartlar:
                yeni = k.get(kid, 0) == 0
                k[kid] = k.get(kid, 0) + 1
                satirlar.append(("🆕 " if yeni else "") + kart_yaz(kid))
        isaretle()
        e = discord.Embed(title=f"🃏 {adet} paket açtın!" if adet > 1 else "🃏 Paketten çıkanlar", color=0xFFCC00)
        e.description = (f"**+{para(toplam_coin)} 🪙 Dlax Coin** hesabına eklendi\n\n" + "\n".join(satirlar[:25]))[:4000]
        ekstra = set_kontrol(ctx.author.id)
        if ekstra:
            e.add_field(name="🎉 SET TAMAMLANDI", value="\n".join(f"{SETLER[s][0]} **+{para(SET_ODUL[s])} 🪙**" for s in ekstra), inline=False)
        e.set_footer(text=f"Net: {toplam_coin - PAKET_FIYAT * adet:+,} 🪙".replace(",", ".") + f" • Koleksiyon: td!kartlarim • Fazlalıklar: td!kartsat")
        dosya = os.path.join(PAKET_KLASOR, en_iyi["dosya"])
        try:
            with open(dosya, "rb") as fh:
                import io as _io
                ham = _io.BytesIO(fh.read())
            e.set_image(url="attachment://paket.gif")
            await ctx.send(embed=e, file=discord.File(ham, filename="paket.gif"))
        except OSError:
            await ctx.send(embed=e)

    @commands.command(name="kartlarim", aliases=["koleksiyon"], usage="[set]")
    async def kartlarim(self, ctx, sid: str = ""):
        """🗂️ Kart koleksiyonun ve set ilerlemen"""
        k = sahip_olunan(ctx.author.id)
        if sid.lower() in SETLER:
            ad, isimler = SETLER[sid.lower()]
            satir = [("✅ " if k.get(f"{sid.lower()}{i}", 0) else "⬜ ") + kart_yaz(f"{sid.lower()}{i}") + (f" ×{k[f'{sid.lower()}{i}']}" if k.get(f"{sid.lower()}{i}", 0) > 1 else "") for i in range(10)]
            return await ctx.send(embed=discord.Embed(title=ad, description="\n".join(satir), color=0xFFCC00))
        e = discord.Embed(title="🗂️ Koleksiyonun", color=0xFFCC00)
        for sid2, (ad, _) in SETLER.items():
            sahip = sum(1 for i in range(10) if k.get(f"{sid2}{i}", 0))
            e.add_field(name=ad, value=f"{sahip}/10 • ödül {para(SET_ODUL[sid2])} 🪙\n`td!kartlarim {sid2}`", inline=True)
        e.set_footer(text=f"Paket: td!kartpaketi • Fazlalıkları: td!kartsat • Toplam kart: {sum(k.values())}")
        await ctx.send(embed=e)

    @commands.command(name="kartsat", usage="[kart id | fazla]")
    async def kartsat(self, ctx, kid: str = "fazla"):
        """💱 Fazla kartları sisteme sat (değerin %30'u) — `fazla` tüm kopyaları, `id` tek kopyayı"""
        k = sahip_olunan(ctx.author.id)
        toplam = 0
        if kid.lower() == "fazla":
            for c, n in list(k.items()):
                if n > 1:
                    toplam += int(kart_deger(c) * 0.3) * (n - 1)
                    k[c] = 1
        else:
            kid = kid.lower()
            if kid not in KARTLAR or k.get(kid, 0) < 2:
                return await ctx.send("❌ O karttan fazlan yok (son kopyayı satamazsın).")
            k[kid] -= 1
            toplam = int(kart_deger(kid) * 0.3)
        if toplam <= 0:
            return await ctx.send("Satılacak fazla kartın yok.")
        ver(ctx.author.id, toplam)
        isaretle()
        await ctx.send(f"💱 Fazla kartlar satıldı: **+{para(toplam)} 🪙**")

    # ================= oyuncu pazarı
    @commands.command(name="pazar", usage="[sat <kart id> <fiyat> | al <ilan no> | iptal <ilan no>]")
    async def pazar(self, ctx, islem: str = "", a: str = "", b: str = ""):
        """🏪 Oyuncu pazarı: kartlarını diğer oyunculara sat (%5 komisyon)"""
        p = veri["pazar"]
        uid = ctx.author.id
        islem = islem.lower()
        if islem == "sat":
            kid = a.lower()
            k = sahip_olunan(uid)
            if kid not in KARTLAR or k.get(kid, 0) < 1:
                return await ctx.send("❌ O karta sahip değilsin. `td!kartlarim`")
            try:
                fiyat = int(b)
            except ValueError:
                return await ctx.send("❌ `td!pazar sat <kart id> <fiyat>`")
            if not 10 <= fiyat <= 5_000_000:
                return await ctx.send("❌ Fiyat 10 – 5.000.000 🪙 olmalı.")
            if sum(1 for x in p["ilan"].values() if x["satici"] == uid) >= 5:
                return await ctx.send("❌ En fazla 5 ilanın olabilir.")
            k[kid] -= 1
            p["sayac"] += 1
            p["ilan"][str(p["sayac"])] = {"satici": uid, "kart": kid, "fiyat": fiyat, "zaman": int(time.time())}
            isaretle()
            return await ctx.send(f"🏪 İlan #{p['sayac']}: {kart_yaz(kid)} — **{para(fiyat)} 🪙**")
        if islem == "al":
            i = p["ilan"].get(a)
            if i is None:
                return await ctx.send("❌ Böyle bir ilan yok.")
            if i["satici"] == uid:
                return await ctx.send("❌ Kendi ilanını alamazsın, `td!pazar iptal <no>` yaz.")
            if not al(uid, tdv(i["fiyat"])):   # alıcı TDV öder, satıcıya etkisi yok
                return await ctx.send("❌ Yetersiz altın.")
            net = int(i["fiyat"] * 0.95)
            yak(i["fiyat"] - net)
            ver(i["satici"], net)
            k = veri["kart"].setdefault(str(uid), {})
            k[i["kart"]] = k.get(i["kart"], 0) + 1
            p["ilan"].pop(a)
            isaretle()
            ekstra = set_kontrol(uid)
            return await ctx.send(f"✅ {kart_yaz(i['kart'])} aldın: **-{para(tdv(i['fiyat']))} 🪙** (%10 TDV dahil)" + (" 🎉 Set tamamlandı!" if ekstra else ""))
        if islem == "iptal":
            i = p["ilan"].get(a)
            if i is None or i["satici"] != uid:
                return await ctx.send("❌ Bu ilan senin değil ya da yok.")
            k = veri["kart"].setdefault(str(uid), {})
            k[i["kart"]] = k.get(i["kart"], 0) + 1
            p["ilan"].pop(a)
            isaretle()
            return await ctx.send("↩️ İlan kaldırıldı, kart iade edildi.")
        ilanlar = sorted(p["ilan"].items(), key=lambda x: int(x[0]), reverse=True)[:15]
        satir = [f"**#{n}** {kart_yaz(i['kart'])} — **{para(i['fiyat'])} 🪙** • <@{i['satici']}>" for n, i in ilanlar]
        await ctx.send(embed=discord.Embed(title="🏪 Oyuncu pazarı", color=0xFFCC00,
                                           description=("\n".join(satir) or "_Henüz ilan yok_") + "\n\n`td!pazar sat <kart> <fiyat>` • `td!pazar al <no>` • `td!pazar iptal <no>`"),
                       allowed_mentions=discord.AllowedMentions.none())

    # ================= emlak
    @commands.command(name="emlak", usage="[al <no> | topla | sat <no>]")
    async def emlak(self, ctx, islem: str = "", no: int = 0):
        """🏘️ Emlak: satın al, saat başı pasif kira geliri topla (≈7 günde amorti)"""
        uid = str(ctx.author.id)
        e = veri["emlak"].get(uid)
        islem = islem.lower()
        if islem == "al":
            if not 1 <= no <= len(EMLAKLAR):
                return await ctx.send("❌ Geçerli numara: `td!emlak`")
            ad, em, fiyat = EMLAKLAR[no - 1]
            if e and (no - 1) in e["liste"]:
                return await ctx.send("❌ Bundan zaten sahipsin.")
            if not al(uid, tdv(fiyat)):
                return await ctx.send(f"❌ **{ad}** {para(tdv(fiyat))} 🪙 (TDV dahil).")
            if e is None:
                e = veri["emlak"][uid] = {"liste": [], "son": time.time()}
            topla = emlak_birikim(uid)
            if topla:
                ver(uid, topla)
            e["liste"].append(no - 1)
            e["son"] = time.time()
            isaretle()
            return await ctx.send(f"{em} **{ad}** satın aldın (%10 TDV dahil: {para(tdv(fiyat))} 🪙)! Saatlik gelir: **{para(fiyat * EMLAK_SAAT_ORAN)} 🪙**")
        if islem == "topla":
            if not e:
                return await ctx.send("❌ Emlakın yok. `td!emlak`")
            n = emlak_birikim(uid)
            if n <= 0:
                return await ctx.send("⏳ Henüz biriken kira yok.")
            ver(uid, n)
            e["son"] = time.time()
            isaretle()
            return await ctx.send(f"🏘️ Kiraları topladın: **+{para(n)} 🪙**")
        if islem == "sat":
            if not e or (no - 1) not in e["liste"]:
                return await ctx.send("❌ Bu mülk sende yok.")
            fiyat = EMLAKLAR[no - 1][2]
            topla = emlak_birikim(uid)
            e["liste"].remove(no - 1)
            e["son"] = time.time()
            ver(uid, int(fiyat * 0.6) + topla)
            yak(fiyat * 0.4)
            isaretle()
            return await ctx.send(f"💱 **{EMLAKLAR[no - 1][0]}** satıldı: **+{para(int(fiyat * 0.6))} 🪙** (+{para(topla)} birikmiş kira)")
        satir = []
        for i, (ad, em, f) in enumerate(EMLAKLAR, 1):
            sahip = "✅ " if e and (i - 1) in e["liste"] else ""
            satir.append(f"{sahip}`{i}` {em} **{ad}** — {para(f)} 🪙 • saatte +{para(f * EMLAK_SAAT_ORAN)}")
        bir = emlak_birikim(uid)
        await ctx.send(embed=discord.Embed(title="🏘️ Emlak", color=0xFFCC00,
                                           description="\n".join(satir) + f"\n\n💰 Biriken kira: **{para(bir)} 🪙** (en çok {EMLAK_BIRIKIM_SAAT} saat birikir)\n`td!emlak al <no>` • `td!emlak topla` • `td!emlak sat <no>`"))

    # ================= şirket
    @commands.command(name="sirket", aliases=["şirket", "ortaklik"], usage="[kur <ad> | katil <ad> | yatir <n> | cek <n> | ayril]")
    async def sirket(self, ctx, islem: str = "", *, arg: str = ""):
        """🏢 Şirket/ortaklık: arkadaşlarla sermaye koy, her gün %0,6-1,6 kâr paylaş"""
        uid = str(ctx.author.id)
        key = veri["uye"].get(uid)
        s = veri["sirket"].get(key) if key else None
        if s:
            sirket_guncelle(s)
        islem = islem.lower()
        if islem == "kur":
            ad = arg.strip()
            if s:
                return await ctx.send("❌ Zaten bir şirketin var.")
            if not 3 <= len(ad) <= 20 or ad.lower() in veri["sirket"]:
                return await ctx.send("❌ Ad 3-20 karakter olmalı ve benzersiz olmalı.")
            if not al(uid, SIRKET_KUR):
                return await ctx.send(f"❌ Kuruluş **{para(SIRKET_KUR)} 🪙** (bu tutar şirkete sermaye olarak girer).")
            veri["sirket"][ad.lower()] = {"ad": ad, "sahip": ctx.author.id, "pay": {uid: SIRKET_KUR}, "son": time.time()}
            veri["uye"][uid] = ad.lower()
            isaretle()
            return await ctx.send(f"🏢 **{ad}** kuruldu! Ortaklar `td!sirket katil {ad}` ile girer, sonra `td!sirket yatir <miktar>`.")
        if islem == "katil":
            h = veri["sirket"].get(arg.strip().lower())
            if s:
                return await ctx.send("❌ Önce şirketinden ayrıl.")
            if h is None:
                return await ctx.send("❌ Böyle bir şirket yok.")
            if len(h["pay"]) >= SIRKET_MAX_ORTAK:
                return await ctx.send(f"❌ Şirket dolu ({SIRKET_MAX_ORTAK} ortak).")
            h["pay"][uid] = 0
            veri["uye"][uid] = arg.strip().lower()
            isaretle()
            return await ctx.send(f"🤝 **{h['ad']}** ortağı oldun! `td!sirket yatir <miktar>`")
        if s is None:
            return await ctx.send("🏢 Şirketin yok. `td!sirket kur <ad>` (50.000 🪙) ya da `td!sirket katil <ad>`")
        if islem == "yatir":
            try:
                n = int(arg)
            except ValueError:
                return await ctx.send("❌ `td!sirket yatir <miktar>`")
            if n < 100 or sirket_sermaye(s) + n > SIRKET_SERMAYE_MAX:
                return await ctx.send(f"❌ En az 100 🪙; şirket sermayesi en çok {para(SIRKET_SERMAYE_MAX)} 🪙 olabilir.")
            if not al(uid, n):
                return await ctx.send("❌ Yetersiz altın.")
            s["pay"][uid] = s["pay"].get(uid, 0) + n
            isaretle()
            return await ctx.send(f"📥 **{para(n)} 🪙** yatırdın. Payın: {para(s['pay'][uid])}")
        if islem == "cek":
            try:
                n = int(arg)
            except ValueError:
                return await ctx.send("❌ `td!sirket cek <miktar>`")
            if n < 1 or s["pay"].get(uid, 0) < n:
                return await ctx.send("❌ O kadar payın yok.")
            s["pay"][uid] -= n
            ver(uid, n)
            isaretle()
            return await ctx.send(f"📤 **{para(n)} 🪙** çektin. Kalan payın: {para(s['pay'][uid])}")
        if islem == "ayril":
            ver(uid, s["pay"].pop(uid, 0))
            veri["uye"].pop(uid, None)
            if not s["pay"]:
                veri["sirket"].pop(key, None)
            elif s["sahip"] == ctx.author.id:
                s["sahip"] = next(iter(s["pay"]))
            isaretle()
            return await ctx.send("👋 Şirketten ayrıldın, payın cüzdanına yattı.")
        toplam = sirket_sermaye(s)
        satir = [f"<@{u}> — {para(n)} 🪙 (%{(n / toplam * 100 if toplam else 0):.0f})" for u, n in sorted(s["pay"].items(), key=lambda x: -x[1])]
        e = discord.Embed(title=f"🏢 {s['ad']}", color=0xFFCC00, description=f"💰 Sermaye: **{para(toplam)} 🪙** • Günlük kâr: **%0,6-1,6**\n" + "\n".join(satir))
        e.set_footer(text="td!sirket yatir <n> • cek <n> • ayril")
        await ctx.send(embed=e, allowed_mentions=discord.AllowedMentions.none())


async def kur(bot, g):
    yukle()
    await bot.add_cog(V54Cog(bot))
    bot._v54_kayit = asyncio.create_task(kaydet_dongusu())
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🃏 Kart, Emlak, Şirket (v5.0)"] = [
            "`kartpaketi [adet]` Animasyonlu kart paketi aç (coin + kart)  •  `kartlarim [set]` Koleksiyon  •  `kartsat [fazla|id]` Fazlaları sat  •  `pazar` Oyuncu pazarı",
            "`emlak [al|topla|sat]` Pasif kira geliri  •  `sirket [kur|katil|yatir|cek|ayril]` Ortaklık, günlük kâr",
        ]
