# -*- coding: utf-8 -*-
"""
THEDLAX BOT v4.7 - 🛒 Dükkan (30 ürün) + 🎯 Günlük görevler (tüm sunucularda ortak, her gece 00:00'da DM)

Hepsi KÜRESEL: görev ilerlemesi, altın, envanter ve ürünler tüm sunucularda ortaktır.
Veri: veri_v45.json (veri*.json olduğu için otomatik yedeğe girer)

Ayarlanabilir yerler: URUNLER (fiyat/ürün), GOREVLER (görev türleri ve ödülleri), GOREV_SAYISI, TUM_GOREV_BONUS.
"""
import os
import sys
import json
import time
import random
import asyncio
import datetime

import discord
from discord.ext import commands

DOSYA = "veri_v45.json"
TR = datetime.timezone(datetime.timedelta(hours=3))
DURUM = {"kirli": False}
G = {}

veri = {"gorev": {}, "seri": {}, "dm_kapali": [], "dm_hata": {}, "gorulen": {}, "kuyruk": [], "son_gun": "",
        "tohum": False, "env": {}, "kaz": {}}

GOREV_SAYISI = 5               # her gün kişiye verilen görev sayısı
TUM_GOREV_BONUS = 1500         # hepsini bitirince ekstra altın (+ seri x 100, en fazla 10 gün)
GORUNME_GUN = 14               # bu kadar gündür görünmeyene DM atılmaz
DM_ARA = 1.5                   # iki DM arası bekleme (sn), Discord'un spam korumasına takılmamak için
HIC_SEC_HATA = 3               # üst üste bu kadar DM hatası olan kişiye artık DM atılmaz


def bugun():
    return datetime.datetime.now(TR).strftime("%Y-%m-%d")


def para(n):
    return f"{int(n):,}".replace(",", ".")


def m(ad):
    return sys.modules[ad]


def isaretle():
    DURUM["kirli"] = True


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
        print(f"v45 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v45 verisi kaydedilemedi: {e!r}")


async def kaydet_dongusu():
    while True:
        await asyncio.sleep(60)
        if DURUM["kirli"]:
            kaydet()


# ======================================================================= ÜRÜNLER (30 adet)
# no: (emoji, ad, tür, fiyat, açıklama, değer)
#   tür unvan/renk/rozet: kozmetik, tek seferlik, değer = metin/renk/emoji
#   tür xp: XP katlayıcı, değer = (çarpan, saniye)    tür kredi: ek hak, değer = (hak türü, adet)    tür kutu: sürpriz kutu
URUNLER = {
    1: ("🌱", "Yeni Başlayan", "unvan", 2_000, "Profilinde görünen unvan", "🌱 Yeni Başlayan"),
    2: ("🌙", "Gece Kuşu", "unvan", 5_000, "Profilinde görünen unvan", "🌙 Gece Kuşu"),
    3: ("💬", "Sohbet Canavarı", "unvan", 8_000, "Profilinde görünen unvan", "💬 Sohbet Canavarı"),
    4: ("🎣", "Balık Kralı", "unvan", 15_000, "Profilinde görünen unvan", "🎣 Balık Kralı"),
    5: ("⛏️", "Madenci Usta", "unvan", 15_000, "Profilinde görünen unvan", "⛏️ Madenci Usta"),
    6: ("🏆", "Efsane", "unvan", 50_000, "Profilinde görünen unvan", "🏆 Efsane"),
    7: ("🤴", "Zengin Bey", "unvan", 90_000, "Profilinde görünen unvan", "🤴 Zengin Bey"),
    8: ("🐉", "THEDLAX Dostu", "unvan", 150_000, "Profilinde görünen en nadir unvan", "🐉 THEDLAX Dostu"),
    9: ("🟥", "Kırmızı Renk", "renk", 10_000, "Seviye kartının rengi", 0xE74C3C),
    10: ("🟦", "Mavi Renk", "renk", 10_000, "Seviye kartının rengi", 0x3498DB),
    11: ("🟪", "Mor Renk", "renk", 10_000, "Seviye kartının rengi", 0x9B59B6),
    12: ("🟨", "Altın Renk", "renk", 15_000, "Seviye kartının rengi", 0xF1C40F),
    13: ("⚡", "XP x2 • 1 saat", "xp", 4_000, "Mesaj XP'n 1 saat boyunca 2 katı", (2, 3600)),
    14: ("⚡", "XP x2 • 6 saat", "xp", 20_000, "Mesaj XP'n 6 saat boyunca 2 katı", (2, 6 * 3600)),
    15: ("⚡", "XP x2 • 24 saat", "xp", 60_000, "Mesaj XP'n 24 saat boyunca 2 katı", (2, 24 * 3600)),
    16: ("🚀", "XP x3 • 1 saat", "xp", 10_000, "Mesaj XP'n 1 saat boyunca 3 katı", (3, 3600)),
    17: ("🚀", "XP x3 • 6 saat", "xp", 50_000, "Mesaj XP'n 6 saat boyunca 3 katı", (3, 6 * 3600)),
    18: ("🤖", "AI +10 hak", "kredi", 2_000, "Günlük limit dolunca kullanılan 10 ek yapay zeka sorusu", ("ai", 10)),
    19: ("🤖", "AI +50 hak", "kredi", 8_000, "50 ek yapay zeka sorusu", ("ai", 50)),
    20: ("🤖", "AI +200 hak", "kredi", 25_000, "200 ek yapay zeka sorusu", ("ai", 200)),
    21: ("🗣️", "Ses +5 hak", "kredi", 3_000, "5 ek TTS/STT hakkı", ("ses", 5)),
    22: ("🗣️", "Ses +25 hak", "kredi", 12_000, "25 ek TTS/STT hakkı", ("ses", 25)),
    23: ("🗣️", "Ses +100 hak", "kredi", 40_000, "100 ek TTS/STT hakkı", ("ses", 100)),
    24: ("📦", "Bronz Kutu", "kutu", 3_000, "Sürpriz: altın, XP katlayıcı ya da ek hak", "bronz"),
    25: ("🎁", "Gümüş Kutu", "kutu", 15_000, "Daha değerli sürpriz kutu", "gumus"),
    26: ("💰", "Altın Kutu", "kutu", 60_000, "Büyük sürpriz kutu, jackpot şansı var", "altin"),
    27: ("⭐", "Yıldız Rozeti", "rozet", 6_000, "İsminin yanında görünen rozet", "⭐"),
    28: ("🔥", "Ateş Rozeti", "rozet", 12_000, "İsminin yanında görünen rozet", "🔥"),
    29: ("👑", "Taç Rozeti", "rozet", 30_000, "İsminin yanında görünen rozet", "👑"),
    30: ("💎", "Elmas Rozeti", "rozet", 75_000, "İsminin yanında görünen rozet", "💎"),
}
KATEGORILER = {
    "unvan": ("🏷️ Unvanlar", "unvan"), "renk": ("🎨 Renkler", "renk"), "xp": ("⚡ XP Katlayıcılar", "xp"),
    "kredi": ("🤖 Ek Haklar (AI / Ses)", "kredi"), "kutu": ("🎁 Sürpriz Kutular", "kutu"), "rozet": ("💎 Rozetler", "rozet"),
}
SLOT = {"unvan": "unvan", "renk": "renk", "rozet": "rozet"}
KUTULAR = {   # (ağırlık, tür, değer)  ortalama değer fiyatın altında kalır
    "bronz": [(60, "altin", (1000, 3500)), (20, "xp", 13), (15, "kredi", ("ai", 5)), (5, "altin", (6000, 6000))],
    "gumus": [(60, "altin", (6000, 14000)), (20, "xp", 14), (10, "kredi", ("ai", 50)), (10, "altin", (30000, 30000))],
    "altin": [(55, "altin", (30000, 55000)), (20, "xp", 15), (15, "kredi", ("ai", 200)), (7, "altin", (150000, 150000)),
              (3, "altin", (250000, 250000))],
}


def env(uid):
    e = veri["env"].setdefault(str(uid), {})
    e.setdefault("urun", {})
    e.setdefault("kullan", {})
    e.setdefault("kredi", {"ai": 0, "ses": 0})
    e.setdefault("booster", {"carpan": 1, "bitis": 0})
    e.setdefault("harcanan", 0)
    return e


def xp_carpan(uid):
    """v15 mesaj XP'sinde çarpılır."""
    e = veri["env"].get(str(uid))
    if e and e["booster"]["bitis"] > time.time():
        return float(e["booster"]["carpan"])
    return 1.0


def kredi_harca(uid, tur):
    """Günlük limit dolunca satın alınmış ek hak varsa birini harcar (v20.hak_harca çağırır)."""
    e = veri["env"].get(str(uid))
    if e and e["kredi"].get(tur, 0) > 0:
        e["kredi"][tur] -= 1
        isaretle()
        return True
    return False


def _kullanilan(uid, slot):
    no = env(uid)["kullan"].get(slot)
    return URUNLER.get(int(no)) if no else None


def ozel_unvan(uid):
    u = _kullanilan(uid, "unvan")
    return u[5] if u else ""


def ozel_rozet(uid):
    u = _kullanilan(uid, "rozet")
    return u[5] if u else ""


def ozel_renk(uid):
    u = _kullanilan(uid, "renk")
    return u[5] if u else None


def booster_ver(e, carpan, sure):
    """(başarılı_mı). Aynı çarpan uzar, farklı çarpan aktifken yenisi alınamaz."""
    simdi = time.time()
    b = e["booster"]
    if b["bitis"] > simdi:
        if b["carpan"] != carpan:
            return False
        b["bitis"] += sure
    else:
        b["carpan"], b["bitis"] = carpan, simdi + sure
    return True


def kutu_ac(e, tur):
    toplam = sum(a for a, _, _ in KUTULAR[tur])
    r = random.uniform(0, toplam)
    for agirlik, kind, deger in KUTULAR[tur]:
        r -= agirlik
        if r <= 0:
            break
    if kind == "altin":
        n = random.randint(*deger)
        return n, f"🪙 **{para(n)}** altın"
    if kind == "xp":
        _, _, _, _, _, (c, s) = URUNLER[deger][:6]
        if booster_ver(e, c, s):
            return 0, f"⚡ **XP x{c}** ({s // 3600} saat)"
        return 3000, "🪙 **3.000** altın (aktif XP katlayıcın olduğu için)"
    t, n = deger
    e["kredi"][t] = e["kredi"].get(t, 0) + n
    return 0, f"{'🤖 AI' if t == 'ai' else '🗣️ Ses'} **+{n}** ek hak"


_KILIT = {}


async def satin_al(uid, no, odeme="dlax"):
    """(başarılı_mı, mesaj). Kullanıcı başına kilit: çift tıklamayla iki kez ödeme alınmaz."""
    if no not in URUNLER:
        return False, "❌ Böyle bir ürün yok. `td!dukkan` ile listeye bak."
    emoji, ad, tur, fiyat, _, deger = URUNLER[no]
    try:
        fiyat = sys.modules["v51"].indirim(no, fiyat)      # günün ürünü indirimi
    except Exception:
        pass
    async with _KILIT.setdefault(uid, asyncio.Lock()):
        e = env(uid)
        if tur in SLOT and str(no) in e["urun"]:
            return False, f"ℹ️ **{ad}** zaten sende var. Kullanmak için `td!kullan {no}`."
        v15 = m("v15")
        c = v15.eko(0, uid)
        if odeme != "xcoin" and c["bakiye"] < fiyat:
            return False, f"❌ Yetersiz altın. Gerekli: **{para(fiyat)} 🪙**, cüzdanın: **{para(c['bakiye'])} 🪙**."
        if tur == "xp":
            b = e["booster"]
            if b["bitis"] > time.time() and b["carpan"] != deger[0]:
                return False, f"ℹ️ Şu an **x{int(b['carpan'])}** XP katlayıcın aktif. Bitince (<t:{int(b['bitis'])}:R>) farklı bir katlayıcı alabilirsin."
        x_odenen, islem_id = 0, None
        if odeme == "xcoin":
            import kopru
            if not kopru.KOPRU:
                return False, "❌ X Coin köprüsü şu an bağlı değil."
            x_odenen = kopru.KOPRU.diger_fiyat(fiyat)
            ok, bilgi, islem_id = await kopru.KOPRU.dus(uid, x_odenen)
            if not ok:
                return False, f"❌ X Coin ödemesi alınamadı: {bilgi}"
        else:
            c["bakiye"] -= fiyat
        try:
            e["harcanan"] += fiyat
            yazi = f"{emoji} **{ad}** satın alındı! (" + (f"-{para(x_odenen)} X Coin" if x_odenen else f"-{para(fiyat)} 🪙") + ")"
            if tur in SLOT:
                e["urun"][str(no)] = 1
                if not e["kullan"].get(SLOT[tur]):
                    e["kullan"][SLOT[tur]] = no
                    yazi += "\n✅ Otomatik olarak kullanılıyor."
                else:
                    yazi += f"\nKullanmak için: `td!kullan {no}`"
            elif tur == "xp":
                booster_ver(e, deger[0], deger[1])
                yazi += f"\n⚡ XP x{deger[0]} aktif, bitiş: <t:{int(e['booster']['bitis'])}:R>"
            elif tur == "kredi":
                e["kredi"][deger[0]] = e["kredi"].get(deger[0], 0) + deger[1]
                yazi += f"\n{'🤖' if deger[0] == 'ai' else '🗣️'} Ek hakkın: **{e['kredi'][deger[0]]}** (günlük limit dolunca otomatik kullanılır)"
            elif tur == "kutu":
                altin, metin = kutu_ac(e, deger)
                if altin:
                    c["bakiye"] += altin
                yazi += f"\n🎉 Kutudan çıkan: {metin}"
            v15.isaretle()
            isaretle()
        except Exception:
            if x_odenen:
                await kopru.KOPRU.iade_dene(islem_id, uid)   # ürün verilemedi: X Coin geri
            raise
    asyncio.create_task(say(uid, "alisveris"))
    return True, yazi + f"\n🧾 Ödenen fiyata %10 TDV dahil ({para(fiyat)} 🪙)."


# ======================================================================= PASİF KAZANÇ
# Herkes her şeyden küçük miktarda altın kazanır. tür: (ödül aralığı, günlük tavan, aynı türden iki ödül arası bekleme sn)
KAZANC = {
    "mesaj": ((4, 12), 1200, 45),
    "komut": ((2, 4), 150, 10),
    "tepki": ((1, 3), 60, 20),
    "ses": ((3, 3), 600, 0),             # sesli kanalda dakika başına (n = dakika)
    "ai": ((4, 8), 200, 20),
}
KAZANC_AD = {"mesaj": "💬 Mesaj", "komut": "⌨️ Komut", "tepki": "😀 Tepki", "ses": "🔊 Sesli kanal", "ai": "🤖 Yapay zeka"}
PREMIUM_KAZANC = {1: 1.25, 2: 1.5, 3: 2.0}


def _etk():
    """v47 altın etkinliği çarpanı (hafta sonu x2 vb.)."""
    try:
        mod = sys.modules.get("v47")
        return mod.carpan() if mod else 1.0
    except Exception:
        return 1.0


def kaz_carpan(uid):
    try:
        if m("v36").global_premium(uid):
            return PREMIUM_KAZANC.get(m("v20").veri["gk"].get(str(uid), 2), 1.0)
    except Exception:
        pass
    return 1.0


def kaz_kaydi(uid):
    gun = bugun()
    k = veri["kaz"].get(str(uid))
    if not k or k.get("gun") != gun:
        k = {"gun": gun, "src": {}, "son": {}, "ilk": False}
        veri["kaz"][str(uid)] = k
    return k


def kazan(uid, tur, n=1):
    """Pasif altın yatırır. (yatan_miktar, bugün_ilk_kazanç_mı) döner; tavan/bekleme doluysa (0, False)."""
    aralik, tavan, bekle = KAZANC[tur]
    simdi = time.time()
    k = kaz_kaydi(uid)
    if simdi - k["son"].get(tur, 0) < bekle:
        return 0, False
    c = kaz_carpan(uid) * _etk()
    kalan = int(tavan * c) - k["src"].get(tur, 0)
    if kalan <= 0:
        return 0, False
    miktar = min(kalan, int(random.randint(*aralik) * c * n))
    if miktar <= 0:
        return 0, False
    k["son"][tur] = simdi
    k["src"][tur] = k["src"].get(tur, 0) + miktar
    m("v15").eko_ekle(0, uid, miktar)
    ilk = not k["ilk"]
    k["ilk"] = True
    isaretle()
    return miktar, ilk


# ======================================================================= GÖREVLER
# tür: (şablon, hedef aralığı, altın aralığı, xp)
GOREVLER = {
    "mesaj": ("💬 {n} mesaj yaz", (15, 60), (300, 800), 40),
    "yanit": ("↩️ {n} mesaja yanıt ver", (3, 10), (300, 700), 30),
    "kanal": ("📚 {n} farklı kanalda yaz", (2, 5), (300, 700), 30),
    "sunucu": ("🌍 {n} farklı sunucuda mesaj yaz", (2, 2), (500, 900), 40),
    "tepki": ("😀 {n} mesaja tepki ver", (3, 12), (250, 600), 25),
    "dosya": ("🖼️ {n} resim/dosya gönder", (1, 4), (300, 700), 30),
    "ses_dk": ("🔊 Sesli kanalda {n} dakika kal", (10, 45), (400, 1000), 60),
    "komut": ("⌨️ {n} bot komutu kullan", (5, 15), (300, 700), 30),
    "ai": ("🤖 Yapay zekaya {n} soru sor", (2, 8), (300, 800), 40),
    "ses": ("🗣️ TTS/STT'yi {n} kez kullan", (1, 3), (400, 900), 40),
    "ciz": ("🎨 {n} resim çizdir (`td!ciz`)", (1, 2), (500, 1000), 50),
    "kod": ("💻 `td!kod` ile {n} kod yazdır", (1, 2), (400, 900), 40),
    "calis": ("💼 {n} kez çalış (`td!calis`)", (1, 3), (300, 700), 30),
    "balik": ("🎣 {n} kez balık tut (`td!balik`)", (2, 6), (300, 700), 30),
    "maden": ("⛏️ {n} kez maden kaz (`td!maden`)", (2, 6), (300, 700), 30),
    "kumar": ("🎰 {n} kez şansını dene (slot, rulet, çark...)", (2, 6), (300, 800), 30),
    "duello": ("⚔️ {n} düello yap (`td!duello`)", (1, 2), (500, 1000), 50),
    "seviye": ("⭐ `td!seviye` ile seviyene bak", (1, 1), (150, 300), 15),
    "bakiye": ("💰 `td!bakiye` ile cüzdanına bak", (1, 1), (150, 300), 15),
    "dukkan": ("🛒 `td!dukkan`a göz at", (1, 1), (150, 300), 15),
    "alisveris": ("🛍️ Dükkandan {n} ürün al", (1, 2), (500, 1000), 40),
}
KOMUT_GOREV = {"calis": "calis", "balik": "balik", "maden": "maden", "blackjack": "kumar", "rulet": "kumar", "cark": "kumar",
               "slot": "kumar", "kumar": "kumar", "yazitura": "kumar", "duello": "duello", "seviye": "seviye",
               "bakiye": "bakiye", "dukkan": "dukkan", "ciz": "ciz", "kod": "kod"}


def _uygun_turler(uid):
    """Kişiye verilebilecek görev türleri (olmayan özelliklerin görevi verilmez)."""
    turler = list(GOREVLER)
    bot = G.get("bot")
    try:
        u = bot.get_user(uid) if bot else None
        if u is None or len(u.mutual_guilds) < 2:
            turler.remove("sunucu")
    except Exception:
        turler.remove("sunucu")
    try:
        if not m("v36").global_premium(uid):
            turler.remove("ciz")
    except Exception:
        turler.remove("ciz")
    return turler


def gorev_kaydi(uid):
    """Kişinin bugünkü görevleri (yoksa kişiye özel ve tutarlı şekilde oluşturur). Küresel."""
    gun = bugun()
    k = veri["gorev"].get(str(uid))
    if k and k.get("gun") == gun:
        return k
    r = random.Random(f"{gun}:{uid}")
    turler = _uygun_turler(uid)
    secilen = ["mesaj"] + r.sample([t for t in turler if t != "mesaj"], GOREV_SAYISI - 1)
    gorevler = []
    for t in secilen:
        _, hedef, altin, xp = GOREVLER[t]
        gorevler.append({"t": t, "h": r.randint(*hedef), "a": r.randrange(altin[0], altin[1] + 1, 50), "x": xp})
    k = {"gun": gun, "gorevler": gorevler, "say": {}, "kanal": [], "sunucu": [], "alindi": [], "bonus": False}
    veri["gorev"][str(uid)] = k
    isaretle()
    return k


def gorev_temizle():
    gun = bugun()
    for u in [u for u, k in veri["kaz"].items() if k.get("gun") != gun]:
        veri["kaz"].pop(u, None)
    for u in [u for u, k in veri["gorev"].items() if k.get("gun") != gun]:
        veri["gorev"].pop(u, None)


def ilerleme(k, g):
    return min(g["h"], k["say"].get(g["t"], 0))


def tamam_mi(k, g):
    return k["say"].get(g["t"], 0) >= g["h"]


async def say(uid, tur, n=1, guild=None, kanal=None, sunucu=None, mesaj=None):
    """Görev ilerlemesi ekler; tamamlananların ödülünü (altın + XP) hemen yatırır."""
    try:
        k = gorev_kaydi(uid)
        g = next((x for x in k["gorevler"] if x["t"] == tur), None)
        if g is None:
            return
        if tur == "kanal":
            if kanal is not None and kanal not in k["kanal"]:
                k["kanal"].append(kanal)
            k["say"]["kanal"] = len(k["kanal"])
        elif tur == "sunucu":
            if sunucu is not None and sunucu not in k["sunucu"]:
                k["sunucu"].append(sunucu)
            k["say"]["sunucu"] = len(k["sunucu"])
        else:
            if k["say"].get(tur, 0) >= g["h"] and tur in k["alindi"]:
                return
            k["say"][tur] = k["say"].get(tur, 0) + n
        isaretle()
        if tamam_mi(k, g) and tur not in k["alindi"]:
            k["alindi"].append(tur)
            await _odul(uid, g, guild, mesaj)
            if all(x["t"] in k["alindi"] for x in k["gorevler"]) and not k["bonus"]:
                k["bonus"] = True
                await _bonus(uid, guild)
    except Exception as e:
        print(f"v45 görev hatası: {e!r}")


def say_bg(uid, tur, n=1, guild=None):
    """Senkron yerlerden (v20.hak_harca) çağrılır."""
    try:
        asyncio.get_running_loop().create_task(say(uid, tur, n, guild=guild))
    except RuntimeError:
        pass


async def _odul(uid, g, guild, mesaj):
    m("v15").eko_ekle(0, uid, int(g["a"] * _etk()))
    if guild is not None and g["x"]:
        uye = guild.get_member(uid)
        if uye is not None:
            try:
                await m("v15").xp_ekle(guild, uye, g["x"], duyur=False)
            except Exception as e:
                print(f"v45 xp hatası: {e!r}")
    if mesaj is not None:
        try:
            await mesaj.add_reaction("🎯")
        except (discord.Forbidden, discord.HTTPException, AttributeError):
            pass


def _seri_guncelle(uid):
    s = veri["seri"].setdefault(str(uid), {"n": 0, "son": ""})
    dun = (datetime.datetime.now(TR) - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    s["n"] = s["n"] + 1 if s["son"] == dun else 1
    s["son"] = bugun()
    return s["n"]


async def _bonus(uid, guild):
    seri = _seri_guncelle(uid)
    miktar = TUM_GOREV_BONUS + min(seri, 10) * 100
    m("v15").eko_ekle(0, uid, miktar)
    await dm_gonder(uid, discord.Embed(
        title="🎉 Bugünün tüm görevlerini bitirdin!",
        description=f"Bonus: **+{para(miktar)} 🪙**" + (f"\n🔥 **{seri} günlük** seri!" if seri > 1 else ""),
        color=0xFFCC00), sessiz=True)


def gorev_embed(uid, baslik="🎯 Günlük görevlerin"):
    k = gorev_kaydi(uid)
    satir, toplam = [], 0
    for g in k["gorevler"]:
        yazi = GOREVLER[g["t"]][0].format(n=g["h"])
        ok = g["t"] in k["alindi"]
        satir.append(f"{'✅' if ok else '⬜'} {yazi} — **{ilerleme(k, g)}/{g['h']}** • +{para(g['a'])} 🪙 +{g['x']} XP")
        toplam += g["a"]
    seri = veri["seri"].get(str(uid), {"n": 0, "son": ""})
    e = discord.Embed(title=baslik, description="\n".join(satir), color=0xFFCC00)
    e.add_field(name="🎁 Hepsini bitirirsen", value=f"+{para(TUM_GOREV_BONUS)} 🪙 bonus (seri başına +100)" if not k["bonus"] else "✅ Bonus alındı", inline=False)
    if seri["n"] and seri["son"] in (bugun(), (datetime.datetime.now(TR) - datetime.timedelta(days=1)).strftime("%Y-%m-%d")):
        e.add_field(name="🔥 Seri", value=f"{seri['n']} gün", inline=True)
    e.set_footer(text="🌍 Görevler tüm sunucularda ortak • Gece 00:00'da yenilenir • Ödüller otomatik yatar • Altınları td!dukkan'da harca")
    return e


# ======================================================================= DM
async def dm_gonder(uid, embed, sessiz=False):
    """DM yollar. Kapalıysa/yasaksa False. Üst üste hata veren kişiye artık denenmez."""
    if uid in veri["dm_kapali"]:
        return False
    try:
        if sys.modules["v53"].kapali(uid, embed):          # td!bildirim ile kapatılmış
            return False
    except Exception:
        pass
    bot = G.get("bot")
    try:
        u = bot.get_user(uid) or await bot.fetch_user(uid)
        await u.send(embed=embed)
        veri["dm_hata"].pop(str(uid), None)
        return True
    except (discord.Forbidden, discord.NotFound):
        n = veri["dm_hata"].get(str(uid), 0) + 1
        veri["dm_hata"][str(uid)] = n
        if n >= HIC_SEC_HATA and uid not in veri["dm_kapali"]:
            veri["dm_kapali"].append(uid)
        isaretle()
    except discord.HTTPException as e:
        if not sessiz:
            print(f"v45 DM hatası: {e!r}")
    return False


def gorulen_isaretle(uid):
    veri["gorulen"][str(uid)] = int(time.time())
    DURUM["kirli"] = True


async def gece_dongusu(bot):
    """Gün değişince (TR 00:00) görünen herkese günlük görevlerini DM yollar; kuyruk yeniden başlatmada kaybolmaz."""
    await bot.wait_until_ready()
    while True:
        try:
            gun = bugun()
            if not veri["tohum"]:                  # ilk kurulum: seviyesi olan herkesi tanı
                try:
                    simdi = int(time.time())
                    for uid, (xp, _) in m("v15").siralama_global():
                        if xp <= 0:
                            continue
                        veri["gorulen"].setdefault(uid, simdi)
                except Exception as e:
                    print(f"v45 tohum hatası: {e!r}")
                veri["tohum"] = True
                isaretle()
            if veri["son_gun"] != gun:
                ilk = veri["son_gun"] == ""
                veri["son_gun"] = gun
                gorev_temizle()
                if not ilk:                        # kurulum anında toplu DM atılmaz, sadece sonraki gün değişimlerinde
                    esik = time.time() - GORUNME_GUN * 86400
                    veri["kuyruk"] = [int(u) for u, t in veri["gorulen"].items() if t >= esik and int(u) not in veri["dm_kapali"]]
                    veri["gorulen"] = {u: t for u, t in veri["gorulen"].items() if t >= esik}
                isaretle()
                kaydet()
            while veri["kuyruk"]:
                uid = veri["kuyruk"].pop(0)
                isaretle()
                await dm_gonder(uid, gorev_embed(uid, "🌅 Günaydın! Bugünün görevleri hazır"), sessiz=True)
                await asyncio.sleep(DM_ARA)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"v45 gece döngüsü hatası: {e!r}")
        await asyncio.sleep(20)


# ======================================================================= KOMUTLAR
class Onay(discord.ui.View):
    def __init__(self, uid, no):
        super().__init__(timeout=60)
        self.uid, self.no = uid, no
        try:
            import kopru
            if kopru.KOPRU:
                fiyat = kopru.KOPRU.diger_fiyat(URUNLER[no][3])
                xb = discord.ui.Button(label=f"X Coin ile Al • {para(fiyat)}", emoji="🔁", style=discord.ButtonStyle.primary)
                xb.callback = self.x_ile
                self.add_item(xb)
        except Exception as hata:
            print(f"Köprü butonu eklenemedi: {hata!r}")

    async def interaction_check(self, interaction):
        if interaction.user.id != self.uid:
            await interaction.response.send_message("❌ Bu buton sana ait değil.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Satın al", emoji="✅", style=discord.ButtonStyle.success)
    async def evet(self, interaction, button):
        self.stop()
        ok, mesaj = await satin_al(self.uid, self.no)
        await interaction.response.edit_message(content=mesaj, embed=None, view=None)

    async def x_ile(self, interaction):
        self.stop()
        await interaction.response.defer()   # köprü isteği 3 saniyeden uzun sürebilir
        ok, mesaj = await satin_al(self.uid, self.no, odeme="xcoin")
        await interaction.edit_original_response(content=mesaj, embed=None, view=None)

    @discord.ui.button(label="İptal", emoji="✖️", style=discord.ButtonStyle.secondary)
    async def iptal(self, interaction, button):
        self.stop()
        await interaction.response.edit_message(content="🛒 İptal edildi.", embed=None, view=None)


def dukkan_embed(uid, kat=None):
    bakiye = m("v15").eko(0, uid)["bakiye"]
    if kat is None:
        e = discord.Embed(title="🛒 THEDLAXBOT Dükkanı", color=0xFFCC00,
                          description=f"**{len(URUNLER)} ürün** • Altınların tüm sunucularda geçerli.\nAşağıdan kategori seç 👇\n\n"
                                      + "\n".join(f"{ad} — {sum(1 for u in URUNLER.values() if u[2] == t)} ürün" for ad, t in KATEGORILER.values()))
    else:
        ad, tur = KATEGORILER[kat]
        satir = [f"`{no}` {u[0]} **{u[1]}** — " + (f"~~{para(u[3])}~~ **{para(sys.modules['v51'].indirim(no, u[3]))} 🪙**" if sys.modules['v51'].indirim(no, u[3]) < u[3] else f"**{para(sys.modules['v51'].indirim(no, u[3]))} 🪙**") + f"\n　_{u[4]}_" for no, u in URUNLER.items() if u[2] == tur]
        e = discord.Embed(title=f"🛒 {ad}", description="\n".join(satir), color=0xFFCC00)
    e.set_footer(text=f"Satın al: td!dukkanal <numara> • Bakiyen: {para(bakiye)} 🪙 • Altın kazan: td!gorevler")
    return e


class DukkanView(discord.ui.View):
    def __init__(self, uid):
        super().__init__(timeout=180)
        self.uid = uid
        s = discord.ui.Select(placeholder="Kategori seç...", options=[
            discord.SelectOption(label=ad.split(" ", 1)[1], emoji=ad.split(" ", 1)[0], value=k) for k, (ad, _) in KATEGORILER.items()])
        s.callback = self.sec
        self.add_item(s)

    async def interaction_check(self, interaction):
        if interaction.user.id != self.uid:
            await interaction.response.send_message("❌ Bu menü sana ait, `td!dukkan` yaz.", ephemeral=True)
            return False
        return True

    async def sec(self, interaction):
        await interaction.response.edit_message(embed=dukkan_embed(self.uid, interaction.data["values"][0]), view=self)


class SezonOnay(discord.ui.View):
    def __init__(self, uid):
        super().__init__(timeout=45)
        self.uid = uid

    async def interaction_check(self, interaction):
        if interaction.user.id != self.uid:
            await interaction.response.send_message("❌ Bu buton sana ait değil.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="EVET, SEZONU BİTİR", emoji="⚠️", style=discord.ButtonStyle.danger)
    async def evet(self, interaction, button):
        self.stop()
        await interaction.response.edit_message(content="⏳ Yedek alınıyor, sezon bitiriliyor...", embed=None, view=None)
        try:
            v42 = m("v42")
            ok = await v42.sezon_bitir(G["bot"], v42.ay_anahtar())
            await interaction.edit_original_response(content=(
                "✅ Sezon bitti, yeni sezon başladı. Herkesin altını ve seviyesi sıfırlandı, ödüller yeni sezonun başlangıç altını olarak yattı. DM'ler arka planda gidiyor." if ok
                else "❌ Yedek yazılamadığı için sezon bitirilmedi, hiçbir şey değişmedi (konsola bak)."))
        except Exception as ex:
            print(f"v45 sezon bitirme hatası: {ex!r}")
            await interaction.edit_original_response(content=f"❌ Sezon bitirilirken hata: `{ex!r}`. Yedek `sezon_yedek_*.json` dosyasında olabilir.")

    @discord.ui.button(label="İptal", emoji="✖️", style=discord.ButtonStyle.secondary)
    async def iptal(self, interaction, button):
        self.stop()
        await interaction.response.edit_message(content="İptal edildi, hiçbir şey değişmedi.", embed=None, view=None)


class V45Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.ses = {}                                  # {kullanıcı: sese giriş zamanı}

    # ---- olay dinleyicileri: görevleri sayar
    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot or message.guild is None:
            return
        uid = message.author.id
        gorulen_isaretle(uid)
        if len(message.content) >= 4 or message.attachments:
            miktar, ilk = kazan(uid, "mesaj")
            if ilk and miktar:
                try:
                    await message.add_reaction("💰")      # bugünkü ilk kazanç: sessiz bildirim
                except (discord.Forbidden, discord.HTTPException):
                    pass
        await say(uid, "mesaj", guild=message.guild, mesaj=message)
        await say(uid, "kanal", guild=message.guild, kanal=message.channel.id, mesaj=message)
        await say(uid, "sunucu", guild=message.guild, sunucu=message.guild.id, mesaj=message)
        if message.reference is not None:
            await say(uid, "yanit", guild=message.guild, mesaj=message)
        if message.attachments:
            await say(uid, "dosya", guild=message.guild, mesaj=message)

    @commands.Cog.listener()
    async def on_command_completion(self, ctx):
        if ctx.author.bot or ctx.guild is None or ctx.command is None:
            return
        uid = ctx.author.id
        gorulen_isaretle(uid)
        mesaj = ctx.message if ctx.interaction is None else None
        kazan(uid, "komut")
        await say(uid, "komut", guild=ctx.guild, mesaj=mesaj)
        tur = KOMUT_GOREV.get(ctx.command.name)
        if tur:
            await say(uid, tur, guild=ctx.guild, mesaj=mesaj)

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload):
        if payload.guild_id is None or payload.member is None or payload.member.bot:
            return
        kazan(payload.user_id, "tepki")
        await say(payload.user_id, "tepki", guild=self.bot.get_guild(payload.guild_id))

    @commands.Cog.listener()
    async def on_voice_state_update(self, uye, once, sonra):
        if uye.bot:
            return
        simdi = time.time()
        if sonra.channel is not None and once.channel is None:
            self.ses[uye.id] = simdi
        elif sonra.channel is None and uye.id in self.ses:
            dk = int((simdi - self.ses.pop(uye.id)) // 60)
            if 0 < dk <= 360:
                if once.channel is not None and any(not x.bot for x in once.channel.members):
                    kazan(uye.id, "ses", n=dk)               # yalnız başına kasılamaz: kanalda başka biri olmalı
                await say(uye.id, "ses_dk", n=dk, guild=uye.guild)

    # ---- görevler
    @commands.hybrid_command(name="gorevler", aliases=["görevler", "gorev", "görev", "gunlukgorev"])
    async def gorevler(self, ctx):
        """🎯 Günlük görevlerin (tüm sunucularda ortak, ödüller otomatik yatar)"""
        gorulen_isaretle(ctx.author.id)
        await ctx.send(embed=gorev_embed(ctx.author.id))

    @commands.command(name="gorevdm", aliases=["görevdm"], usage="[ac | kapat | test]")
    async def gorevdm(self, ctx, islem: str = ""):
        """📩 Her gece 00:00'daki görev DM'ini aç/kapat"""
        uid, islem = ctx.author.id, islem.lower()
        if islem in ("kapat", "off"):
            if uid not in veri["dm_kapali"]:
                veri["dm_kapali"].append(uid)
            isaretle()
            return await ctx.send("🔕 Günlük görev DM'i kapatıldı. Görevlerin yine `td!gorevler` ile görünür. Açmak için `td!gorevdm ac`.")
        if islem in ("ac", "aç", "on"):
            if uid in veri["dm_kapali"]:
                veri["dm_kapali"].remove(uid)
            veri["dm_hata"].pop(str(uid), None)
            isaretle()
        if islem == "test":
            ok = await dm_gonder(uid, gorev_embed(uid, "📩 Test: günlük görev DM'i"))
            return await ctx.send("✅ DM gönderildi." if ok else "❌ DM gönderilemedi. DM'lerin kapalı olabilir (Sunucu ayarları → Gizlilik → Doğrudan mesajlar).")
        durum = "kapalı 🔕" if uid in veri["dm_kapali"] else "açık 📩"
        await ctx.send(f"Günlük görev DM'i: **{durum}** (her gece 00:00, TR)\n`td!gorevdm ac` • `kapat` • `test`")

    @commands.command(name="gsezonsifirla")
    @commands.is_owner()
    async def gsezonsifirla(self, ctx):
        """🏁 (Bot sahibi) Global sezonu şimdi bitir: herkesin altını ve seviyesi sıfırlanır, herkese ödül yatar"""
        v42 = m("v42")
        sonuc, sv, sr = v42.hesapla()
        e = discord.Embed(title="⚠️ Global sezon şimdi bitsin mi?", color=0xFFCC00,
                          description=f"Herkesin **altını (cüzdan + banka) ve seviyesi sıfırlanacak**. **Geri alınamaz** (yedek `sezon_yedek_*.json` olarak alınır).\n\n"
                                      f"🎁 **Herkese ödül:** katılımcı **{para(len(sonuc))}** kişiye toplam **{para(sum(r['altin'] for r in sonuc.values()))} 🪙** dağıtılır "
                                      f"(katılım, seviye, sıralama ve başarım ödülleri, ilk 3'e PREMIUM günü). Ödüller yeni sezonun başlangıç altını olur, herkese DM gider.\n"
                                      "PREMIUM, rozetler, başarımlar ve eşyalar **korunur**.\n\n"
                                      "_Aynı işlem her ayın 1'i 00:00'da (TSİ) kendiliğinden de olur; ayrıntı: `td!gsezon`, `td!gsezonayar`._")
        await ctx.send(embed=e, view=SezonOnay(ctx.author.id))

    @commands.hybrid_command(name="kazanc", aliases=["kazanç", "gelir"])
    async def kazanc(self, ctx):
        """💰 Bugün hangi işten ne kadar altın kazandın? (günlük tavanlar)"""
        uid = ctx.author.id
        k = kaz_kaydi(uid)
        c = kaz_carpan(uid) * _etk()
        satir, toplam = [], 0
        for t, (_, tavan, _) in KAZANC.items():
            a = k["src"].get(t, 0)
            toplam += a
            satir.append(f"{KAZANC_AD[t]}: **{para(a)}** / {para(int(tavan * c))} 🪙")
        g = gorev_kaydi(uid)
        gorev = sum(x["a"] for x in g["gorevler"] if x["t"] in g["alindi"])
        e = discord.Embed(title="💰 Bugünkü kazancın", description="\n".join(satir), color=0xFFCC00)
        e.add_field(name="🎯 Görev ödülleri", value=f"**{para(gorev)}** 🪙 (`td!gorevler`)", inline=False)
        e.add_field(name="📈 Seviye atlayınca", value="Her yeni seviyede **seviye × 25** 🪙", inline=False)
        e.set_footer(text=f"Pasif toplam: {para(toplam)} 🪙" + (f" • 💎 PREMIUM x{c:g}" if c > 1 else " • 💎 PREMIUM ile daha çok") + " • Sezon: td!gsezon")
        await ctx.send(embed=e)

    # ---- dükkan
    @commands.hybrid_command(name="dukkan", aliases=["dükkan", "shop"])
    async def dukkan(self, ctx):
        """🛒 Dükkan: unvan, renk, XP katlayıcı, ek hak, kutu ve rozetler"""
        gorulen_isaretle(ctx.author.id)
        v = DukkanView(ctx.author.id)
        await ctx.send(embed=dukkan_embed(ctx.author.id), view=v)

    @commands.command(name="dukkanal", aliases=["dükkanal", "urunal", "ürünal"], usage="<ürün numarası>")
    async def dukkanal(self, ctx, no: int = 0):
        """🛒 Dükkandan ürün al"""
        u = URUNLER.get(no)
        if u is None:
            return await ctx.send("Kullanım: `td!dukkanal <numara>` (numaralar `td!dukkan` listesinde)")
        bakiye = m("v15").eko(0, ctx.author.id)["bakiye"]
        e = discord.Embed(title=f"{u[0]} {u[1]}", description=f"{u[4]}\n\nFiyat: **{para(u[3])} 🪙** • Cüzdanın: **{para(bakiye)} 🪙** "
                                                               + ("✅" if bakiye >= u[3] else "❌ yetersiz"), color=0xFFCC00)
        await ctx.send(embed=e, view=Onay(ctx.author.id, no))

    @commands.command(name="urunlerim", aliases=["ürünlerim", "inventory", "dukkanenvanter"], usage="[@kişi]")
    async def urunlerim(self, ctx, uye: discord.Member = None):
        """🎒 Dükkandan aldığın ürünler ve aktif etkilerin"""
        uye = uye or ctx.author
        e = env(uye.id)
        satir = {}
        for no, _ in e["urun"].items():
            u = URUNLER.get(int(no))
            if u:
                isaret = " ✅" if str(e["kullan"].get(SLOT[u[2]])) == no else ""
                satir.setdefault(u[2], []).append(f"`{no}` {u[0]} {u[1]}{isaret}")
        emb = discord.Embed(title=f"🎒 {uye.display_name} • Ürünlerim", color=ozel_renk(uye.id) or 0x5865F2)
        for tur, ad in (("unvan", "🏷️ Unvanlar"), ("renk", "🎨 Renkler"), ("rozet", "💎 Rozetler")):
            if satir.get(tur):
                emb.add_field(name=ad, value="\n".join(satir[tur]), inline=False)
        b = e["booster"]
        if b["bitis"] > time.time():
            emb.add_field(name="⚡ Aktif XP katlayıcı", value=f"x{int(b['carpan'])} • bitiş <t:{int(b['bitis'])}:R>", inline=False)
        emb.add_field(name="🎁 Ek haklar", value=f"🤖 AI: **{e['kredi'].get('ai', 0)}** • 🗣️ Ses: **{e['kredi'].get('ses', 0)}**", inline=False)
        emb.add_field(name="🪙 Dükkanda harcanan", value=para(e["harcanan"]), inline=False)
        if len(emb.fields) == 2:
            emb.description = "_Henüz ürünün yok. `td!dukkan`_"
        emb.set_footer(text="Kullan: td!kullan <numara> • Kaldır: td!kullan kaldir unvan|renk|rozet")
        await ctx.send(embed=emb)

    @commands.command(name="kullan", aliases=["use"], usage="<ürün numarası> | kaldir <unvan|renk|rozet>")
    async def kullan(self, ctx, *args):
        """✅ Sahip olduğun unvan/renk/rozeti kullan ya da kaldır"""
        e = env(ctx.author.id)
        if args and args[0].lower() in ("kaldir", "kaldır", "cikar", "çıkar") and len(args) > 1 and args[1].lower() in SLOT.values():
            e["kullan"].pop(args[1].lower(), None)
            isaretle()
            return await ctx.send(f"✅ {args[1].lower()} kaldırıldı.")
        if not args or not args[0].isdigit():
            return await ctx.send("Kullanım: `td!kullan <numara>` • `td!kullan kaldir unvan|renk|rozet`")
        no = int(args[0])
        u = URUNLER.get(no)
        if u is None or u[2] not in SLOT:
            return await ctx.send("❌ Bu numara kullanılabilir bir ürün değil (unvan, renk ya da rozet olmalı).")
        if str(no) not in e["urun"]:
            return await ctx.send(f"❌ **{u[1]}** sende yok. `td!dukkanal {no}`")
        e["kullan"][SLOT[u[2]]] = no
        isaretle()
        await ctx.send(f"✅ **{u[1]}** artık kullanılıyor.")


async def kur(bot, g):
    yukle()
    G["bot"] = bot
    G.update(g)
    bot.remove_command("gorevler")                     # eski sunucu bazlı görev komutu yerine küresel olan gelir
    await bot.add_cog(V45Cog(bot))
    bot._v45_kayit = asyncio.create_task(kaydet_dongusu())
    bot._v45_gece = asyncio.create_task(gece_dongusu(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🛒 Dükkan & 🎯 Görevler (v4.7)"] = [
            "`dukkan` 30 ürünlü dükkan (unvan, renk, XP katlayıcı, ek AI/ses hakkı, sürpriz kutu, rozet)  •  `dukkanal <no>` satın al",
            "`urunlerim` Ürünlerin ve aktif etkilerin  •  `kullan <no>` unvan/renk/rozet kullan",
            "`kazanc` Bugün hangi işten ne kadar altın kazandın (mesaj, komut, tepki, ses, yapay zeka)",
            "`gsezonsifirla` (sahip) Sezonu şimdi bitir (aylık sezonla aynı ödüller)  •  `gorevler` 5 günlük görev (tüm sunucularda ortak, ödüller otomatik)  •  `gorevdm [ac|kapat|test]` Her gece 00:00 DM",
        ]
