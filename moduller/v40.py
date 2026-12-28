# -*- coding: utf-8 -*-
"""
THEDLAX BOT v40 - Web sitesi köprüsü

Web sitesi (site.py) botun içinde DEĞİL, ayrı bir yerde (kendi hosting'i / domaini) çalışır.
Bu modül botu o siteye bağlar: bot siteye kendisi bağlanır (dışarıdan bota erişim gerekmez, bot evde de çalışabilir),
site de panel için bu bağlantıdan bota soru sorar ("bu sunucunun ayarları ne?", "şunu kaydet").

Gerekli ortam değişkenleri (BOTUN çalıştığı yerde):
  PANEL_SITE_URL    sitenin adresi, örn. https://panel.ornek.com
  PANEL_ANAHTARI    uzun rastgele bir şifre (aynısı site.py tarafında da olmalı)
İkisi de yoksa köprü kapalı kalır ve bot normal çalışır.

Güvenlik: Site yalnızca anahtarı bilen biri olarak bağlanabilir. Her işlemde yetki bot tarafında CANLI kontrol edilir
(kişi sunucuda mı, Sunucuyu Yönet / Yönetici yetkisi var mı). Rol/kanal seçimleri ve tüm değerler bot tarafında doğrulanır.
"""
import os
import sys
import json
import time
import hmac
import secrets
import asyncio
import datetime
from collections import deque

import discord

G = {}
ZAMANLAR = {}        # uid -> deque(istek zamanları)
TEST_ZAMAN = {}      # (uid, gid) -> son test mesajı zamanı
SITE = ""
ANAHTAR = ""


def v15():
    return sys.modules["v15"]


def v38():
    return sys.modules["v38"]


def hg_metni(metin, uye):
    return (metin.replace("{uye}", uye.mention).replace("{isim}", uye.display_name)
            .replace("{sunucu}", uye.guild.name).replace("{sayi}", str(uye.guild.member_count)))[:1900]


def say(v, alt, ust, varsayilan):
    try:
        return max(alt, min(ust, int(v)))
    except (TypeError, ValueError):
        return varsayilan


def kanal_id(g, ham):
    if not str(ham or "").isdigit():
        return None
    c = g.get_channel(int(ham))
    return c.id if isinstance(c, discord.TextChannel) else None


def rol_id(g, ham):
    if not str(ham or "").isdigit():
        return None
    r = g.get_role(int(ham))
    if r is None or r.is_default() or r.managed or r >= g.me.top_role or v15().riskli_rol(r):
        return None
    return r.id


def kanal_listesi(g):
    return [[c.id, "#" + c.name] for c in sorted(g.text_channels, key=lambda c: c.position)[:300]]


def rol_listesi(g):
    sonuc = []
    for r in sorted(g.roles, key=lambda r: -r.position):
        if r.is_default() or r.managed or r >= g.me.top_role or v15().riskli_rol(r):
            continue
        sonuc.append([r.id, "@" + r.name])
        if len(sonuc) >= 250:
            break
    return sonuc


async def yetkili_uye(bot, uid, gid):
    """Canlı yetki kontrolü: sunucuda bot var mı, bu kişi Sunucuyu Yönet / Yönetici mi."""
    g = bot.get_guild(gid)
    if g is None:
        return None, None
    m = g.get_member(uid)
    if m is None:
        try:
            m = await g.fetch_member(uid)
        except discord.HTTPException:
            return None, None
    p = m.guild_permissions
    if not (p.administrator or p.manage_guild or m.id == g.owner_id):
        return None, None
    return g, m


def hiz_asimi(uid, limit=30):
    d = ZAMANLAR.setdefault(uid, deque(maxlen=limit))
    simdi = time.time()
    if len(d) >= limit and simdi - d[0] < 60:
        return True
    d.append(simdi)
    return False


# ----------------------------------------------------------------------
# Panel verisi
# ----------------------------------------------------------------------
def anlik_gorunum(g):
    a, s, u = v38().ayar(g.id), v15().sa(g.id), v15().sunucu_ayar(g.id)
    return {
        "g": {"id": g.id, "ad": g.name, "ikon": g.icon.url if g.icon else None, "uye": g.member_count or 0,
              "bot_ad": g.me.display_name},
        "kanallar": kanal_listesi(g),
        "roller": rol_listesi(g),
        "a": {
            "dil": a["dil"], "log": u.get("log"),
            "hg": dict(s["hosgeldin"]), "otorol": s["otorol"],
            "guv": {k: bool(u["guvenlik"].get(k)) for k in ("kufur", "spam", "davet", "link")},
            "ekstra": list(u.get("kufur_ekstra", [])),
            "yh": dict(a["yeni_hesap"]), "lk": {"acik": a["link"]["acik"], "alanlar": list(a["link"]["alanlar"])},
            "alt": dict(a["alt"]), "sv": {k: s["seviye"][k] for k in ("acik", "mod", "kanal", "carpan")},
            "sz": dict(a["sezon"]), "kurallar": [dict(k) for k in a["kurallar"]],
        },
    }


async def kaydet(bot, uid, g, uye, bolum, v):
    gid = g.id
    a, s, u = v38().ayar(gid), v15().sa(gid), v15().sunucu_ayar(gid)
    sonuc, donus = "ok", bolum

    if bolum == "genel":
        if v.get("dil") in ("tr", "az", "en"):
            a["dil"] = v["dil"]
        u["log"] = kanal_id(g, v.get("log"))
        v15().veri_kaydet()
        v38().ayar_kaydet(gid)
    elif bolum == "karsilama":
        h = s["hosgeldin"]
        h["kanal"] = kanal_id(g, v.get("hg_kanal"))
        mesaj = str(v.get("hg_mesaj", "")).strip()[:1000]
        if mesaj:
            h["mesaj"] = mesaj
        h["ayril"] = "hg_ayril" in v
        s["otorol"] = rol_id(g, v.get("otorol"))
        v15().isaretle()
    elif bolum == "hg_test":
        h = s["hosgeldin"]
        kanal = g.get_channel(h["kanal"]) if h["kanal"] else None
        if kanal is None:
            sonuc = "kanalyok"
        elif time.time() - TEST_ZAMAN.get((uid, gid), 0) < 15:
            sonuc = "sinir"
        else:
            TEST_ZAMAN[(uid, gid)] = time.time()
            try:
                await kanal.send("🧪 **Test:** " + hg_metni(h["mesaj"], uye), allowed_mentions=discord.AllowedMentions.none())
                sonuc = "test"
            except discord.HTTPException:
                sonuc = "hata"
        return {"sonuc": sonuc, "donus": "karsilama"}
    elif bolum == "koruma":
        gv = u["guvenlik"]
        for k in ("kufur", "spam", "davet", "link"):
            gv[k] = k in v
        ekstra = []
        for satir in str(v.get("kufur_ekstra", "")).splitlines()[:100]:
            w = satir.strip().lower()[:30]
            if w and w not in ekstra:
                ekstra.append(w)
        u["kufur_ekstra"] = ekstra
        v15().veri_kaydet()
        eylem = v.get("yh_eylem")
        a["yeni_hesap"].update(acik="yh_acik" in v, gun=say(v.get("yh_gun"), 1, 365, 7),
                               eylem=eylem if eylem in ("uyar", "timeout", "kick") else "uyar")
        alanlar = []
        for satir in str(v.get("lk_alanlar", "")).splitlines()[:100]:
            d = v38().alan_temizle(satir)
            if d and d not in alanlar:
                alanlar.append(d)
        a["link"].update(acik="lk_acik" in v, alanlar=alanlar)
        a["alt"].update(acik="alt_acik" in v, kanal=kanal_id(g, v.get("alt_kanal")), esik=say(v.get("alt_esik"), 1, 6, 3))
        v38().ayar_kaydet(gid)
    elif bolum == "seviye":
        sv = s["seviye"]
        sv["acik"] = "sv_acik" in v
        sv["mod"] = v.get("sv_mod") if v.get("sv_mod") in ("kanal", "dm", "kapali") else "kanal"
        sv["kanal"] = kanal_id(g, v.get("sv_kanal"))
        try:
            sv["carpan"] = max(0.1, min(5.0, float(v.get("sv_carpan", 1))))
        except ValueError:
            sonuc = "hata"
        v15().isaretle()
    elif bolum == "sezon":
        sz = a["sezon"]
        yeni_acik = "sz_acik" in v
        if yeni_acik and not sz["acik"]:
            v38().depo.yaz(f"sezon:{gid}", {"ay": datetime.datetime.now(v38().TZ).strftime("%Y-%m"),
                                            "snap": {k: int(x[0]) for k, x in v15().veri["xp"].get(str(gid), {}).items()}})
        sz.update(acik=yeni_acik, odul=[say(v.get("sz1"), 0, 10_000_000, 0), say(v.get("sz2"), 0, 10_000_000, 0),
                                        say(v.get("sz3"), 0, 10_000_000, 0)],
                  rol=rol_id(g, v.get("sz_rol")), kanal=kanal_id(g, v.get("sz_kanal")))
        v38().ayar_kaydet(gid)
    elif bolum == "kural_sil":
        donus = "kurallar"
        try:
            a["kurallar"].pop(int(v.get("no")))
            v38().ayar_kaydet(gid)
            sonuc = "kural"
        except (ValueError, TypeError, IndexError):
            sonuc = "hata"
    elif bolum == "kural_ekle":
        donus = "kurallar"
        tetik, eylem = v.get("tetik"), v.get("eylem")
        if len(a["kurallar"]) >= 10:
            sonuc = "limit"
        elif tetik not in ("uyari", "kufur", "link") or eylem not in ("uyar", "timeout", "kick", "ban"):
            sonuc = "hata"
        else:
            a["kurallar"].append({"id": secrets.token_hex(3), "tetik": tetik, "adet": say(v.get("adet"), 1, 50, 3),
                                  "pencere": say(v.get("pencere"), 1, 1440, 10), "eylem": eylem,
                                  "sure": say(v.get("sure"), 1, 40320, 60)})
            v38().ayar_kaydet(gid)
            sonuc = "kural"
    else:
        sonuc = "hata"

    if sonuc in ("ok", "kural"):
        try:
            await v15().log(g, "🖥️ Web panelinden ayar değişti", f"{uye.mention} (`{uye}`) • bölüm: **{bolum}**", discord.Color.blurple())
        except Exception:
            pass
    return {"sonuc": sonuc, "donus": donus}


# ----------------------------------------------------------------------
# Köprü: gelen isteği işle
# ----------------------------------------------------------------------
async def isle(bot, istek):
    islem, a = istek.get("islem"), istek.get("arg") or {}
    if islem == "ping":
        return {"pong": True}
    if islem == "istatistik":
        return {"sunucu": len(bot.guilds), "uye": sum((x.member_count or 0) for x in bot.guilds),
                "ad": bot.user.name if bot.user else "Bot",
                "avatar": str(bot.user.display_avatar.url) if bot.user else "", "app_id": str(bot.application_id or "")}
    if islem == "botlu":
        ids = [str(x) for x in (a.get("ids") or [])][:300]
        return {"botlu": [i for i in ids if i.isdigit() and bot.get_guild(int(i)) is not None]}
    if islem in ("panel_ac", "kaydet"):
        try:
            uid, gid = int(a["uid"]), int(a["gid"])
        except (KeyError, TypeError, ValueError):
            return {"hata": "gecersiz"}
        if hiz_asimi(uid):
            return {"hata": "sinir"}
        g, uye = await yetkili_uye(bot, uid, gid)
        if g is None:
            return {"hata": "yetki"}
        if islem == "panel_ac":
            return anlik_gorunum(g)
        form = a.get("form")
        if not isinstance(form, dict) or len(form) > 80:
            return {"hata": "gecersiz"}
        form = {str(k)[:40]: str(x)[:6000] for k, x in form.items()}
        return await kaydet(bot, uid, g, uye, str(a.get("bolum", "")), form)
    return {"hata": "bilinmeyen"}


async def cevapla(bot, ws, ham):
    try:
        istek = json.loads(ham)
        i = istek.get("id")
        try:
            veri = await asyncio.wait_for(isle(bot, istek), 20)
            yanit = {"id": i, "ok": True, "veri": veri}
        except Exception as ex:
            print(f"v40 köprü işlem hatası: {type(ex).__name__}: {ex}")
            yanit = {"id": i, "ok": False}
        await ws.send_str(json.dumps(yanit, ensure_ascii=False))
    except Exception as ex:
        print(f"v40 köprü cevap hatası: {type(ex).__name__}")


async def baglan_dongusu(bot):
    from aiohttp import ClientSession, WSMsgType
    await bot.wait_until_ready()
    url = SITE.replace("https://", "wss://").replace("http://", "ws://").rstrip("/") + "/bot-ws"
    bekle, ilk = 3, True
    while True:
        try:
            async with ClientSession() as s:
                async with s.ws_connect(url, headers={"Authorization": "Bearer " + ANAHTAR}, heartbeat=30,
                                        max_msg_size=2 ** 20) as ws:
                    print("v40: web sitesine bağlandı.")
                    bekle, ilk = 3, False
                    async for m in ws:
                        if m.type == WSMsgType.TEXT:
                            gorev = asyncio.ensure_future(cevapla(bot, ws, m.data))
                            G["gorevler"].add(gorev)
                            gorev.add_done_callback(G["gorevler"].discard)
                        elif m.type in (WSMsgType.CLOSED, WSMsgType.ERROR):
                            break
        except asyncio.CancelledError:
            raise
        except Exception as ex:
            if ilk:
                print(f"v40: siteye bağlanılamadı ({type(ex).__name__}), tekrar denenecek.")
        await asyncio.sleep(bekle)
        bekle = min(bekle * 2, 60)


async def kur(bot, g):
    global SITE, ANAHTAR
    SITE = os.getenv("PANEL_SITE_URL", "").strip()
    ANAHTAR = os.getenv("PANEL_ANAHTARI", "").strip()
    if not (SITE and len(ANAHTAR) >= 16):
        print("v40 web köprüsü kapalı: PANEL_SITE_URL ve PANEL_ANAHTARI (en az 16 karakter) ayarlanmamış.")
        return
    G["gorevler"] = set()
    gorev = asyncio.ensure_future(baglan_dongusu(bot))
    g["arkaplan_gorevleri"].add(gorev)
    gorev.add_done_callback(g["arkaplan_gorevleri"].discard)
