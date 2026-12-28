# -*- coding: utf-8 -*-
"""
THEDLAX BOT v2.0 - PREMIUM modülü

main.py bunu v18.py'den sonra otomatik yükler. Bu dosya yoksa bot yine açılır.
Komutlar (td!komut ve /vip, /ciz ... olarak çalışır; slash tarafı v20_slash.py ile gruplanır):
  👑 PREMIUM   : premiumver, premiumal, premiumlistesi, vip, premiumgunluk  (3 kademe: PREMIUM, PREMIUM+, PREMIUM MAX)
  ✨ PREMIUM+  : viprol (kişisel renkli rol), vipkanal [ses] (PREMIUM'lere özel yazı/ses kanalı)
  🎨 Çizim : ciz (yapay zekayla resim çizer, sadece PREMIUM)

PREMIUM avantajları:
  - PREMIUM rolü (süreli ya da kalıcı, süre dolunca rol otomatik alınır, bitmeden 1 gün önce DM uyarısı)
  - premiumgunluk: günlük bonus + her gün üst üste alırsan seri bonusu
  - Rol marketinde indirim
  - Kişisel rol (kendi adın + istediğin renk) ve PREMIUM'lere özel sohbet kanalı
  - ciz: yapay zekayla resim çizme (Gemini)
  - Yapay zekada (td!ai) bekleme süresi kısa, otomatik selamlaşmada adının yanına kademe simgesi eklenir
  - PREMIUM'lere özel yazı ve ses kanalı (vipkanal / vipkanal ses)
  - PREMIUM olunca hoş geldin DM'i
Veriler veri_v20.json dosyasında tutulur.
"""
import io
import os
import json
import time
import atexit
import asyncio
import base64
import datetime
import random
import threading
import urllib.parse
import urllib.request
import urllib.error

import discord
from discord import app_commands
from discord.ext import commands
from v15 import eko_ekle, para, xp_ekle, riskli_rol, NO_PING

DOSYA = "veri_v20.json"
TR = datetime.timezone(datetime.timedelta(hours=3))

# ----------------------------------------------------------------------
# Ayarlar
# ----------------------------------------------------------------------
VIP_ROL_ADI = "💎 PREMIUM (Beta)"       # premiumkur rol vermezsen bu adla rol açar
VIP_GUNLUK_PARA = 500        # premiumgunluk: verilen para
VIP_GUNLUK_XP = 100          # premiumgunluk: verilen XP
VIP_GUNLUK_SURE = 86400      # premiumgunluk bekleme süresi (saniye)
VIP_SERI_BONUS = 0.10        # her seri günü için +%10 (en fazla VIP_SERI_MAX gün sayılır)
VIP_SERI_MAX = 10
VIP_MAX_GUN = 3650           # premiumver için en fazla gün
VIP_UYARI_SURE = 86400       # bitmeye kaç saniye kala DM ile haber verilsin

CIZ_BEKLEME = 30             # ciz: kişi başı bekleme (saniye)
CIZ_MAX_HARF = 500           # tarif en fazla kaç karakter
CIZ_ZAMAN_ASIMI = 75         # çizim en fazla kaç saniye beklensin (sonra hata mesajı verilir)
# Sırayla denenir; model bulunamazsa (404) bir sonrakine geçer.
RESIM_MODELLER = ["gemini-3.1-flash-image", "gemini-3.1-flash-image-preview", "gemini-2.5-flash-image"]

# PREMIUM kademeleri: gunluk = günlük bonus çarpanı, indirim = rol marketi indirimi, ciz = günlük resim hakkı
KADEMELER = {
    # ai/ses: günlük mesaj/hak sınırı (0 = sınırsız) • xp: XP çarpanı • aylik: aylık altın hediyesi • fiyat: ay başı (global, tüm sunucularda)
    1: {"ad": "Pro", "emoji": "💠", "gunluk": 1.0, "indirim": 0.10, "ciz": 5, "ai": 100, "ses": 15, "xp": 1.25, "aylik": 0, "fiyat": 100_000},
    2: {"ad": "Max", "emoji": "💎", "gunluk": 1.5, "indirim": 0.20, "ciz": 15, "ai": 300, "ses": 40, "xp": 1.5, "aylik": 40_000, "fiyat": 200_000},
    3: {"ad": "Ultra", "emoji": "👑", "gunluk": 2.0, "indirim": 0.30, "ciz": 40, "ai": 0, "ses": 0, "xp": 2.0, "aylik": 150_000, "fiyat": 500_000},
}

# Resim sağlayıcıları, sırayla denenir:
#   "gemini"   : senin Google anahtarın (kota/yetki yoksa otomatik atlanır)
#   "ucretsiz" : pollinations.ai, anahtar gerektirmez (anonim kullanımda ~15 saniyede 1 istek)
# Sadece ücretsizi kullanmak istersen: RESIM_SAGLAYICI = ("ucretsiz",)
RESIM_SAGLAYICI = ("gemini", "cloudflare", "ucretsiz")
GEMINI_KAPALI_SURE = 1800    # Gemini kota/yetki hatası verince kaç saniye hiç denenmesin
UCRETSIZ_ARALIK = 16         # ücretsiz servise iki istek arası en az kaç saniye
UCRETSIZ_URL = "https://image.pollinations.ai/prompt/"

gemini_kapali_bitis = 0.0
_ucretsiz_kilit = threading.Lock()
_ucretsiz_son = 0.0

METIN_MODELLER = ["gemini-3.1-flash-lite", "gemini-3.6-flash"]   # kur() içinde main.py'deki AI_MODELLER ile değişir
GEMINI_KEY = None            # kur() içinde main.py'den alınır (API koduna dokunulmaz)
GEMINI_PREMIUM_KEY = None    # PREMIUM üyelere özel anahtar (boşsa normal anahtar)
import contextvars
PREMIUM_ISTEK = contextvars.ContextVar("premium_istek", default=False)


def _anahtar():
    return GEMINI_PREMIUM_KEY if (PREMIUM_ISTEK.get() and GEMINI_PREMIUM_KEY) else GEMINI_KEY


RENKLER = {
    "kirmizi": 0xE74C3C, "kırmızı": 0xE74C3C, "mavi": 0x3498DB, "yesil": 0x2ECC71, "yeşil": 0x2ECC71,
    "sari": 0xF1C40F, "sarı": 0xF1C40F, "mor": 0x9B59B6, "turuncu": 0xE67E22, "pembe": 0xFF69B4,
    "siyah": 0x23272A, "beyaz": 0xFFFFFF, "altin": 0xFFD700, "altın": 0xFFD700, "turkuaz": 0x1ABC9C,
    "gri": 0x95A5A6, "lacivert": 0x1F3A93, "bordo": 0x800020,
}

# ----------------------------------------------------------------------
# Veri
# ----------------------------------------------------------------------
veri = {"sunucu": {}, "vip": {}, "gunluk": {}, "kisisel": {}, "ciz": {}, "uyari": {}, "kademe": {}, "genel": {}, "aylik": {}, "profil": {}, "hak": {}, "gk": {}, "aiban": {}}
kirli = False


def isaretle20():
    global kirli
    kirli = True


def yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            v = json.load(f)
    except FileNotFoundError:
        return
    except Exception as e:
        print(f"v20 verisi okunamadı: {e!r}")
        return
    for k in veri:
        if isinstance(v.get(k), dict):
            veri[k] = v[k]
    hak_temizle()


def kaydet():
    global kirli
    gecici = DOSYA + ".tmp"
    try:
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        kirli = False
    except Exception as e:
        print(f"v20 verisi kaydedilemedi: {e!r}")


def vip_global_tasi():
    """Eski sunucu bazlı PREMIUM kayıtlarını tek global kayda taşır (PREMIUM tüm sunucularda ortak)."""
    if not any(veri["vip"].values()):
        return
    simdi = time.time()
    for gid, kayit in list(veri["vip"].items()):
        for uid, bitis in list(kayit.items()):
            if bitis != 0 and bitis <= simdi:
                continue
            mevcut = veri["genel"].get(uid)
            kad = veri["kademe"].get(gid, {}).get(uid, 1)
            if mevcut is None or (mevcut != 0 and (bitis == 0 or bitis > mevcut)):
                veri["genel"][uid] = bitis
            if uid not in veri["gk"] or kad > veri["gk"][uid]:
                veri["gk"][uid] = kad
    veri["vip"] = {}
    veri["kademe"] = {}
    isaretle20()


def vip_kayit(gid):
    """{kullanıcı_id: bitiş_zamanı}  (0 = kalıcı)"""
    return veri["vip"].setdefault(str(gid), {})


def vip_mi(gid, uid):
    """Satın alınan (tüm sunucularda geçerli) ya da bu sunucuda verilen PREMIUM geçerli mi?"""
    simdi = time.time()
    g = veri["genel"].get(str(uid))
    if g is not None and (g == 0 or g > simdi):
        return True
    bitis = veri["vip"].get(str(gid), {}).get(str(uid))
    return bitis is not None and (bitis == 0 or bitis > simdi)


# ----------------------------------------------------------------------
# Günlük ücretsiz hak sınırı (PREMIUM olmayanlar): yapay zeka mesajı ve ses (TTS + STT toplam)
# ----------------------------------------------------------------------
AI_UCRETSIZ_GUNLUK = 30      # ücretsiz: yapay zeka sohbeti, kişi başı günlük mesaj
SES_UCRETSIZ_GUNLUK = 3      # ücretsiz: TTS (konus) + STT (yaziyacevir) TOPLAM günlük hak
HAK_LIMIT = {"ai": AI_UCRETSIZ_GUNLUK, "ses": SES_UCRETSIZ_GUNLUK}
HAK_ADI = {"ai": "yapay zeka mesaj", "ses": "ses (TTS + STT toplam)"}
HAK_MESAJ = {
    "ai": "💬 Bugünkü **{n}** ücretsiz yapay zeka mesaj hakkını kullandın. Hak gece **00:00**'da (TR) yenilenir.\n💎 Daha fazlası için PREMIUM: `td!premium`",
    "ses": "🗣️ Bugünkü **{n}** ücretsiz ses hakkını (TTS + STT toplam) kullandın. Hak gece **00:00**'da (TR) yenilenir.\n💎 Daha fazlası için PREMIUM: `td!premium`",
}


def hak_bugun():
    return datetime.datetime.now(TR).strftime("%Y-%m-%d")


def hak_kayit(uid):
    bugun = hak_bugun()
    k = veri["hak"].get(str(uid))
    if not k or k.get("gun") != bugun:
        k = {"gun": bugun, "ai": 0, "ses": 0, "uyari": False}
        veri["hak"][str(uid)] = k
        isaretle20()
    return k


def hak_temizle():
    bugun = hak_bugun()
    for u in [u for u, k in veri["hak"].items() if not isinstance(k, dict) or k.get("gun") != bugun]:
        veri["hak"].pop(u, None)


def hak_limit(gid, uid, tur):
    """Günlük hak sınırı (None = sınırsız). PREMIUM kademesine göre artar."""
    if vip_mi(gid, uid):
        v = KADEMELER[kademe_al(gid, uid)].get(tur, 0)
        return v if v else None
    return HAK_LIMIT[tur]


def hak_kalan(gid, uid, tur):
    lim = hak_limit(gid, uid, tur)
    return None if lim is None else max(0, lim - hak_kayit(uid)[tur])


def hak_harca(gid, uid, tur):
    """Hak varsa bir tane harcar ve True döner."""
    lim = hak_limit(gid, uid, tur)
    k = hak_kayit(uid)
    if lim is not None and k[tur] >= lim:
        try:   # dükkandan alınmış ek hak varsa onu harca
            mod = __import__("sys").modules.get("v45")
            if mod and mod.kredi_harca(uid, tur):
                mod.say_bg(uid, tur, 1)
                return True
        except Exception:
            pass
        return False
    k[tur] += 1
    isaretle20()
    try:
        mod = __import__("sys").modules.get("v45")
        if mod:
            mod.say_bg(uid, tur, 1)
    except Exception:
        pass
    return True


def hak_iade(gid, uid, tur):
    """İşlem başarısız olduysa hakkı geri ver."""
    k = hak_kayit(uid)
    if k[tur] > 0:
        k[tur] -= 1
        isaretle20()


def hak_mesaj(tur, gid=0, uid=0):
    if uid and vip_mi(gid, uid):
        return (f"💎 Bugünkü **{hak_limit(gid, uid, tur)}** {HAK_ADI[tur]} hakkını doldurdun ({kademe_ad(kademe_al(gid, uid))}). "
                "Hak gece **00:00**'da (TR) yenilenir.\n⬆️ Daha yüksek kademe: `td!premiumsatinal`")
    return HAK_MESAJ[tur].format(n=HAK_LIMIT[tur])


def hak_uyari_ver(uid):
    """Sessiz (kendiliğinden) sohbette limit mesajı günde sadece bir kez gösterilsin."""
    k = hak_kayit(uid)
    if k.get("uyari"):
        return False
    k["uyari"] = True
    isaretle20()
    return True


def kademe_tablo():
    ek = {1: "", 2: " • 🎬 gerçek video", 3: " • 🎬 gerçek video • 🤖 `botprofil` • 📢 `reklam`"}
    satir = []
    for k, b in KADEMELER.items():
        satir.append(
            f"{b['emoji']} **{b['ad']}** — **{fiyat_yaz(b['fiyat'])} 🪙**/ay\n"
            f"　💬 AI {b['ai'] or 'sınırsız'}/gün • 🗣️ ses {b['ses'] or 'sınırsız'}/gün • 🎨 çiz {b['ciz']}/gün • 📈 XP x{b['xp']:g}\n"
            f"　🎁 günlük x{b['gunluk']:g} • 🛒 market %{int(b['indirim'] * 100)}"
            + (f" • 🪙 aylık {para(b['aylik'])}" if b["aylik"] else "") + ek[k])
    return "\n".join(satir)


# ----------------------------------------------------------------------
# 🔨 Yapay zeka engeli (td!aiban) + otomatik suistimal engeli
# ----------------------------------------------------------------------
import re as _re_ai
AI_KUFUR = _re_ai.compile(
    r"(?<!\w)(amk|aq|amq|orospu\w*|oç|siktir\w*|sikim\w*|sikeyim\w*|piç|yarrak\w*|ibne|puşt|şerefsiz|serefsiz|"
    r"gerizekal\w*|salak|aptal|dangalak|embesil|ananı\w*|anani\w*|bacını\w*)(?!\w)", _re_ai.I)
AI_STRIKE_LIMIT = 3                                  # bu kadar uyarıda otomatik engel
AI_STRIKE_PENCERE = 3600                             # uyarılar 1 saat temiz kalınca silinir
AI_BAN_SURELER = (6 * 3600, 24 * 3600, 7 * 86400)    # 1., 2., 3+. otomatik engel süresi
_AI_SON, _AI_STRIKE = {}, {}


def _ai_norm(t):
    return _re_ai.sub(r"\W+", "", str(t).lower())


def _ai_anlamsiz(t):
    n = _ai_norm(t)
    if len(n) < 6:
        return False
    return (len(set(n)) <= 2 or bool(_re_ai.search(r"(.)\1{6,}", n))
            or bool(_re_ai.match(r"^(?:asd|sdf|qwe|wer|zxc|dfg|jkl|fgh)+\w{0,3}$", n)))


def aiban_bilgi(uid):
    r = veri["aiban"].get(str(uid))
    if not r or not r.get("aktif"):
        return None
    if r.get("bitis") and r["bitis"] <= time.time():
        r["aktif"] = False
        isaretle20()
        return None
    return r


def aiban_ver(uid, sure_sn, sebep, oto=False):
    ceza = veri["aiban"].get(str(uid), {}).get("ceza", 0) + 1
    veri["aiban"][str(uid)] = {"aktif": True, "bitis": (time.time() + sure_sn) if sure_sn else 0,
                               "sebep": sebep, "ceza": ceza, "oto": oto}
    isaretle20()


def aiban_kaldir(uid):
    r = veri["aiban"].get(str(uid))
    _AI_STRIKE.pop(uid, None)
    if not r:
        return False
    var = bool(r.get("aktif"))
    r["aktif"], r["ceza"] = False, 0
    isaretle20()
    return var


def aiban_mesaj(b):
    sure = f"<t:{int(b['bitis'])}:R> kalkacak" if b.get("bitis") else "kalıcı"
    return f"🔨 Yapay zekadan engellendin ({b.get('sebep', '')}) — {sure}."


def ai_suistimal(uid, metin, sessiz=False):
    """Bota hakaret/spam/anlamsız mesajı yakalar. None = sorun yok, yazı = uyarı ya da engel mesajı."""
    simdi = time.time()
    liste = [x for x in _AI_SON.get(uid, []) if simdi - x[0] < 60]
    n = _ai_norm(metin)
    liste.append((simdi, n))
    _AI_SON[uid] = liste[-30:]
    if len(_AI_SON) > 5000:
        for u in [u for u, l in _AI_SON.items() if not l or simdi - l[-1][0] > 60]:
            _AI_SON.pop(u, None)
    sebep = None
    if not sessiz and AI_KUFUR.search(str(metin)):
        sebep = "bota hakaret / küfür"
    elif sum(1 for t, _ in liste if simdi - t < 20) >= 8:
        sebep = "aşırı hızlı mesaj (spam)"
    elif n and sum(1 for _, x in liste if x == n) >= 4:
        sebep = "aynı mesajı tekrar tekrar yazma"
    elif not sessiz and _ai_anlamsiz(metin):
        sebep = "anlamsız / boş mesaj"
    if not sebep:
        return None
    st = _AI_STRIKE.get(uid)
    if not st or simdi - st[1] > AI_STRIKE_PENCERE:
        st = [0, simdi]
    st[0] += 1
    st[1] = simdi
    _AI_STRIKE[uid] = st
    if st[0] >= AI_STRIKE_LIMIT:
        _AI_STRIKE.pop(uid, None)
        ceza = veri["aiban"].get(str(uid), {}).get("ceza", 0)
        aiban_ver(uid, AI_BAN_SURELER[min(ceza, len(AI_BAN_SURELER) - 1)], f"otomatik: {sebep}", oto=True)
        return aiban_mesaj(aiban_bilgi(uid))
    return f"⚠️ Uyarı {st[0]}/{AI_STRIKE_LIMIT}: {sebep}. Devam edersen yapay zekadan geçici engellenirsin."


def profil_al(uid):
    return veri["profil"].get(str(uid), {})


def profil_yaz(uid, **alanlar):
    p = veri["profil"].setdefault(str(uid), {})
    for k, deger in alanlar.items():
        if deger:
            p[k] = deger
        else:
            p.pop(k, None)
    isaretle20()


def kademe_al(gid, uid):
    """PREMIUM kademesi (1 Pro, 2 Max, 3 Ultra). Satın alınan PREMIUM global: kademe de her sunucuda aynı."""
    g = veri["genel"].get(str(uid))
    if g is not None and (g == 0 or g > time.time()):
        k = veri["gk"].get(str(uid), 2)          # kademe kaydı olmayan eski alıcılar Max sayılır
        return k if k in KADEMELER else 2
    k = veri["kademe"].get(str(gid), {}).get(str(uid), 1)
    return k if k in KADEMELER else 1


def kademe_ad(k):
    b = KADEMELER[k]
    return f"{b['emoji']} {b['ad']}"


def vip_indirim(gid, uid, fiyat):
    """PREMIUM ise fiyata kademesine göre indirim uygular (v18 satinal kullanır)."""
    if vip_mi(gid, uid):
        oran = KADEMELER[kademe_al(gid, uid)]["indirim"]
        if oran:
            return max(1, int(fiyat * (1 - oran)))
    return fiyat


def bitis_yaz(bitis):
    return "♾️ kalıcı" if not bitis else f"<t:{int(bitis)}:R>"


def renk_coz(metin):
    """'#ff8800', 'ff8800' ya da 'kırmızı' -> sayı. Olmazsa None."""
    m = metin.strip().lower()
    if m in RENKLER:
        return RENKLER[m]
    m = m.lstrip("#")
    if len(m) == 6:
        try:
            return int(m, 16)
        except ValueError:
            return None
    return None


# ----------------------------------------------------------------------
# 🎨 Yapay zekayla resim çizme (Gemini)
# ----------------------------------------------------------------------
def resim_cikar(sonuc):
    """Gemini cevabından resmi çıkarır. (bayt, neden) döner; neden: '', 'engel', 'bos'."""
    if (sonuc.get("promptFeedback") or {}).get("blockReason"):
        return None, "engel"
    adaylar = sonuc.get("candidates") or []
    if not adaylar:
        return None, "bos"
    for parca in (adaylar[0].get("content") or {}).get("parts") or []:
        inline = parca.get("inlineData") or parca.get("inline_data")
        if inline and inline.get("data"):
            return base64.b64decode(inline["data"]), ""
    if str(adaylar[0].get("finishReason", "")).upper() in ("SAFETY", "IMAGE_SAFETY", "PROHIBITED_CONTENT"):
        return None, "engel"
    return None, "bos"


def resim_model(model, tarif):
    """Tek bir modele sorar (ayrı thread'de çalışır). (png_bayt, hata_kodu, detay) döner."""
    if not GEMINI_KEY:
        return None, "anahtar", "API anahtarı bulunamadı"
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload = {
            "contents": [{"parts": [{"text": tarif}]}],
            "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8", "x-goog-api-key": _anahtar()},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=40) as r:
            sonuc = json.loads(r.read().decode("utf-8"))
        bayt, neden = resim_cikar(sonuc)
        if bayt:
            return bayt, "", ""
        return None, neden, "model resim döndürmedi" if neden == "bos" else "güvenlik filtresi"
    except urllib.error.HTTPError as e:
        govde = e.read().decode("utf-8", errors="ignore")
        try:
            detay = json.loads(govde).get("error", {}).get("message", govde)
        except Exception:
            detay = govde
        print(f"Resim hatası ({model}) HTTP {e.code}: {detay[:300]}")
        kod = "kota" if e.code == 429 else ("yetki" if e.code in (400, 403) else f"HTTP {e.code}")
        return None, kod, f"HTTP {e.code}: {detay[:200]}"
    except Exception as e:
        print(f"Resim hatası ({model}): {e!r}")
        return None, type(e).__name__, repr(e)[:200]


def ingilizce_tarif(tarif):
    """Türkçe tarifi resim modelinin iyi anladığı ayrıntılı İngilizce tarife çevirir (ücretsiz servis Türkçe'yi
    anlamadığı için resimler alakasız çıkıyordu). Olmazsa özgün tarifi döner. Ayrı thread'de çalışır."""
    if not GEMINI_KEY:
        return tarif
    istek = (
        "Translate the following image request into one clear English image-generation prompt. "
        "Keep EVERY subject, number, color, place and detail exactly as asked, do not invent new subjects, "
        "do not change the meaning. You may add short style words at the end (detailed, high quality, sharp focus). "
        "Reply with ONLY the prompt, no quotes, no explanation.\n\nRequest: " + tarif
    )
    for model in METIN_MODELLER:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            payload = {"contents": [{"parts": [{"text": istek}]}], "generationConfig": {"maxOutputTokens": 300}}
            req = urllib.request.Request(
                url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json; charset=utf-8", "x-goog-api-key": _anahtar()},
                method="POST")
            with urllib.request.urlopen(req, timeout=20) as r:
                sonuc = json.loads(r.read().decode("utf-8"))
            parcalar = (sonuc.get("candidates") or [{}])[0].get("content", {}).get("parts") or []
            metin = "".join(p.get("text", "") for p in parcalar).strip().strip('"')
            if 3 <= len(metin) <= 900:
                return metin
        except Exception as e:
            print(f"Tarif çevirisi hatası ({model}): {e!r}")
    return tarif


def resim_cloudflare(tarif):
    """Cloudflare Workers AI (FLUX.1 schnell, günde ~200 ücretsiz resim). Ortam değişkenleri:
    CF_ACCOUNT_ID ve CF_API_TOKEN. Ayrı thread'de çalışır. (bayt, hata_kodu, detay) döner."""
    hesap = os.getenv("CF_ACCOUNT_ID", "").strip()
    token = os.getenv("CF_API_TOKEN", "").strip()
    if not hesap or not token:
        return None, "cf_anahtar", "CF_ACCOUNT_ID / CF_API_TOKEN yok"
    try:
        url = f"https://api.cloudflare.com/client/v4/accounts/{hesap}/ai/run/@cf/black-forest-labs/flux-1-schnell"
        payload = {"prompt": ingilizce_tarif(tarif), "steps": 6}
        req = urllib.request.Request(
            url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"}, method="POST")
        with urllib.request.urlopen(req, timeout=60) as r:
            sonuc = json.loads(r.read().decode("utf-8"))
        veri_b64 = (sonuc.get("result") or {}).get("image")
        if veri_b64:
            return base64.b64decode(veri_b64), "", ""
        return None, "cf_hata", str(sonuc.get("errors"))[:200]
    except urllib.error.HTTPError as e:
        govde = e.read().decode("utf-8", errors="ignore")
        print(f"Cloudflare resim hatası HTTP {e.code}: {govde[:300]}")
        return None, ("cf_kota" if e.code in (429, 403) else "cf_hata"), f"HTTP {e.code}"
    except Exception as e:
        print(f"Cloudflare resim hatası: {e!r}")
        return None, "cf_hata", repr(e)[:200]


def resim_ucretsiz(tarif):
    """pollinations.ai'den resim alır (ayrı thread'de çalışır). (bayt, hata_kodu, detay) döner."""
    global _ucretsiz_son
    tarif = ingilizce_tarif(tarif)
    with _ucretsiz_kilit:                      # servis anonim kullanımda sıkı sınırlı: istekleri sıraya diz
        bekle = UCRETSIZ_ARALIK - (time.time() - _ucretsiz_son)
        if bekle > 0:
            time.sleep(min(bekle, UCRETSIZ_ARALIK))
        try:
            url = (UCRETSIZ_URL + urllib.parse.quote(tarif, safe="") +
                   f"?width=1024&height=1024&nologo=true&safe=true&model=flux&seed={random.randint(1, 10**7)}")
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; TheDlaxBot)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                tur = r.headers.get("Content-Type", "")
                bayt = r.read()
            if not tur.startswith("image/") or len(bayt) < 1000:
                return None, "ucretsiz_hata", f"resim gelmedi ({tur or 'bilinmiyor'})"
            return bayt, "", ""
        except urllib.error.HTTPError as e:
            print(f"Ücretsiz resim hatası HTTP {e.code}")
            return (None, "ucretsiz_yogun", f"HTTP {e.code}") if e.code in (429, 502, 503, 504) \
                else (None, "ucretsiz_hata", f"HTTP {e.code}")
        except Exception as e:
            print(f"Ücretsiz resim hatası: {e!r}")
            return None, "ucretsiz_hata", repr(e)[:200]
        finally:
            _ucretsiz_son = time.time()


def resim_uret(tarif):
    """Sağlayıcıları sırayla dener. (resim_bayt, hata_kodu, saglayici) döner."""
    global gemini_kapali_bitis
    son = "bilinmiyor"
    if "gemini" in RESIM_SAGLAYICI and GEMINI_KEY and time.time() >= gemini_kapali_bitis:
        for model in RESIM_MODELLER:
            bayt, kod, _ = resim_model(model, tarif)
            if bayt:
                return bayt, "", "Gemini"
            if kod == "engel":
                return None, "engel", ""       # güvenlik filtresine takıldı, başka yerde denemeyelim
            if kod in ("kota", "yetki", "anahtar"):
                gemini_kapali_bitis = time.time() + GEMINI_KAPALI_SURE   # bir süre Gemini'yi hiç deneme
                son = kod
                break
            son = kod
    if "cloudflare" in RESIM_SAGLAYICI and os.getenv("CF_ACCOUNT_ID") and os.getenv("CF_API_TOKEN"):
        bayt, kod, _ = resim_cloudflare(tarif)
        if bayt:
            return bayt, "", "Cloudflare Flux"
        son = kod
    if "ucretsiz" in RESIM_SAGLAYICI:
        bayt, kod, _ = resim_ucretsiz(tarif)
        return (bayt, "", "Ücretsiz servis (Pollinations)") if bayt else (None, kod, "")
    return None, son, ""


def uzanti(bayt):
    """Resmin türüne göre dosya uzantısı."""
    if bayt[:3] == b"\xff\xd8\xff":
        return "jpg"
    if bayt[:4] == b"RIFF":
        return "webp"
    return "png"


CIZ_HATA = {
    "anahtar": "❌ Yapay zeka anahtarı bulunamadı.",
    "engel": "🚫 Bu isteği çizemem (güvenlik filtresine takıldı). Başka bir şey dene.",
    "kota": "⏳ Yapay zeka şu an çok yoğun ya da günlük kotası doldu. Biraz sonra tekrar dene.",
    "yetki": "❌ Anahtarın resim üretmeye yetkisi yok gibi görünüyor (ücretli plan gerekebilir).",
    "bos": "❌ Yapay zeka bu sefer resim üretemedi, tarifi değiştirip tekrar dene.",
    "zaman": "⏳ Çizim çok uzun sürdü, bir daha dene.",
    "ucretsiz_yogun": "⏳ Ücretsiz çizim servisi şu an yoğun, 15-30 saniye sonra tekrar dene.",
    "ucretsiz_hata": "❌ Ücretsiz çizim servisine ulaşılamadı, biraz sonra tekrar dene.",
}


# ----------------------------------------------------------------------
# Yardım satırları (/help menüsüne eklenir)
# ----------------------------------------------------------------------
YARDIM = {
    "💎 THEDLAXBOT PREMIUM (Beta)": [
        "`premiumver @kişi [gün] [kademe 1-3]` TÜM sunucularda geçerli PREMIUM ver: 1=Pro, 2=Max, 3=Ultra (gün yazmazsan kalıcı) (bot sahibi)",
        "`premiumal @kişi` PREMIUM'liği al (bot sahibi)  •  `premiumlistesi` sunucudaki PREMIUM'leri listele",
        "`premium [@kişi]` PREMIUM durumu ve avantajlar",
        f"`premiumgunluk` günlük PREMIUM bonusu (+{VIP_GUNLUK_PARA} 🪙 +{VIP_GUNLUK_XP} XP, seri bonuslu)",
        "`ciz <tarif>` yapay zekayla resim çiz (PREMIUM)  •  `ciztest` çizim hatasını göster (Sunucuyu Yönet)",
    ],
}


class PremiumVerView(discord.ui.View):
    def __init__(self, cog, owner_id, uye):
        super().__init__(timeout=180)
        self.cog, self.owner_id, self.uye = cog, owner_id, uye
        self.kademe, self.gun = 1, 30
        harita = {"Pro": ("k", 1), "Max": ("k", 2), "Ultra": ("k", 3), "7 gün": ("g", 7), "30 gün": ("g", 30),
                  "90 gün": ("g", 90), "365 gün": ("g", 365), "Kalıcı": ("g", 0)}
        for c in self.children:
            if c.label in harita:
                c._kind, c._val = harita[c.label]
        self._boya()

    def embed(self):
        k = KADEMELER[self.kademe]
        e = discord.Embed(title="💎 PREMIUM ver", color=0xFFCC00,
                          description=f"Kişi: {self.uye.mention}\nKademe: {k['emoji']} **{k['ad']}**\n"
                                      f"Süre: **{'Kalıcı' if self.gun == 0 else str(self.gun) + ' gün'}**\n\nSeçimi yapıp **✅ Ver**'e bas.")
        return e

    def _boya(self):
        for c in self.children:
            if getattr(c, "_kind", None) == "k":
                c.style = discord.ButtonStyle.success if c._val == self.kademe else discord.ButtonStyle.secondary
            elif getattr(c, "_kind", None) == "g":
                c.style = discord.ButtonStyle.success if c._val == self.gun else discord.ButtonStyle.secondary

    async def interaction_check(self, it):
        if it.user.id != self.owner_id or not await it.client.is_owner(it.user):
            await it.response.send_message("Bu panel sadece bot sahibine ait.", ephemeral=True)
            return False
        return True

    async def _sec(self, it, kind, val):
        if kind == "k":
            self.kademe = val
        else:
            self.gun = val
        self._boya()
        await it.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(label="Pro", emoji="🥉", row=0)
    async def b1(self, it, b): await self._sec(it, "k", 1)

    @discord.ui.button(label="Max", emoji="🥈", row=0)
    async def b2(self, it, b): await self._sec(it, "k", 2)

    @discord.ui.button(label="Ultra", emoji="🥇", row=0)
    async def b3(self, it, b): await self._sec(it, "k", 3)

    @discord.ui.button(label="7 gün", row=1)
    async def g7(self, it, b): await self._sec(it, "g", 7)

    @discord.ui.button(label="30 gün", row=1)
    async def g30(self, it, b): await self._sec(it, "g", 30)

    @discord.ui.button(label="90 gün", row=1)
    async def g90(self, it, b): await self._sec(it, "g", 90)

    @discord.ui.button(label="365 gün", row=1)
    async def g365(self, it, b): await self._sec(it, "g", 365)

    @discord.ui.button(label="Kalıcı", row=1)
    async def g0(self, it, b): await self._sec(it, "g", 0)

    @discord.ui.button(label="Ver", emoji="✅", style=discord.ButtonStyle.primary, row=2)
    async def ver(self, it, b):
        await it.response.defer()
        for c in self.children:
            c.disabled = True
        await it.message.edit(view=self)
        self.stop()
        await self.cog._premium_ver(it.followup.send, self.uye, self.gun, self.kademe)

    @discord.ui.button(label="İptal", emoji="✖️", style=discord.ButtonStyle.danger, row=2)
    async def iptal(self, it, b):
        for c in self.children:
            c.disabled = True
        self.stop()
        await it.response.edit_message(content="İptal edildi.", embed=None, view=self)


class V20(commands.Cog):
    def __init__(self, bot, g):
        self.bot = bot
        self.g = g
        self.gorev = None
        self.ciz_son = {}

    def cog_unload(self):
        if self.gorev is not None:
            self.gorev.cancel()

    @staticmethod
    def vip_rol(guild):
        rid = veri["sunucu"].get(str(guild.id), {}).get("rol")
        rol = guild.get_role(rid) if rid else None
        if rol is None:                           # kurulum gerekmez: adıyla bulunur
            rol = discord.utils.get(guild.roles, name=VIP_ROL_ADI)
            if rol is not None:
                veri["sunucu"].setdefault(str(guild.id), {})["rol"] = rol.id
                isaretle20()
        return rol

    @staticmethod
    async def rol_hazirla(guild):
        """PREMIUM rolü yoksa kendiliğinden açar (kurulum gerekmez). Yetki yoksa None."""
        rol = V20.vip_rol(guild)
        if rol is not None:
            return rol
        if not guild.me.guild_permissions.manage_roles:
            return None
        try:
            rol = await guild.create_role(name=VIP_ROL_ADI, colour=discord.Colour.gold(), reason="PREMIUM rolü otomatik açıldı")
        except discord.HTTPException:
            return None
        veri["sunucu"].setdefault(str(guild.id), {})["rol"] = rol.id
        isaretle20()
        return rol

    @staticmethod
    async def kisisel_sil(guild, uid):
        rid = veri["kisisel"].get(str(guild.id), {}).pop(str(uid), None)
        if rid is None:
            return
        isaretle20()
        rol = guild.get_role(rid)
        if rol is not None:
            try:
                await rol.delete(reason="PREMIUM bitti, kişisel rol silindi")
            except discord.HTTPException:
                pass

    # ================= 👑 Komutlar =================
    @commands.hybrid_command(name="premiumver", aliases=["premiumekle"], usage="@kişi [gün] [kademe 1-3]")
    @commands.is_owner()
    async def premiumver(self, ctx, uye: discord.User, gun: int = -1, kademe: int = 0):
        """(Bot sahibi) PREMIUM ver: butonlarla kademe ve süre seç (ya da gün/kademe yaz)"""
        await ctx.defer()
        if uye.bot:
            return await ctx.send("🤖 Botlara PREMIUM verilmez.")
        if gun == -1 and kademe == 0:             # parametre yok -> butonlu seçim
            v = PremiumVerView(self, ctx.author.id, uye)
            return await ctx.send(embed=v.embed(), view=v)
        await self._premium_ver(ctx.send, uye, max(gun, 0), kademe or 1)

    async def _premium_ver(self, send, uye, gun, kademe):
        ctx = type("C", (), {"send": staticmethod(send)})
        if uye.bot:
            return await ctx.send("🤖 Botlara PREMIUM verilmez.")
        if not 0 <= gun <= VIP_MAX_GUN:
            return await ctx.send(f"❌ Gün 0 (kalıcı) ile {VIP_MAX_GUN} arasında olmalı.")
        if kademe not in KADEMELER:
            return await ctx.send("❌ Kademe 1 (Pro), 2 (Max) ya da 3 (Ultra) olmalı.")
        uid = str(uye.id)
        simdi = time.time()
        onceki = veri["genel"].get(uid)
        aktif = onceki is not None and (onceki == 0 or onceki > simdi)
        if aktif and onceki == 0 and gun > 0 and veri["gk"].get(uid, 2) == kademe:
            return await ctx.send(f"ℹ️ **{uye.display_name}** zaten kalıcı PREMIUM.", allowed_mentions=NO_PING)
        if gun == 0:
            bitis = 0
        else:
            temel = onceki if (aktif and onceki and veri["gk"].get(uid, 2) == kademe) else simdi   # aynı kademeye gün eklenir
            bitis = temel + gun * 86400
        veri["genel"][uid] = bitis
        veri["gk"][uid] = kademe
        isaretle20()
        self.rol_esitle_baslat(uye.id)
        await ctx.send(f"{KADEMELER[kademe]['emoji']} {uye.mention} artık **{KADEMELER[kademe]['ad']}**, **tüm sunucularda** geçerli! "
                       f"Süre: {bitis_yaz(bitis)}", allowed_mentions=NO_PING)
        try:
            await uye.send(
                f"{KADEMELER[kademe]['emoji']} **THEDLAXBOT {KADEMELER[kademe]['ad']}** oldun, **tüm sunucularda** geçerli! "
                f"Süre: {bitis_yaz(bitis)}\n"
                "Avantajların için `td!premium` yaz. Günlük bonus: `td!premiumgunluk`, resim çizmek için: `td!ciz <tarif>`.")
        except discord.HTTPException:
            pass                                  # DM'leri kapalıysa sorun değil


    def rol_esitle_baslat(self, uid):
        """Satın alma modülündeki rol eşitlemeyi (tüm sunucularda PREMIUM rolü ver/al) başlatır."""
        for cog in self.bot.cogs.values():
            if hasattr(cog, "roller_esitle"):
                asyncio.create_task(cog.roller_esitle(int(uid)))
                return

    @commands.hybrid_command(name="premiumal", aliases=["premiumsil"], usage="@kişi")
    @commands.is_owner()
    async def premiumal(self, ctx, uye: discord.User):
        """(Bot sahibi) Birinin PREMIUM'liğini (tüm sunucularda) al"""
        await ctx.defer()
        uid = str(uye.id)
        var = veri["genel"].pop(uid, None) is not None
        for kayit in veri["vip"].values():
            var = kayit.pop(uid, None) is not None or var
        if not var:
            return await ctx.send("❌ Bu kişi PREMIUM değil.")
        veri["gk"].pop(uid, None)
        for k in veri["kademe"].values():
            k.pop(uid, None)
        isaretle20()
        for guild in list(self.bot.guilds):
            await self.kisisel_sil(guild, uye.id)
        self.rol_esitle_baslat(uye.id)
        await ctx.send(f"✅ {uye.mention} kişisinin PREMIUM'liği alındı.", allowed_mentions=NO_PING)

    @commands.hybrid_command(name="premiumlistesi", aliases=["premiumlist", "premiumlar"])
    @commands.guild_only()
    async def premiumlistesi(self, ctx):
        """Bu sunucudaki PREMIUM üyeleri listele (PREMIUM tüm sunucularda ortak)"""
        simdi = time.time()
        liste = [(u, b) for u, b in veri["genel"].items()
                 if (b == 0 or b > simdi) and ctx.guild.get_member(int(u)) is not None]
        if not liste:
            return await ctx.send("📭 Sunucuda PREMIUM yok.")
        liste.sort(key=lambda x: (x[1] == 0, x[1]))
        satirlar = [f"{kademe_ad(kademe_al(ctx.guild.id, u))} <@{u}> — {bitis_yaz(b)}" for u, b in liste[:25]]
        e = discord.Embed(title=f"👑 PREMIUM listesi ({len(liste)})", description="\n".join(satirlar),
                          color=discord.Color.gold())
        await ctx.send(embed=e, allowed_mentions=NO_PING)

    @commands.hybrid_command(name="premium", usage="[@kişi]")
    @commands.guild_only()
    async def premium(self, ctx, uye: discord.Member = None):
        """PREMIUM durumunu ve avantajları göster"""
        uye = uye or ctx.author
        _g = veri["genel"].get(str(uye.id))
        bitis = _g if _g is not None else vip_kayit(ctx.guild.id).get(str(uye.id))
        aktif = vip_mi(ctx.guild.id, uye.id)
        k = kademe_al(ctx.guild.id, uye.id)
        b = KADEMELER[k]
        e = discord.Embed(
            title=f"{b['emoji']} {uye.display_name}",
            description=f"Durum: **{kademe_ad(k)}** ✅ ({bitis_yaz(bitis)})" if aktif else "Durum: PREMIUM değil ❌",
            color=discord.Color.gold() if aktif else discord.Color.dark_grey())
        seri = veri["gunluk"].get("global", {}).get(str(uye.id))
        seri_yazi = f" (🔥 {seri['seri']} gün serisi)" if aktif and isinstance(seri, dict) and seri.get("seri", 0) > 1 else ""
        avantaj = [
            f"🎁 `premiumgunluk`: günde **{para(int(VIP_GUNLUK_PARA * b['gunluk']))} 🪙 + {int(VIP_GUNLUK_XP * b['gunluk'])} XP**{seri_yazi}",
            f"🛒 Rol marketinde **%{b['indirim'] * 100:g}** indirim",
            f"💬 Yapay zeka: günde **{b['ai'] or 'sınırsız'}** mesaj  •  🗣️🎙️ Ses (TTS+STT): günde **{b['ses'] or 'sınırsız'}**",
            f"🎨 `ciz`: günde **{b['ciz']}** resim  •  📈 XP bonusu **x{b['xp']:g}**",
        ]
        if b.get("aylik"):
            avantaj.append(f"🪙 Aylık **{para(b['aylik'])}** altın (`premiumaylik`)")
        if not aktif:
            avantaj = [f"Ücretsiz hakların: 💬 AI günde **{AI_UCRETSIZ_GUNLUK}** mesaj • 🗣️🎙️ ses günde **{SES_UCRETSIZ_GUNLUK}**"]
        e.add_field(name="Avantajlar", value="\n".join(avantaj), inline=False)
        e.add_field(name="💎 Kademeler", value=kademe_tablo(), inline=False)
        e.add_field(name="🛒 Satın al", value=f"`td!premiumsatinal` yaz, kademeni seç • Pro {fiyat_yaz(zam(100_000))} • Max {fiyat_yaz(zam(200_000))} • Ultra {fiyat_yaz(zam(500_000))} 🪙 (ay başı, tüm sunucularda geçerli)", inline=False)
        await ctx.send(embed=e, allowed_mentions=NO_PING)

    @commands.command(name="haklarim", aliases=["limitlerim", "haklar", "kota"])
    async def haklarim(self, ctx):
        """Günlük yapay zeka ve ses (TTS/STT) haklarını göster"""
        gid = ctx.guild.id if ctx.guild else 0
        ai_k, ses_k = hak_kalan(gid, ctx.author.id, "ai"), hak_kalan(gid, ctx.author.id, "ses")
        ai_l, ses_l = hak_limit(gid, ctx.author.id, "ai"), hak_limit(gid, ctx.author.id, "ses")
        yarin = (datetime.datetime.now(TR) + datetime.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        e = discord.Embed(title="🎟️ Günlük haklarım", color=discord.Color.blurple(),
                          description=(f"Kademen: **{kademe_ad(kademe_al(gid, ctx.author.id))}**" if vip_mi(gid, ctx.author.id) else "Kademen: ücretsiz"))
        e.add_field(name="💬 Yapay zeka mesajı", value="**sınırsız**" if ai_l is None else f"**{ai_k}** / {ai_l} kaldı", inline=True)
        e.add_field(name="🗣️🎙️ Ses (TTS + STT)", value="**sınırsız**" if ses_l is None else f"**{ses_k}** / {ses_l} kaldı", inline=True)
        e.add_field(name="⏰ Yenilenme", value=discord.utils.format_dt(yarin, "R"), inline=False)
        e.set_footer(text="💎 Daha fazlası için: td!premium")
        await ctx.send(embed=e, allowed_mentions=NO_PING)

    @staticmethod
    def _kisi_id(metin):
        m = _re_ai.search(r"\d{15,21}", str(metin))
        return int(m.group()) if m else None

    @commands.command(name="aiban", usage="<@kişi|id> [saat, 0=kalıcı] [sebep]")
    @commands.is_owner()
    async def aiban_komut(self, ctx, kisi: str, saat: float = 0, *, sebep: str = "Bot sahibi kararı"):
        """🔨 (Bot sahibi) Birini yapay zekadan engelle"""
        uid = self._kisi_id(kisi)
        if not uid:
            return await ctx.send("❌ Kişiyi etiketle ya da ID yaz: `td!aiban <id> [saat] [sebep]`")
        aiban_ver(uid, int(saat * 3600) if saat > 0 else 0, sebep[:200], oto=False)
        await ctx.send(f"🔨 <@{uid}> yapay zekadan **{'kalıcı olarak' if saat <= 0 else f'{saat:g} saat'}** engellendi.", allowed_mentions=NO_PING)

    @commands.command(name="aiunban", aliases=["aibankaldir"], usage="<@kişi|id>")
    @commands.is_owner()
    async def aiunban(self, ctx, kisi: str):
        """🔓 (Bot sahibi) Yapay zeka engelini kaldır (uyarı sayısı da sıfırlanır)"""
        uid = self._kisi_id(kisi)
        if not uid:
            return await ctx.send("❌ Kişiyi etiketle ya da ID yaz.")
        await ctx.send(f"🔓 <@{uid}> engeli kaldırıldı." if aiban_kaldir(uid) else "ℹ️ Bu kişi zaten engelli değil.", allowed_mentions=NO_PING)

    @commands.command(name="aibanliste", aliases=["aibanlist"])
    @commands.is_owner()
    async def aibanliste(self, ctx):
        """📋 (Bot sahibi) Yapay zekadan engellenenler"""
        satir = [f"<@{u}> — {r.get('sebep', '')} — " + (f"<t:{int(r['bitis'])}:R>" if r.get("bitis") else "kalıcı") + (" 🤖" if r.get("oto") else "")
                 for u, r in veri["aiban"].items() if aiban_bilgi(u)]
        await ctx.send("🔨 **Yapay zeka engelleri**\n" + ("\n".join(satir[:40]) if satir else "Kimse engelli değil."), allowed_mentions=NO_PING)

    @commands.command(name="parasifirla", aliases=["parasıfırla", "paradelete"], usage="<@kişi|id>")
    @commands.is_owner()
    async def parasifirla(self, ctx, kisi: str):
        """💥 (Bot sahibi) Birinin cüzdanını ve bankasını sıfırla"""
        import sys as _sys
        uid = self._kisi_id(kisi)
        if not uid:
            return await ctx.send("❌ Kişiyi etiketle ya da ID yaz: `td!parasifirla <id>`")
        v15 = _sys.modules["v15"]
        e = v15.eko_tum().get(str(uid))
        cuzdan = int(e["bakiye"]) if e else 0
        if e:
            e["bakiye"] = 0
            v15.isaretle()
        banka = 0
        v18 = _sys.modules.get("v18")
        if v18 is not None:
            b = v18.veri["banka"].get("global", {}).get(str(uid))
            if b:
                banka = int(b.get("para", 0))
                b["para"] = 0
                v18.isaretle18()
        await ctx.send(f"💥 <@{uid}> sıfırlandı. Cüzdan: **{para(cuzdan)} 🪙** • Banka: **{para(banka)} 🪙** silindi.", allowed_mentions=NO_PING)

    @commands.hybrid_command(name="premiumgunluk", aliases=["premiumdaily"])
    @commands.guild_only()
    async def premiumgunluk(self, ctx):
        """PREMIUM'lere özel günlük bonus (seri bonuslu)"""
        if not vip_mi(ctx.guild.id, ctx.author.id):
            return await ctx.send("👑 Bu komut sadece PREMIUM'ler içindir.")
        d = veri["gunluk"].setdefault("global", {})            # para global: günlük bonus ve seri de global
        simdi = time.time()
        kayit = d.get(str(ctx.author.id), 0)
        if isinstance(kayit, dict):                 # yeni biçim
            son, seri = kayit.get("son", 0), kayit.get("seri", 0)
        else:                                       # eski biçim (sadece zaman)
            son, seri = kayit, (1 if kayit else 0)
        if simdi - son < VIP_GUNLUK_SURE:
            return await ctx.send(f"⏳ PREMIUM bonusunu zaten aldın. <t:{int(son + VIP_GUNLUK_SURE)}:R> tekrar alabilirsin.")
        seri = seri + 1 if (son and simdi - son <= VIP_GUNLUK_SURE * 2) else 1
        d[str(ctx.author.id)] = {"son": simdi, "seri": seri}
        isaretle20()
        kc = KADEMELER[kademe_al(ctx.guild.id, ctx.author.id)]["gunluk"]
        carpan = 1 + VIP_SERI_BONUS * (min(seri, VIP_SERI_MAX) - 1)
        miktar = int(VIP_GUNLUK_PARA * kc * carpan)
        xp = int(VIP_GUNLUK_XP * kc * carpan)
        eko_ekle(ctx.guild.id, ctx.author.id, miktar)
        if xp:
            await xp_ekle(ctx.guild, ctx.author, xp, ctx.channel)
        seri_yazi = f"\n🔥 **{seri}. gün serisi** (+%{(carpan - 1) * 100:g} bonus)" if seri > 1 else ""
        await ctx.send(f"{KADEMELER[kademe_al(ctx.guild.id, ctx.author.id)]['emoji']} PREMIUM bonusun: "
                       f"**{para(miktar)} 🪙** ve **{xp} XP**!{seri_yazi}")

    @commands.hybrid_command(name="ciz", aliases=["çiz", "draw"], usage="<ne çizilsin>")
    @app_commands.describe(tarif="Ne çizilsin? Ne kadar ayrıntılı yazarsan o kadar güzel olur")
    @commands.guild_only()
    async def ciz(self, ctx, *, tarif: str):
        """PREMIUM'lere özel: yapay zekayla yazdığın şeyin resmini çiz"""
        if not vip_mi(ctx.guild.id, ctx.author.id):
            return await ctx.send("👑 Bu komut sadece PREMIUM'ler içindir.")
        tarif = tarif.strip()
        if len(tarif) < 3:
            return await ctx.send("❌ Ne çizeyim? Biraz daha ayrıntı yaz.")
        if len(tarif) > CIZ_MAX_HARF:
            return await ctx.send(f"❌ Tarif en fazla {CIZ_MAX_HARF} karakter olabilir.")
        simdi = time.time()
        kalan = CIZ_BEKLEME - (simdi - self.ciz_son.get(ctx.author.id, 0))
        if kalan > 0:
            return await ctx.send(f"⏳ {kalan:.0f} saniye sonra tekrar dene.")
        bugun = datetime.datetime.now(TR).strftime("%Y-%m-%d")
        kayit = veri["ciz"].setdefault(str(ctx.author.id), {"gun": bugun, "adet": 0})
        if kayit["gun"] != bugun:
            kayit["gun"], kayit["adet"] = bugun, 0
        # 💎 PREMIUM (Beta): günlük resim sınırı yok (sadece kısa bekleme süresi var)
        self.ciz_son[ctx.author.id] = simdi
        kayit["adet"] += 1
        isaretle20()
        await ctx.defer()
        durum = await ctx.send("🎨 Çiziyorum... (10-40 saniye sürebilir)")
        try:
            PREMIUM_ISTEK.set(True)                      # PREMIUM çizimi özel anahtarla (varsa)
            bayt, hata, saglayici = await asyncio.wait_for(asyncio.to_thread(resim_uret, tarif), CIZ_ZAMAN_ASIMI)
        except asyncio.TimeoutError:
            bayt, hata, saglayici = None, "zaman", ""
        except Exception as e:
            print(f"ciz hatası: {e!r}")
            bayt, hata, saglayici = None, type(e).__name__, ""
        if not bayt:
            kayit["adet"] = max(0, kayit["adet"] - 1)      # başarısız denemeler hakkından düşmez
            self.ciz_son.pop(ctx.author.id, None)
            isaretle20()
            yazi = CIZ_HATA.get(hata, f"❌ Resim çizilemedi ({hata}). Sebebini görmek için yetkili `td!ciztest` yazabilir.")
            try:
                return await durum.edit(content=yazi)
            except discord.HTTPException:
                return await ctx.send(yazi)
        await ctx.send(
            f"🎨 **{tarif[:200]}**\n_{saglayici} ile çizildi • PREMIUM: sınırsız çizim_",
            file=discord.File(io.BytesIO(bayt), filename=f"resim.{uzanti(bayt)}"),
            allowed_mentions=NO_PING)
        try:
            await durum.delete()
        except discord.HTTPException:
            pass

    @commands.hybrid_command(name="ciztest")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def ciztest(self, ctx):
        """Resim çizme modellerini dene ve tam hatayı göster (yetkili)"""
        await ctx.send(f"🔎 {len(RESIM_MODELLER)} Gemini modeli ve ücretsiz servis deneniyor, 1-2 dakika sürebilir...")
        satirlar = []
        for model in RESIM_MODELLER:
            t0 = time.perf_counter()
            try:
                bayt, kod, detay = await asyncio.wait_for(
                    asyncio.to_thread(resim_model, model, "kırmızı bir elma"), 60)
            except asyncio.TimeoutError:
                bayt, kod, detay = None, "zaman", "60 saniyede cevap gelmedi"
            sn = time.perf_counter() - t0
            satirlar.append(f"✅ `{model}` çizdi ({sn:.1f} sn)" if bayt else f"❌ `{model}`: {kod} — {detay[:180]}")
        t0 = time.perf_counter()
        try:
            bayt, kod, detay = await asyncio.wait_for(asyncio.to_thread(resim_ucretsiz, "kırmızı bir elma"), 90)
        except asyncio.TimeoutError:
            bayt, kod, detay = None, "zaman", "90 saniyede cevap gelmedi"
        sn = time.perf_counter() - t0
        satirlar.append(f"✅ ücretsiz servis çizdi ({sn:.1f} sn)" if bayt else f"❌ ücretsiz servis: {kod} — {detay[:150]}")
        kapali = max(0, int(gemini_kapali_bitis - time.time()))
        if kapali:
            satirlar.append(f"ℹ️ Gemini kota hatası yüzünden {kapali // 60} dk daha atlanacak.")
        await ctx.send("🎨 **Çizim testi**\n" + "\n".join(satirlar))

    # ================= ⏱️ Olaylar ve döngü =================
    @commands.Cog.listener()
    async def on_member_join(self, uye):
        """Sunucudan çıkıp geri giren PREMIUM'in rolünü geri ver"""
        if uye.bot or not vip_mi(uye.guild.id, uye.id):
            return
        rol = self.vip_rol(uye.guild)
        if rol is not None and rol < uye.guild.me.top_role:
            try:
                await uye.add_roles(rol, reason="PREMIUM rolü geri verildi")
            except discord.HTTPException:
                pass

    async def sure_kontrol(self):
        simdi = time.time()
        for gid, kayit in list(veri["vip"].items()):
            guild = self.bot.get_guild(int(gid))
            if guild is None:
                continue                          # sunucu şu an erişilemiyor, sonra tekrar dener
            uyarilar = veri["uyari"].setdefault(gid, {})
            for uid, bitis in list(kayit.items()):
                if not bitis:
                    continue
                uye = guild.get_member(int(uid))
                if bitis > simdi:
                    # bitmeye 1 gün kala bir kere DM ile haber ver
                    if bitis - simdi <= VIP_UYARI_SURE and uyarilar.get(uid) != bitis and uye is not None:
                        uyarilar[uid] = bitis
                        isaretle20()
                        try:
                            await uye.send(f"👑 **{guild.name}** sunucusundaki PREMIUM süren {bitis_yaz(bitis)} bitecek.")
                        except discord.HTTPException:
                            pass
                    continue
                rol = self.vip_rol(guild)
                if rol is not None and uye is not None and rol in uye.roles:
                    try:
                        await uye.remove_roles(rol, reason="PREMIUM süresi doldu")
                    except discord.HTTPException:
                        pass
                await self.kisisel_sil(guild, uid)
                kayit.pop(uid, None)
                uyarilar.pop(uid, None)
                veri["kademe"].get(gid, {}).pop(uid, None)
                isaretle20()

    async def dongu(self):
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            try:
                await self.sure_kontrol()
                if kirli:
                    kaydet()
            except Exception as e:
                print(f"v20 arka plan hatası: {e!r}")
            await asyncio.sleep(60)


# ----------------------------------------------------------------------
# Yükleme (main.py setup_hook içinden çağrılır)
# ----------------------------------------------------------------------
async def kur(bot, g):
    global GEMINI_KEY, GEMINI_PREMIUM_KEY, METIN_MODELLER
    GEMINI_KEY = g.get("GEMINI_KEY")      # main.py'deki mevcut anahtar; API koduna dokunulmaz
    GEMINI_PREMIUM_KEY = g.get("GEMINI_PREMIUM_KEY") or None
    METIN_MODELLER = list(g.get("AI_MODELLER") or METIN_MODELLER)
    yukle()
    vip_global_tasi()
    cog = V20(bot, g)
    await bot.add_cog(cog)
    cog.gorev = asyncio.create_task(cog.dongu())
    atexit.register(lambda: kaydet() if kirli else None)
    g["EK_KATEGORILER"].update(YARDIM)
    print(f"v20 yüklendi: PREMIUM + ciz komutları hazır (anahtar {'var' if GEMINI_KEY else 'YOK'}).")
