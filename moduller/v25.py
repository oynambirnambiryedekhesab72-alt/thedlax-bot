# -*- coding: utf-8 -*-
"""
THEDLAX BOT v2.5 - Sağlam zemin modülü

  1) Otomatik yedek : veri*.json dosyaları belli aralıkla yedek kanalına ZIP olarak atılır.
                      Dosyalar silinirse bot açılışta kanaldan kendisi geri yükler.
  2) Hata bildirimi : komut / olay / arka plan hatası olunca kısa rapor atar (hata kanalı ya da sahibe DM).
  3) Yönetici paneli: td!panel  (butonlar + açma/kapama menüsü)
  4) Kartlar        : td!bakiyekart  td!topkart  (GIF)
  5) Görev/başarım  : td!gorevler  td!basarimlar
  6) Bot durumu     : td!durum ekle / liste / sil / sabit / sure / mod / temizle

Ortam değişkenleri (dosyalar silinse bile ayarın kaybolmaması için önerilir):
  YEDEK_KANAL = yedek kanalı ID      HATA_KANAL = hata kanalı ID
"""
import io
import os
import re
import sys
import copy
import json
import glob
import time
import zipfile
import hashlib
import random
import asyncio
import datetime
import traceback
from datetime import timedelta, timezone
from typing import Optional

import discord
from discord.ext import commands

from v15 import eko, eko_ekle, para, xp_ekle, xp_kayit, seviye_hesapla, siralama_listesi, NO_PING

try:
    from PIL import Image, ImageDraw, ImageFont
    PIL_VAR = True
except Exception:
    PIL_VAR = False

DOSYA = "veri_v25.json"
TR = timezone(timedelta(hours=3))

YEDEK_KLASOR = "yedekler"            # geri yüklemeden önce eski veri buraya da kopyalanır
YEDEK_SAKLA = 50                     # kanalda en fazla kaç yedek kalsın (eskiler silinir)
YEDEK_VARSAYILAN_SAAT = 6            # varsayılan yedek aralığı
YEDEK_ZORUNLU_SAAT = 24              # veri değişmese de en az bu kadar saatte bir yedek at
YEDEK_MAX_BOYUT = 60 * 1024 * 1024   # geri yüklenecek zip içinde en fazla toplam boyut
YEDEK_ZIP_SINIR = 30 * 1024 * 1024   # indirilecek zip en fazla bu kadar olabilir
ERR_ARALIK = 60                      # aynı hata en az kaç saniyede bir bildirilir
ERR_DAKIKA_MAX = 8                   # dakikada en fazla kaç rapor

# Başlangıçta ana dosya (main) global sözlüğü kur() ile buraya gelir
G = {}

veri = {"ayar": {}, "sunucu": {}, "gorev": {}, "toplam": {}, "basarim": {}, "durum": {}}
kirli = False


def isaretle25():
    global kirli
    kirli = True


def yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            v = json.load(f)
    except FileNotFoundError:
        return
    except Exception as e:
        print(f"v25 verisi okunamadı: {e!r}")
        return
    for k in veri:
        if isinstance(v.get(k), dict):
            veri[k] = v[k]


def kaydet():
    global kirli
    gecici = DOSYA + ".tmp"
    try:
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        kirli = False
    except Exception as e:
        print(f"v25 verisi kaydedilemedi: {e!r}")


def ayar():
    a = veri["ayar"]
    a.setdefault("yedek_kanal", None)
    a.setdefault("hata_kanal", None)
    a.setdefault("yedek_saat", YEDEK_VARSAYILAN_SAAT)
    a.setdefault("son_yedek", 0)
    a.setdefault("son_hash", "")
    return a


def yedek_kanal_id():
    return ayar().get("yedek_kanal") or _env_id("YEDEK_KANAL")


def hata_kanal_id():
    return ayar().get("hata_kanal") or _env_id("HATA_KANAL")


def _env_id(ad):
    try:
        return int(os.getenv(ad, "").strip()) or None
    except ValueError:
        return None


def bugun():
    return datetime.datetime.now(TR).strftime("%Y-%m-%d")


async def yetkili_mi(ctx, izin="manage_guild"):
    """Sunucuda ilgili izne sahip ya da bot sahibi."""
    try:
        if await ctx.bot.is_owner(ctx.author):
            return True
    except Exception:
        pass
    p = getattr(ctx.author, "guild_permissions", None)
    return bool(p and (p.administrator or getattr(p, izin, False)))


# ======================================================================
# 1) YEDEK
# ======================================================================
def _modul(ad):
    return sys.modules.get(ad)


def _kayit_tablosu():
    """(ad, kaydet_fonksiyonu, yukle_fonksiyonu, nesne, tam_temizle) listesi."""
    t = []
    m = _modul("v15")
    if m is not None:
        t.append(("v14 ayarlar", m.veri_kaydet, m.veri_yukle, m.ayar, True))
        t.append(("v15 ekonomi/xp", m.veri15_kaydet, m.veri15_yukle, m.veri, False))
    for ad, etiket in (("v151", "v151"), ("v18", "v18"), ("v20", "v20 premium"), ("v20_ai", "yapay zeka"),
                       ("v22", "v22 oyun/doğum günü"), ("v24", "v24 kayıt"), ("v25", "v25 görev")):
        m = _modul(ad)
        if m is None:
            continue
        kay = getattr(m, "kaydet", None) or getattr(m, "veri_kaydet", None)
        yuk = getattr(m, "yukle", None) or getattr(m, "veri_yukle", None)
        if kay and yuk:
            t.append((etiket, kay, yuk, m.veri, False))
    return t


def tumunu_kaydet():
    """Bellekteki her şeyi diske yazar (yedekten hemen önce)."""
    fn = G.get("veri_kaydet")
    if fn:
        try:
            fn()
        except Exception as e:
            print(f"ana veri kaydedilemedi: {e!r}")
    for ad, kay, _, _, _ in _kayit_tablosu():
        try:
            kay()
        except Exception as e:
            print(f"{ad} kaydedilemedi: {e!r}")


def veri_dosyalari():
    return sorted(p for p in glob.glob("veri*.json") if not p.endswith(".tmp"))


def _hash_icerik(yol, b):
    """Hash için veri_v25.json'daki 'ayar' bölümü (son yedek zamanı gibi) sayılmaz."""
    if os.path.basename(yol) == DOSYA:
        try:
            d = json.loads(b.decode("utf-8"))
            d.pop("ayar", None)
            return json.dumps(d, sort_keys=True, ensure_ascii=False).encode("utf-8")
        except Exception:
            return b
    return b


def yedek_olustur():
    """ZIP (bytes), dosya adı, içerik hash'i döner. Önce tumunu_kaydet() çağrılmış olmalı."""
    dosyalar = veri_dosyalari()
    h = hashlib.sha256()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in dosyalar:
            with open(p, "rb") as f:
                b = f.read()
            h.update(p.encode() + _hash_icerik(p, b))
            z.writestr(os.path.basename(p), b)
        z.writestr("yedek_bilgi.json", json.dumps({
            "zaman": int(time.time()), "surum": G.get("SURUM", "?"), "dosyalar": dosyalar,
        }, ensure_ascii=False))
    ad = "yedek-" + datetime.datetime.now(TR).strftime("%Y%m%d-%H%M") + ".zip"
    return buf.getvalue(), ad, h.hexdigest()


async def kanal_getir(bot, kid):
    if not kid:
        return None
    k = bot.get_channel(kid)
    if k is None:
        try:
            k = await bot.fetch_channel(kid)
        except Exception:
            return None
    return k


async def yedek_at(bot, sebep="otomatik", zorla=True):
    """Yedeği kanala yollar. (basarili, mesaj) döner."""
    kanal = await kanal_getir(bot, yedek_kanal_id())
    if kanal is None:
        return False, "Yedek kanalı ayarlı değil ya da erişemiyorum. `td!yedekkanal #kanal` yaz."
    try:
        tumunu_kaydet()                                        # bellek sözlüklerine event loop'ta dokun
        veri_zip, ad, h = await asyncio.to_thread(yedek_olustur)
    except Exception as e:
        await hata_raporla(bot, e, "yedek oluşturma")
        return False, f"Yedek oluşturulamadı: `{type(e).__name__}`"
    a = ayar()
    if not zorla and h == a.get("son_hash") and time.time() - a.get("son_yedek", 0) < YEDEK_ZORUNLU_SAAT * 3600:
        return True, "Veri değişmemiş, yedek atlandı."
    limit = getattr(getattr(kanal, "guild", None), "filesize_limit", 10 * 1024 * 1024)
    if len(veri_zip) > limit - 1024:
        return False, f"Yedek {len(veri_zip) // 1024} KB, kanal sınırı {limit // 1024} KB. Yedek atılamadı."
    try:
        n = len(veri_dosyalari())
        await kanal.send(
            f"💾 **Yedek** ({sebep}) • {n} dosya • {len(veri_zip) // 1024} KB • <t:{int(time.time())}:f>",
            file=discord.File(io.BytesIO(veri_zip), filename=ad), allowed_mentions=NO_PING)
    except discord.HTTPException as e:
        return False, f"Kanala gönderemedim: `{e}`"
    a["son_yedek"] = time.time()
    a["son_hash"] = h
    isaretle25()
    kaydet()
    asyncio.create_task(eski_yedekleri_sil(bot, kanal))
    return True, f"Yedek atıldı ({len(veri_zip) // 1024} KB)."


async def eski_yedekleri_sil(bot, kanal):
    try:
        yedekler = [m async for m in kanal.history(limit=300)
                    if m.author.id == bot.user.id and any(a.filename.startswith("yedek-") for a in m.attachments)]
        for m in yedekler[YEDEK_SAKLA:]:
            try:
                await m.delete()
            except discord.HTTPException:
                pass
    except Exception:
        pass


async def son_yedek_mesaji(bot, kanal, mesaj_id=None):
    if mesaj_id:
        try:
            m = await kanal.fetch_message(mesaj_id)
            if any(a.filename.endswith(".zip") for a in m.attachments):
                return m
        except Exception:
            return None
        return None
    async for m in kanal.history(limit=200):
        if m.author.id == bot.user.id and any(a.filename.startswith("yedek-") for a in m.attachments):
            return m
    return None


def zip_dogrula(veri_zip):
    """Zip güvenli ve içindeki veri*.json dosyaları geçerli mi? {ad: bytes} döner, değilse hata fırlatır."""
    try:
        z = zipfile.ZipFile(io.BytesIO(veri_zip))
    except zipfile.BadZipFile:
        raise ValueError("Bu bir ZIP dosyası değil.")
    dosyalar = {}
    toplam = 0
    for bilgi in z.infolist():
        ad = os.path.basename(bilgi.filename)
        if not re.fullmatch(r"veri[\w\-]*\.json", ad):
            continue
        toplam += bilgi.file_size
        if toplam > YEDEK_MAX_BOYUT:
            raise ValueError("Zip içeriği çok büyük.")
        b = z.read(bilgi)
        try:
            d = json.loads(b.decode("utf-8"))
        except Exception:
            raise ValueError(f"`{ad}` bozuk, JSON okunamadı.")
        if not isinstance(d, dict):
            raise ValueError(f"`{ad}` beklenen biçimde değil.")
        dosyalar[ad] = b
    if not dosyalar:
        raise ValueError("Zip içinde veri dosyası yok.")
    return dosyalar


def geri_yukle(dosyalar):
    """Dosyaları diske yazar ve bellekteki verileri yeniler. Eski veriyi yedekler/ klasörüne kopyalar."""
    os.makedirs(YEDEK_KLASOR, exist_ok=True)
    onceki = veri_dosyalari()
    if onceki:
        yol = os.path.join(YEDEK_KLASOR, "onceki-" + datetime.datetime.now(TR).strftime("%Y%m%d-%H%M%S") + ".zip")
        with zipfile.ZipFile(yol, "w", zipfile.ZIP_DEFLATED) as z:
            for p in onceki:
                z.write(p, os.path.basename(p))
    for ad, b in dosyalar.items():
        gecici = ad + ".tmp"
        with open(gecici, "wb") as f:
            f.write(b)
        os.replace(gecici, ad)
    # Bellekteki verileri sıfırla ve diskten oku (her modül kendi yukle() fonksiyonuyla)
    for ad, _, yuk, nesne, tam in _kayit_tablosu():
        if tam:
            nesne.clear()
        else:
            for k in list(nesne.keys()):
                if isinstance(nesne[k], (dict, list)):
                    nesne[k] = type(nesne[k])()
        try:
            yuk()
        except Exception as e:
            print(f"{ad} yenilenemedi: {e!r}")
    # main veri.json: AFK ve uyarılar
    try:
        v = json.loads(dosyalar["veri.json"].decode("utf-8")) if "veri.json" in dosyalar else None
    except Exception:
        v = None
    if v is not None:
        afk, uy = G.get("afk_users"), G.get("uyarilar")
        if afk is not None:
            afk.clear()
            for uid, d in v.get("afk", {}).items():
                afk[int(uid)] = d
        if uy is not None:
            uy.clear()
            for gid, kisiler in v.get("uyarilar", {}).items():
                uy[int(gid)] = {int(u): [tuple(x) for x in liste] for u, liste in kisiler.items()}
        hat = G.get("hatirlatmalar")
        baslat = G.get("hatirlatma_baslat")
        if hat is not None and baslat is not None:
            var = {(h.get("kanal"), h.get("kullanici"), h.get("zaman"), h.get("mesaj")) for h in hat}
            for h in v.get("hatirlatmalar", []):
                if (h.get("kanal"), h.get("kullanici"), h.get("zaman"), h.get("mesaj")) not in var:
                    hat.append(h)
                    baslat(h)
    return sorted(dosyalar)


async def yedekten_geri_yukle(bot, mesaj):
    """Yedek mesajındaki zip'i indirir, doğrular, geri yükler."""
    ek = next((a for a in mesaj.attachments if a.filename.endswith(".zip")), None)
    if ek is None:
        raise ValueError("Mesajda zip yok.")
    if ek.size > YEDEK_ZIP_SINIR:
        raise ValueError("Zip çok büyük.")
    veri_zip = await ek.read()
    dosyalar = zip_dogrula(veri_zip)
    return geri_yukle(dosyalar)


class OnayView(discord.ui.View):
    def __init__(self, yazar_id, islem, metin):
        super().__init__(timeout=60)
        self.yazar_id = yazar_id
        self.islem = islem
        self.metin = metin

    async def interaction_check(self, interaction):
        if interaction.user.id != self.yazar_id:
            await interaction.response.send_message("Bu butonlar senin için değil.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Evet, geri yükle", emoji="♻️", style=discord.ButtonStyle.danger)
    async def evet(self, interaction, button):
        await interaction.response.edit_message(content="⏳ Geri yükleniyor...", view=None)
        try:
            adlar = await self.islem()
            await interaction.edit_original_response(
                content=f"✅ **Geri yüklendi** ({len(adlar)} dosya): " + ", ".join(f"`{a}`" for a in adlar)
                        + "\nEski veri `yedekler/` klasörüne de kopyalandı.")
        except Exception as e:
            await interaction.edit_original_response(content=f"❌ Geri yüklenemedi: {e}")
        self.stop()

    @discord.ui.button(label="Vazgeç", style=discord.ButtonStyle.secondary)
    async def hayir(self, interaction, button):
        await interaction.response.edit_message(content="İptal edildi.", view=None)
        self.stop()


# ======================================================================
# 2) HATA BİLDİRİMİ
# ======================================================================
_son_hata = {}
_hata_zamanlari = []


def temizle(metin):
    """Raporda token / anahtar gibi sırları gizler."""
    metin = str(metin)
    for ad in ("DISCORD_TOKEN", "GEMINI_KEY", "GEMINI_PREMIUM_KEY", "YT_PROXY", "YT_COOKIES"):
        deger = os.getenv(ad, "").strip()
        if len(deger) >= 6:
            metin = metin.replace(deger, f"<{ad}>")
    metin = re.sub(r"(?i)(key|token|api_key|apikey|password)=([^&\s'\"]+)", r"\1=<gizli>", metin)
    metin = re.sub(r"[A-Za-z0-9_\-]{24}\.[A-Za-z0-9_\-]{6}\.[A-Za-z0-9_\-]{27,}", "<discord-token>", metin)
    return metin


async def sahip_getir(bot):
    try:
        app = await bot.application_info()
        team = getattr(app, "team", None)
        return team.owner if team and team.owner else app.owner
    except Exception:
        return None


async def hata_raporla(bot, hata, nerede="", ctx=None):
    """Kısa hata raporunu hata kanalına, yoksa sahibe DM atar. Asla hata fırlatmaz."""
    try:
        if isinstance(hata, (asyncio.CancelledError, KeyboardInterrupt)):
            return
        tur = type(hata).__name__
        ozet = temizle(str(hata))[:300]
        anahtar = (tur, ozet[:80])
        simdi = time.time()
        if simdi - _son_hata.get(anahtar, 0) < ERR_ARALIK:
            return
        _son_hata[anahtar] = simdi
        _hata_zamanlari[:] = [t for t in _hata_zamanlari if simdi - t < 60]
        if len(_hata_zamanlari) >= ERR_DAKIKA_MAX:
            return
        _hata_zamanlari.append(simdi)

        tb = "".join(traceback.format_exception(type(hata), hata, hata.__traceback__))
        tb = temizle(tb)
        satirlar = tb.strip().splitlines()
        kisa_tb = "\n".join(satirlar[-12:])[-1100:]
        e = discord.Embed(title=f"⚠️ Hata: {tur}", description=f"**Nerede:** {nerede or '?'}\n**Mesaj:** {ozet or '-'}",
                          color=0xED4245, timestamp=discord.utils.utcnow())
        if ctx is not None:
            yer = f"{ctx.guild} / #{getattr(ctx.channel, 'name', 'dm')}" if ctx.guild else "DM"
            e.add_field(name="Komut", value=f"`{(ctx.message.content or '')[:150] if ctx.message else ctx.command}`", inline=False)
            e.add_field(name="Kullanıcı", value=f"{ctx.author} (`{ctx.author.id}`)", inline=True)
            e.add_field(name="Yer", value=yer[:200], inline=True)
        e.add_field(name="İz (son satırlar)", value=f"```py\n{kisa_tb}\n```", inline=False)
        e.set_footer(text=f"Sürüm {G.get('SURUM', '?')} • bunu kopyalayıp bana gönderebilirsin")

        kanal = await kanal_getir(bot, hata_kanal_id())
        if kanal is not None:
            await kanal.send(embed=e, allowed_mentions=NO_PING)
            return
        sahip = await sahip_getir(bot)
        if sahip is not None:
            await sahip.send(embed=e)
    except Exception as ic:
        print(f"Hata raporu gönderilemedi: {ic!r}")


def _beklenen_hata(error):
    return isinstance(error, (commands.CommandNotFound, commands.CheckFailure, commands.UserInputError,
                              commands.CommandOnCooldown, commands.DisabledCommand, commands.MaxConcurrencyReached))


# ======================================================================
# 3) AÇMA / KAPAMA ANAHTARLARI
# ======================================================================
# anahtar: (görünen ad, emoji, tür, hedef)   tür: "komut" -> komut listesi,  "ozel" -> özel mantık
ANAHTARLAR = {
    "oyun": ("Mini oyunlar", "🎮", "komut", ["tkm", "xox", "sayitahmin", "slot", "yazitura", "zar", "kumar", "sihirlitop"]),
    "balik": ("Balık tutma", "🎣", "komut", ["balik"]),
    "maden": ("Maden kazma", "⛏️", "komut", ["maden"]),
    "calisma": ("Çalış / meslek / mesai", "💼", "komut", ["calis", "meslek", "mesai", "meslekal"]),
    "duello": ("Düello", "⚔️", "komut", ["duello"]),
    "soygun": ("Soygun", "🦹", "komut", ["soygun"]),
    "banka": ("Banka", "🏦", "komut", ["banka", "bankacek", "yatir"]),
    "ai": ("Yapay zeka (ai / çiz / etiketle sohbet)", "🤖", "komut", ["ai", "ciz"]),
    "seviye": ("Seviye / XP kazanma", "📈", "ozel", None),
    "kufur": ("Küfür filtresi", "🤬", "ozel", None),
    "spam": ("Spam koruması", "🚫", "ozel", None),
    "davet": ("Davet linki engeli", "🔗", "ozel", None),
    "link": ("Link engeli", "🌐", "ozel", None),
    "raid": ("Raid koruması", "🚨", "ozel", None),
}


def sv(gid):
    return veri["sunucu"].setdefault(str(gid), {"kapali": []})


def ozellik_acik(gid, anahtar):
    """Özel mantıklı anahtarın gerçek durumunu okur; komut anahtarları için listeye bakar."""
    tur = ANAHTARLAR[anahtar][2]
    if tur == "komut":
        return anahtar not in sv(gid).get("kapali", [])
    try:
        if anahtar == "seviye":
            return bool(_modul("v15").sa(gid)["seviye"]["acik"])
        if anahtar in ("kufur", "spam", "davet", "link"):
            return bool(_modul("v15").sunucu_ayar(gid)["guvenlik"].get(anahtar))
        if anahtar == "raid":
            return bool(_modul("v22").sv(gid)["raid"]["acik"])
    except Exception:
        return False
    return False


def ozellik_cevir(gid, anahtar):
    """Anahtarı tersine çevirir, yeni durumu döner."""
    tur = ANAHTARLAR[anahtar][2]
    if tur == "komut":
        k = sv(gid).setdefault("kapali", [])
        if anahtar in k:
            k.remove(anahtar)
        else:
            k.append(anahtar)
        isaretle25()
        return anahtar not in k
    if anahtar == "seviye":
        m = _modul("v15")
        s = m.sa(gid)["seviye"]
        s["acik"] = not s["acik"]
        m.isaretle()
        return s["acik"]
    if anahtar in ("kufur", "spam", "davet", "link"):
        m = _modul("v15")
        g = m.sunucu_ayar(gid)["guvenlik"]
        g[anahtar] = not g.get(anahtar)
        m.veri_kaydet()
        return g[anahtar]
    if anahtar == "raid":
        m = _modul("v22")
        r = m.sv(gid)["raid"]
        r["acik"] = not r["acik"]
        m.isaretle22()
        return r["acik"]
    return False


def ai_acik(gid):
    return ozellik_acik(gid, "ai")


async def komut_kilidi(ctx):
    """Kapatılmış komutları engeller (bot.check)."""
    if ctx.guild is None or ctx.command is None:
        return True
    kapali = sv(ctx.guild.id).get("kapali")
    if not kapali:
        return True
    ad = ctx.command.name
    for anahtar in kapali:
        tanim = ANAHTARLAR.get(anahtar)
        if tanim and tanim[2] == "komut" and ad in tanim[3]:
            try:
                await ctx.send(f"🔒 **{tanim[0]}** şu an yönetici tarafından kapatıldı.", delete_after=8)
            except discord.HTTPException:
                pass
            raise commands.CheckFailure("özellik kapalı")
    return True


# ======================================================================
# 4) KARTLAR (GIF)
# ======================================================================
_TRT = str.maketrans("ıİşŞğĞüÜöÖçÇ", "iissgguuoocc")


def font(boyut):
    for yol in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(yol, boyut), True
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=boyut), False
    except TypeError:
        return ImageFont.load_default(), False


def _avatar(veri_b, boyut):
    try:
        av = Image.open(io.BytesIO(veri_b)).convert("RGBA").resize((boyut, boyut))
    except Exception:
        av = Image.new("RGBA", (boyut, boyut), (88, 101, 242, 255))
    m = Image.new("L", (boyut, boyut), 0)
    ImageDraw.Draw(m).ellipse((0, 0, boyut - 1, boyut - 1), fill=255)
    return av, m


def _gradyan(W, H, d):
    for y in range(H):
        d.line([(0, y), (W, y)], fill=(4 + y // 45, 14 + y // 8, 8 + y // 34))


def _gif_yaz(kareler, sureler):
    buf = io.BytesIO()
    kareler[0].save(buf, format="GIF", save_all=True, append_images=kareler[1:], duration=sureler, loop=0, optimize=False)
    buf.seek(0)
    return buf


def bakiye_kart_gif(ad, avatar_b, bakiye, sira, seviye, toplam_uye):
    """Para sayacı yukarı sayan, altın parçacıkları uçuşan kart."""
    W, H = 640, 220
    buyuk, ttf = font(46)
    orta, _ = font(24)
    kucuk, _ = font(18)
    if not ttf:
        ad = ad.translate(_TRT)
    av, maske = _avatar(avatar_b, 110)
    rnd = random.Random(bakiye + 7)
    parcalar = [(rnd.randint(200, 620), rnd.randint(20, 200), rnd.uniform(0, 6.28), rnd.randint(3, 6)) for _ in range(14)]
    adim = 16
    kareler = []
    for i in range(adim + 1):
        o = 1 - (1 - i / adim) ** 3
        im = Image.new("RGB", (W, H), (22, 24, 40))
        d = ImageDraw.Draw(im)
        _gradyan(W, H, d)
        d.rounded_rectangle((10, 10, W - 10, H - 10), 18, outline=(25, 200, 45), width=3)
        for (x, y, faz, r) in parcalar:
            yy = (y + i * 6 + faz * 10) % (H - 40) + 20
            parlak = 120 + int(100 * abs(((i + faz * 3) % 4) - 2) / 2)
            d.ellipse((x - r, yy - r, x + r, yy + r), fill=(parlak, int(parlak * 0.85), 40))
        im.paste(av, (34, 55), maske)
        d.ellipse((30, 51, 148, 169), outline=(254, 231, 92), width=3)
        d.text((176, 30), ad[:18], font=orta, fill=(255, 255, 255))
        d.text((176, 70), f"{para(int(bakiye * o))}", font=buyuk, fill=(254, 231, 92))
        d.text((176, 128), "coin", font=orta, fill=(220, 200, 120))
        d.text((176, 170), f"Zenginlik sirasi #{sira or '-'}  |  Seviye {seviye}", font=kucuk, fill=(195, 255, 200))
        kareler.append(im)
    return _gif_yaz(kareler, [60] * adim + [3500])


def top_kart_gif(baslik, satirlar, avatarlar):
    """satirlar: [(ad, deger_metni, oran 0-1)], avatarlar: [bytes]. Satırlar tek tek kayarak gelir."""
    W = 640
    SATIR = 46
    H = 74 + SATIR * max(1, len(satirlar)) + 16
    buyuk, ttf = font(26)
    orta, _ = font(20)
    kucuk, _ = font(16)
    avs = [_avatar(b, 34) for b in avatarlar]
    madalya = [(255, 215, 0), (200, 205, 215), (205, 127, 50)]
    adim = max(1, len(satirlar))
    kareler = []
    for gorunen in range(0, adim + 1):
        im = Image.new("RGB", (W, H), (22, 24, 40))
        d = ImageDraw.Draw(im)
        _gradyan(W, H, d)
        d.rounded_rectangle((8, 8, W - 8, H - 8), 16, outline=(25, 200, 45), width=3)
        d.text((28, 22), baslik if ttf else baslik.translate(_TRT), font=buyuk, fill=(255, 255, 255))
        for n, (ad, metin, oran) in enumerate(satirlar[:gorunen]):
            y = 70 + n * SATIR
            if not ttf:
                ad = ad.translate(_TRT)
            d.rounded_rectangle((24, y, W - 24, y + SATIR - 6), 10, fill=(16, 40, 22))
            w = int((W - 48) * max(0.04, min(1, oran)))
            renk = madalya[n] if n < 3 else (35, 225, 50)
            d.rounded_rectangle((24, y, 24 + w, y + SATIR - 6), 10, fill=(renk[0] // 3, renk[1] // 4, renk[2] // 4 + 6))
            d.text((30, y + 8), f"{n + 1}", font=orta, fill=renk)
            if n < len(avs):
                av, m = avs[n]
                im.paste(av, (70, y + 2), m)
            d.text((114, y + 9), ad[:20], font=orta, fill=(255, 255, 255))
            ust = d.textlength(metin, font=kucuk) if hasattr(d, "textlength") else 120
            d.text((W - 36 - ust, y + 12), metin, font=kucuk, fill=(254, 231, 92))
        kareler.append(im)
    return _gif_yaz(kareler, [220] * adim + [4000])


# ======================================================================
# 5) GÖREVLER VE BAŞARIMLAR
# ======================================================================
# tür: (açıklama şablonu, hedef aralığı, ödül para, ödül xp)
GOREV_HAVUZU = {
    "mesaj": ("{n} mesaj yaz", (10, 25), 120, 40),
    "balik": ("{n} balık tut", (2, 4), 150, 40),
    "maden": ("{n} kez maden kaz", (2, 4), 150, 40),
    "quiz": ("Günün sorusunu doğru bil", (1, 1), 200, 60),
    "calis": ("{n} kez çalış / mesai yap", (1, 2), 120, 30),
    "gunluk": ("Günlük ödülünü al", (1, 1), 80, 20),
    "oyun": ("{n} mini oyun oyna", (2, 4), 130, 30),
}
GOREV_SAYISI = 4
GOREV_BONUS = 300
OYUN_KOMUTLARI = {"tkm", "xox", "sayitahmin", "slot", "yazitura", "zar", "kumar", "sihirlitop"}

BASARIMLAR = [
    # id, ad, sayaç, hedef, ödül
    ("ilk_balik", "🎣 İlk Balık", "balik", 1, 50),
    ("balikci", "🐟 Balıkçı", "balik", 50, 500),
    ("usta_balikci", "🦈 Usta Balıkçı", "balik", 250, 2000),
    ("madenci", "⛏️ Madenci", "maden", 50, 500),
    ("sohbet", "💬 Sohbet Sever", "mesaj", 100, 150),
    ("gevezelik", "📣 Geveze", "mesaj", 1000, 750),
    ("bilge", "🧠 Bilge", "quiz", 10, 500),
    ("gorev_adami", "🎯 Görev Adamı", "gorev", 10, 600),
    ("seri", "🔥 Seri Katil (5 gün üst üste)", "seri", 5, 1000),
    ("kumarbaz", "🎰 Kumarbaz", "oyun", 100, 400),
]
SAYAC_ADLARI = {"mesaj": "mesaj", "balik": "balık", "maden": "maden", "quiz": "doğru quiz", "gorev": "tamamlanan gün",
                "seri": "gün seri", "oyun": "oyun", "calis": "çalışma", "gunluk": "günlük"}


def gunun_gorevleri(tarih=None):
    """Herkes için aynı, her gün değişen görev listesi: [(tür, hedef)]"""
    tarih = tarih or bugun()
    r = random.Random(tarih)
    turler = ["mesaj"] + r.sample([t for t in GOREV_HAVUZU if t != "mesaj"], GOREV_SAYISI - 1)
    return [(t, r.randint(*GOREV_HAVUZU[t][1])) for t in turler]


def gorev_kaydi(gid, uid):
    d = veri["gorev"].setdefault(str(gid), {}).setdefault(str(uid), {})
    if d.get("gun") != bugun():
        eski_gun = d.get("gun")
        d.clear()
        d.update({"gun": bugun(), "sayac": {}, "alindi": [], "bonus": False, "onceki": eski_gun})
    return d


def toplam_kaydi(gid, uid):
    return veri["toplam"].setdefault(str(gid), {}).setdefault(str(uid), {})


def gorev_tamam_mi(d, tur, hedef):
    return d["sayac"].get(tur, 0) >= hedef


async def gorev_say_async(guild, uye, tur, n=1, mesaj=None):
    """Sayaçları artırır, görev ve başarımları kontrol eder."""
    if guild is None or uye is None or getattr(uye, "bot", False):
        return
    d = gorev_kaydi(guild.id, uye.id)
    t = toplam_kaydi(guild.id, uye.id)
    onceden = {tr for tr, hd in gunun_gorevleri() if gorev_tamam_mi(d, tr, hd)}
    d["sayac"][tur] = d["sayac"].get(tur, 0) + n
    t[tur] = t.get(tur, 0) + n
    isaretle25()
    yeni = {tr for tr, hd in gunun_gorevleri() if gorev_tamam_mi(d, tr, hd)} - onceden
    if yeni and mesaj is not None:
        try:
            await mesaj.add_reaction("🎯")
        except Exception:
            pass
    # tüm görevler bitti mi? -> seri
    gorevler = gunun_gorevleri()
    if all(gorev_tamam_mi(d, tr, hd) for tr, hd in gorevler) and not d.get("sayildi"):
        d["sayildi"] = True
        t["gorev"] = t.get("gorev", 0) + 1
        dun = (datetime.datetime.now(TR) - timedelta(days=1)).strftime("%Y-%m-%d")
        t["seri"] = t.get("seri", 0) + 1 if t.get("seri_gun") == dun else 1
        t["seri_gun"] = bugun()
    await basarim_kontrol(guild, uye, mesaj)


async def basarim_kontrol(guild, uye, mesaj=None):
    t = toplam_kaydi(guild.id, uye.id)
    b = veri["basarim"].setdefault(str(guild.id), {}).setdefault(str(uye.id), {})
    for bid, ad, sayac, hedef, odul in BASARIMLAR:
        if bid in b or t.get(sayac, 0) < hedef:
            continue
        b[bid] = int(time.time())
        eko_ekle(guild.id, uye.id, odul)
        isaretle25()
        kanal = getattr(mesaj, "channel", None)
        if kanal is not None:
            try:
                e = discord.Embed(title="🏆 Başarım kazanıldı!", description=f"{uye.mention} → **{ad}**\n+{para(odul)} 🪙",
                                  color=0xFEE75C)
                await kanal.send(embed=e, delete_after=20, allowed_mentions=discord.AllowedMentions(users=[uye]))
            except discord.HTTPException:
                pass


def gorev_say(gid, uid, tur, n=1):
    """Diğer modüllerden (v18 quiz) çağrılır: senkron kısa yol."""
    try:
        bot = G.get("bot")
        guild = bot.get_guild(int(gid))
        uye = guild.get_member(int(uid)) if guild else None
        if guild and uye:
            asyncio.get_running_loop().create_task(gorev_say_async(guild, uye, tur, n))
    except Exception as e:
        print(f"gorev_say hatası: {e!r}")


def bar(oran, n=10):
    d = max(0, min(n, int(oran * n)))
    return "▰" * d + "▱" * (n - d)


def gorev_embed(guild, uye):
    d = gorev_kaydi(guild.id, uye.id)
    satir, tamam, alinabilir = [], 0, 0
    for tur, hedef in gunun_gorevleri():
        sablon, _, odul, xp = GOREV_HAVUZU[tur]
        sayi = min(d["sayac"].get(tur, 0), hedef)
        bitti = sayi >= hedef
        alindi = tur in d["alindi"]
        tamam += bitti
        if bitti and not alindi:
            alinabilir += odul
        isaret = "✅" if alindi else ("🎁" if bitti else "▫️")
        satir.append(f"{isaret} **{sablon.format(n=hedef)}**\n`{bar(sayi / hedef)}` {sayi}/{hedef} • {odul} 🪙 + {xp} XP")
    e = discord.Embed(title="🎯 Günlük Görevler", description="\n\n".join(satir), color=0x57F287 if tamam == len(satir) else 0x5865F2)
    kalan = (datetime.datetime.now(TR).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1))
    bonus = "✅ alındı" if d.get("bonus") else f"{GOREV_BONUS} 🪙"
    e.add_field(name="🏁 Hepsi bitince bonus", value=bonus, inline=True)
    e.add_field(name="🔥 Seri", value=f"{toplam_kaydi(guild.id, uye.id).get('seri', 0)} gün", inline=True)
    e.add_field(name="⏳ Yenilenme", value=f"<t:{int(kalan.timestamp())}:R>", inline=True)
    e.set_footer(text="Biten görevler için 🎁 butonuna bas • görevler her gün 00:00'da (TSİ) yenilenir")
    return e, alinabilir


class GorevView(discord.ui.View):
    def __init__(self, uye):
        super().__init__(timeout=180)
        self.uye = uye

    async def interaction_check(self, interaction):
        if interaction.user.id != self.uye.id:
            await interaction.response.send_message("Bu senin görev panelin değil. `td!gorevler` yaz.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Ödülleri Al", emoji="🎁", style=discord.ButtonStyle.success)
    async def al(self, interaction, button):
        guild, uye = interaction.guild, interaction.user
        d = gorev_kaydi(guild.id, uye.id)
        para_top, xp_top, adet = 0, 0, 0
        gorevler = gunun_gorevleri()
        for tur, hedef in gorevler:
            if gorev_tamam_mi(d, tur, hedef) and tur not in d["alindi"]:
                d["alindi"].append(tur)
                _, _, odul, xp = GOREV_HAVUZU[tur]
                para_top += odul
                xp_top += xp
                adet += 1
        bonus = 0
        if all(tur in d["alindi"] for tur, _ in gorevler) and not d.get("bonus"):
            d["bonus"] = True
            bonus = GOREV_BONUS
            para_top += bonus
        if not adet and not bonus:
            return await interaction.response.send_message("Henüz alınacak ödül yok. Görevleri tamamla!", ephemeral=True)
        eko_ekle(guild.id, uye.id, para_top)
        await xp_ekle(guild, uye, xp_top, duyur=False)
        isaretle25()
        e, _ = gorev_embed(guild, uye)
        await interaction.response.edit_message(embed=e, view=self)
        ek = f" (bonus **{bonus}**)" if bonus else ""
        await interaction.followup.send(f"🎁 **+{para(para_top)} 🪙** ve **+{xp_top} XP** aldın{ek}!", ephemeral=True)


# ======================================================================
# 6) BOT DURUMU
# ======================================================================
TURLER = {
    "oynuyor": discord.ActivityType.playing, "izliyor": discord.ActivityType.watching,
    "dinliyor": discord.ActivityType.listening, "yarisiyor": discord.ActivityType.competing,
    "yarışıyor": discord.ActivityType.competing,
    "ozel": discord.ActivityType.custom, "özel": discord.ActivityType.custom, "balon": discord.ActivityType.custom,
}
DURUM_MODLARI = {"cevrimici": discord.Status.online, "çevrimiçi": discord.Status.online, "online": discord.Status.online,
                 "bosta": discord.Status.idle, "boşta": discord.Status.idle, "idle": discord.Status.idle,
                 "rahatsizetme": discord.Status.dnd, "rahatsızetme": discord.Status.dnd, "dnd": discord.Status.dnd,
                 "gorunmez": discord.Status.invisible, "görünmez": discord.Status.invisible}
DURUM_MAX = 25
# Gerçek oyunlar: durumda "Minecraft oynuyor" gibi çıkar, yanında süre sayacı hiç sıfırlanmadan hep ilerler
OYUN_LISTESI = ["Minecraft", "Roblox", "Valorant", "Fortnite", "Counter-Strike 2", "League of Legends",
                "GTA V", "Rocket League", "Apex Legends", "Among Us"]
BOT_ACIKLAMA = '🤖 THEDLAX-BOT: sunucunu tek botla yönet! 🛡️ moderasyon ve koruma • 💰 ekonomi, balık, maden, düello • 🧠 yapay zekâ sohbet ve çizim • 🎫 bilet ve ModMail • 📝 kayıt ve doğrulama • 🏷️ rol menüsü • 📜 detaylı log • 🧩 hazır sunucu şablonları. Komutlar için td!yardim yaz. Kodlayan: TheDlax'


def durum_kaydi():
    d = veri["durum"]
    d.setdefault("liste", [])
    d.setdefault("sure", 5)
    d.setdefault("sabit", None)
    d.setdefault("mod", "online")
    d.setdefault("sira", 0)
    d.setdefault("baslangic", {})
    if not d.get("oyunlar_eklendi"):               # ilk açılışta liste boşsa gerçek oyunları koy
        d["oyunlar_eklendi"] = True
        if not d["liste"]:
            d["liste"] = [{"tur": "oynuyor", "metin": o} for o in OYUN_LISTESI]
            isaretle25()
    return d


def oyun_baslangic(d, ad):
    """Oyunun başlangıç zamanı (ms). Bir kez belirlenir ve kaydedilir; sayaç hiç sıfırlanmaz, hep ilerler."""
    b = d.setdefault("baslangic", {})
    if ad not in b:
        b[ad] = int((time.time() - random.randint(20 * 60, 4 * 3600)) * 1000)
        isaretle25()
    return int(b[ad])


def durum_metni(bot, metin):
    return (metin.replace("{sunucu}", str(len(bot.guilds)))
                 .replace("{uye}", str(sum(g.member_count or 0 for g in bot.guilds)))
                 .replace("{ping}", str(round(bot.latency * 1000)))
                 .replace("{surum}", str(G.get("SURUM", "?"))))[:128]


async def durum_uygula(bot, ozel_index=None):
    d = durum_kaydi()
    liste = d["liste"]
    mod = {"online": discord.Status.online, "idle": discord.Status.idle, "dnd": discord.Status.dnd,
           "invisible": discord.Status.invisible}.get(d["mod"], discord.Status.online)
    if not liste:
        await bot.change_presence(status=mod, activity=None)
        return None
    if ozel_index is not None:
        i = ozel_index
    elif d["sabit"] is not None and d["sabit"] < len(liste):
        i = d["sabit"]
    else:
        i = d["sira"] % len(liste)
        d["sira"] = (i + 1) % len(liste)
    k = liste[i]
    metin = durum_metni(bot, k["metin"])
    if k["tur"] in ("ozel", "özel", "balon"):          # profil resminin yanındaki balon (özel durum)
        akt = discord.CustomActivity(name=metin)
    elif k["tur"] == "oynuyor":                         # oyun gibi: süre sayacı hep ilerler
        akt = discord.Activity(type=discord.ActivityType.playing, name=metin,
                               timestamps={"start": oyun_baslangic(d, k["metin"])})
    else:
        akt = discord.Activity(type=TURLER.get(k["tur"], discord.ActivityType.playing), name=metin)
    await bot.change_presence(status=mod, activity=akt)
    return k


# ======================================================================
# PANEL
# ======================================================================
def panel_embed(bot, guild):
    a = ayar()
    kanal_y = yedek_kanal_id()
    kanal_h = hata_kanal_id()
    modul_durum = G.get("MODUL_DURUM", {})
    sorunlu = [ad for ad, d in modul_durum.items() if not str(d).startswith("✅")]
    e = discord.Embed(title="🛠️ Yönetici Paneli", color=0x5865F2, timestamp=discord.utils.utcnow())
    e.add_field(name="🤖 Bot", value=f"Sürüm **{G.get('SURUM', '?')}**\nPing **{round(bot.latency * 1000)} ms**\n"
                                    f"Sunucu **{len(bot.guilds)}**", inline=True)
    e.add_field(name="📦 Modüller",
                value=("✅ Hepsi yüklü" if not sorunlu else "❌ Sorunlu: " + ", ".join(f"`{s}`" for s in sorunlu))
                      + f"\n({len(modul_durum)} modül)", inline=True)
    e.add_field(name="⚠️ Hata kanalı", value=f"<#{kanal_h}>" if kanal_h else "Sahibe DM", inline=True)
    satirlar = []
    for anahtar, (ad, emoji, _, _) in ANAHTARLAR.items():
        satirlar.append(f"{'🟢' if ozellik_acik(guild.id, anahtar) else '🔴'} {emoji} {ad}")
    e.add_field(name="🎚️ Anahtarlar (menüden aç/kapat)", value="\n".join(satirlar), inline=False)
    return e


class AnahtarSecim(discord.ui.Select):
    def __init__(self, guild_id):
        secenekler = [discord.SelectOption(label=f"{ad} — {'AÇIK' if ozellik_acik(guild_id, k) else 'KAPALI'}"[:100],
                                           value=k, emoji=emoji,
                                           description="Seçince tersine çevrilir")
                      for k, (ad, emoji, _, _) in ANAHTARLAR.items()]
        super().__init__(placeholder="🎚️ Bir özelliği aç / kapat...", options=secenekler, row=1)

    async def callback(self, interaction):
        anahtar = self.values[0]
        yeni = ozellik_cevir(interaction.guild.id, anahtar)
        ad = ANAHTARLAR[anahtar][0]
        view = PanelView(interaction.client, interaction.user, interaction.guild)
        await interaction.response.edit_message(embed=panel_embed(interaction.client, interaction.guild), view=view)
        await interaction.followup.send(f"{'🟢 Açıldı' if yeni else '🔴 Kapatıldı'}: **{ad}**", ephemeral=True)


class PanelView(discord.ui.View):
    def __init__(self, bot, yazar, guild):
        super().__init__(timeout=300)
        self.bot = bot
        self.yazar = yazar
        self.add_item(AnahtarSecim(guild.id))

    async def interaction_check(self, interaction):
        if interaction.user.id != self.yazar.id:
            await interaction.response.send_message("Bu panel sana ait değil. `td!panel` yaz.", ephemeral=True)
            return False
        return True

    async def _komut(self, interaction, ad):
        cmd = self.bot.get_command(ad)
        if cmd is None:
            return await interaction.response.send_message(f"❌ `{ad}` komutu yüklü değil.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        ctx = await self.bot.get_context(interaction.message)
        ctx.author = interaction.user
        try:
            await ctx.invoke(cmd)
            await interaction.followup.send("✅ Çalıştırıldı, cevap kanala yazıldı.", ephemeral=True)
        except Exception as e:
            await hata_raporla(self.bot, e, f"panel -> {ad}")
            await interaction.followup.send("❌ Bir hata oluştu, rapor gönderildi.", ephemeral=True)

    @discord.ui.button(label="Modüller", emoji="📦", style=discord.ButtonStyle.primary, row=0)
    async def moduller(self, interaction, button):
        md = G.get("MODUL_DURUM", {})
        metin = "\n".join(f"`{ad}`: {d}" for ad, d in md.items()) or "Modül bilgisi yok."
        await interaction.response.send_message("📦 **Modül durumu**\n" + metin[:1900], ephemeral=True)

    @discord.ui.button(label="Emojileri Yenile", emoji="😀", style=discord.ButtonStyle.secondary, row=0)
    async def emoji(self, interaction, button):
        await self._komut(interaction, "emojiyenile")

    @discord.ui.button(label="Müzik Durumu", emoji="🎵", style=discord.ButtonStyle.secondary, row=0)
    async def muzik(self, interaction, button):
        await self._komut(interaction, "muzikdurum")

    @discord.ui.button(label="Yenile", emoji="🔄", style=discord.ButtonStyle.secondary, row=0)
    async def yenile(self, interaction, button):
        await interaction.response.edit_message(embed=panel_embed(self.bot, interaction.guild),
                                                view=PanelView(self.bot, self.yazar, interaction.guild))


# ======================================================================
# KOMUTLAR
# ======================================================================
class Zemin(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.yedek_gorevi = None
        self.durum_gorevi = None
        self.kayit_gorevi = None
        self.mesaj_son = {}
        self.oyun_son = {}
        self.anlik = {}

    def cog_unload(self):
        for g in (self.yedek_gorevi, self.durum_gorevi, self.kayit_gorevi):
            if g:
                g.cancel()

    # ---------------- döngüler ----------------
    async def acilis(self):
        await self.bot.wait_until_ready()
        self.durum_gorevi = asyncio.create_task(self.durum_dongusu())
        self.kayit_gorevi = asyncio.create_task(self.kayit_dongusu())

    async def eksikse_geri_yukle(self):
        """Ana veri dosyaları silinmişse son yedeği kanaldan kendisi yükler."""
        try:
            if os.path.exists("veri_v15.json") or os.path.exists(DOSYA):
                return
            kanal = await kanal_getir(self.bot, yedek_kanal_id())
            if kanal is None:
                return
            m = await son_yedek_mesaji(self.bot, kanal)
            if m is None:
                return
            adlar = await yedekten_geri_yukle(self.bot, m)
            await kanal.send(f"♻️ **Veri dosyaları bulunamadı, son yedekten otomatik geri yüklendi** "
                             f"({len(adlar)} dosya, yedek: <t:{int(m.created_at.timestamp())}:f>).")
            print("Veri dosyaları yedekten geri yüklendi.")
        except Exception as e:
            print(f"Otomatik geri yükleme başarısız: {e!r}")
            await hata_raporla(self.bot, e, "otomatik geri yükleme")

    async def yedek_dongusu(self):
        while not self.bot.is_closed():
            try:
                a = ayar()
                simdi = time.time()
                if yedek_kanal_id() and simdi - a.get("son_kontrol", 0) >= a["yedek_saat"] * 3600:
                    a["son_kontrol"] = simdi
                    isaretle25()
                    ok, mesaj = await yedek_at(self.bot, "otomatik", zorla=False)
                    if not ok:
                        a["son_kontrol"] = simdi - a["yedek_saat"] * 3600 + 900     # 15 dk sonra tekrar dene
                        print(f"Otomatik yedek hatası: {mesaj}")
            except Exception as e:
                await hata_raporla(self.bot, e, "yedek döngüsü")
            await asyncio.sleep(120)

    async def durum_dongusu(self):
        while not self.bot.is_closed():
            try:
                await durum_uygula(self.bot)
            except Exception as e:
                await hata_raporla(self.bot, e, "durum döngüsü")
            await asyncio.sleep(max(1, durum_kaydi()["sure"]) * 60)

    async def kayit_dongusu(self):
        sayac = 0
        while not self.bot.is_closed():
            await asyncio.sleep(30)
            sayac += 1
            if kirli and sayac % 2 == 0:
                kaydet()

    # ---------------- dinleyiciler ----------------
    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot or message.guild is None or len(message.content) < 4:
            return
        if message.content.startswith(("td!", "td/")):
            return
        k = (message.guild.id, message.author.id)
        simdi = time.time()
        if simdi - self.mesaj_son.get(k, 0) < 5:
            return
        self.mesaj_son[k] = simdi
        await gorev_say_async(message.guild, message.author, "mesaj", 1, message)

    @commands.Cog.listener()
    async def on_command_error(self, ctx, error):
        if isinstance(error, commands.CommandNotFound):
            return
        if hasattr(commands, "HybridCommandError") and isinstance(error, commands.HybridCommandError):
            error = error.original
        if isinstance(error, commands.CommandInvokeError):
            error = error.original
        if _beklenen_hata(error):
            return
        await hata_raporla(self.bot, error, f"komut: {ctx.command}", ctx)

    # ---------------- hata kanalı ----------------
    @commands.command(name="hatakanal", usage="#kanal | kapat")
    @commands.guild_only()
    async def hatakanal(self, ctx, kanal: discord.TextChannel = None):
        """Hata raporlarının gideceği kanalı ayarla (boş: kapat, sahibe DM)"""
        if not await yetkili_mi(ctx, "administrator"):
            return await ctx.send("❌ Bunun için yönetici olmalısın.")
        ayar()["hata_kanal"] = kanal.id if kanal else None
        isaretle25()
        kaydet()
        if kanal:
            await ctx.send(f"✅ Hata raporları artık {kanal.mention} kanalına gelecek. (İstersen ortam değişkeni: `HATA_KANAL={kanal.id}`)")
        else:
            await ctx.send("✅ Hata kanalı kapatıldı. Raporlar bot sahibine DM olarak gelir.")

    @commands.command(name="hatatest")
    @commands.guild_only()
    async def hatatest(self, ctx):
        """Hata bildirimini dene (yetkili)"""
        if not await yetkili_mi(ctx, "administrator"):
            return await ctx.send("❌ Bunun için yönetici olmalısın.")
        try:
            raise RuntimeError("Bu bir test hatasıdır, endişelenme.")
        except RuntimeError as e:
            _son_hata.clear()
            await hata_raporla(self.bot, e, "hatatest", ctx)
        await ctx.send("📨 Test raporu gönderildi (hata kanalı ya da sahibe DM'ye bak).")

    # ---------------- panel ----------------
    @commands.command(name="panel", aliases=["yonetpanel", "yoneticipanel"])
    @commands.guild_only()
    async def panel(self, ctx):
        """Butonlu yönetici paneli (yetkili)"""
        if not await yetkili_mi(ctx):
            return await ctx.send("❌ Bunun için yetkin yok.")
        await ctx.send(embed=panel_embed(self.bot, ctx.guild), view=PanelView(self.bot, ctx.author, ctx.guild))

    # ---------------- kartlar ----------------
    @commands.hybrid_command(name="bakiyekart", aliases=["parakart"], usage="[@kişi]")
    @commands.guild_only()
    async def bakiyekart(self, ctx, uye: discord.Member = None):
        """Hareketli bakiye kartı (GIF)"""
        if not PIL_VAR:
            return await ctx.send("❌ Kart için `pillow` paketi gerekli.")
        uye = uye or ctx.author
        async with ctx.typing():
            bakiye = eko(ctx.guild.id, uye.id)["bakiye"]
            sirali = sorted(((u, d["bakiye"]) for u, d in veri_eko(ctx.guild.id).items() if d["bakiye"] > 0), key=lambda x: -x[1])
            sira = next((i + 1 for i, (u, _) in enumerate(sirali) if u == str(uye.id)), 0)
            sev = seviye_hesapla(xp_kayit(ctx.guild.id, uye.id)[0])[0]
            av = await avatar_oku(uye, 128)
            try:
                buf = await asyncio.to_thread(bakiye_kart_gif, uye.display_name, av, bakiye, sira, sev, len(sirali))
            except Exception as e:
                await hata_raporla(self.bot, e, "bakiyekart", ctx)
                return await ctx.send("❌ Kart oluşturulamadı.")
        await ctx.send(file=discord.File(buf, filename="bakiye.gif"))

    @commands.hybrid_command(name="topkart", aliases=["top10", "liderlik"], usage="[xp|para]")
    @commands.guild_only()
    async def topkart(self, ctx, tur: str = "xp"):
        """İlk 10 tablosu GIF olarak (xp ya da para)"""
        if not PIL_VAR:
            return await ctx.send("❌ Kart için `pillow` paketi gerekli.")
        tur = tur.lower().strip()
        if tur in ("para", "bakiye", "zengin", "coin"):
            tur = "para"
        elif tur in ("xp", "seviye", "level"):
            tur = "xp"
        else:
            return await ctx.send("❌ `td!topkart xp` ya da `td!topkart para` yaz.")
        async with ctx.typing():
            if tur == "xp":
                ham = [(int(u), x[0]) for u, x in siralama_listesi(ctx.guild.id) if x[0] > 0][:10]
                baslik = "Top 10 - XP / Seviye"
            else:
                ham = sorted(((int(u), d["bakiye"]) for u, d in veri_eko(ctx.guild.id).items() if d["bakiye"] > 0),
                             key=lambda x: -x[1])[:10]
                baslik = "Top 10 - Zenginler"
            if not ham:
                return await ctx.send("📭 Henüz sıralamada kimse yok.")
            uyeler = []
            for uid, _ in ham:
                m = ctx.guild.get_member(uid)
                if m is None:
                    try:
                        m = await ctx.guild.fetch_member(uid)
                    except discord.HTTPException:
                        m = None
                uyeler.append(m)
            try:
                avatarlar = await asyncio.wait_for(asyncio.gather(*[avatar_oku(m, 64) for m in uyeler]), 8)
            except Exception:
                avatarlar = [b""] * len(uyeler)
            enb = max(v for _, v in ham) or 1
            satirlar = []
            for (uid, v), m in zip(ham, uyeler):
                ad = m.display_name if m else f"Ayrılmış ({uid % 10000})"
                metin = f"Sev. {seviye_hesapla(v)[0]} • {para(v)} XP" if tur == "xp" else f"{para(v)} coin"
                satirlar.append((ad, metin, v / enb))
            try:
                buf = await asyncio.to_thread(top_kart_gif, baslik, satirlar, avatarlar)
            except Exception as e:
                await hata_raporla(self.bot, e, "topkart", ctx)
                return await ctx.send("❌ Tablo oluşturulamadı.")
        await ctx.send(file=discord.File(buf, filename="top10.gif"))

    # ---------------- görevler ----------------
    @commands.hybrid_command(name="gorevler", aliases=["görevler", "gorev", "görev"])
    @commands.guild_only()
    async def gorevler(self, ctx):
        """Günlük görevlerini gör, ödüllerini al"""
        e, _ = gorev_embed(ctx.guild, ctx.author)
        await ctx.send(embed=e, view=GorevView(ctx.author))

    @commands.hybrid_command(name="basarimlar", aliases=["başarımlar", "basarim", "başarım"], usage="[@kişi]")
    @commands.guild_only()
    async def basarimlar(self, ctx, uye: discord.Member = None):
        """Başarımlarını ve ilerlemeni gör"""
        uye = uye or ctx.author
        t = toplam_kaydi(ctx.guild.id, uye.id)
        b = veri["basarim"].get(str(ctx.guild.id), {}).get(str(uye.id), {})
        satir = []
        for bid, ad, sayac, hedef, odul in BASARIMLAR:
            if bid in b:
                satir.append(f"✅ **{ad}** — <t:{b[bid]}:d>")
            else:
                satir.append(f"🔒 {ad} — `{min(t.get(sayac, 0), hedef)}/{hedef}` {SAYAC_ADLARI.get(sayac, sayac)} • ödül {para(odul)} 🪙")
        e = discord.Embed(title=f"🏆 {uye.display_name} - Başarımlar", description="\n".join(satir), color=0xFEE75C)
        e.set_footer(text=f"{len(b)}/{len(BASARIMLAR)} başarım")
        await ctx.send(embed=e, allowed_mentions=NO_PING)

    # ---------------- bot durumu ----------------
    async def sahip_kontrol(self, ctx):
        if await self.bot.is_owner(ctx.author):
            return True
        await ctx.send("❌ Bot durumunu sadece bot sahibi değiştirebilir.")
        return False

    @commands.group(name="durum", aliases=["botdurum", "aktivite"], invoke_without_command=True)
    async def durum(self, ctx):
        """Bot durumu: ekle, liste, sil, sabit, sure, mod, temizle (bot sahibi)"""
        if not await self.sahip_kontrol(ctx):
            return
        await ctx.send(
            "🟢 **Bot durumu komutları**\n"
            "`td!durum ekle <oynuyor|izliyor|dinliyor|yarisiyor|ozel> <yazı>` → listeye durum ekler (`ozel` = profil resmindeki balon)\n"
            "`td!durum liste` • `td!durum sil <no>` • `td!durum sabit <no>` / `sabit kapat`\n"
            "`td!durum sure <dakika>` → döngü süresi • `td!durum simdi <no>` → hemen göster\n"
            "`td!durum mod <cevrimici|bosta|rahatsizetme|gorunmez>` • `td!durum temizle`\n"
            "`td!durum oyunlar` → hazır oyunları (Minecraft, Valorant...) ekler, süre sayacı hiç sıfırlanmaz\n"
            "Yazıda kullanabileceklerin: `{sunucu}` `{uye}` `{ping}` `{surum}`\n"
            "Örnek: `td!durum ekle izliyor {sunucu} sunucuyu`")

    @durum.command(name="ekle")
    async def durum_ekle(self, ctx, tur: str, *, metin: str):
        if not await self.sahip_kontrol(ctx):
            return
        tur = tur.lower()
        if tur not in TURLER:
            return await ctx.send("❌ Tür şunlardan biri olmalı: `oynuyor`, `izliyor`, `dinliyor`, `yarisiyor`, `ozel` (balon)")
        d = durum_kaydi()
        if len(d["liste"]) >= DURUM_MAX:
            return await ctx.send(f"❌ En fazla {DURUM_MAX} durum eklenebilir. `td!durum sil <no>` ile yer aç.")
        d["liste"].append({"tur": "yarisiyor" if tur == "yarışıyor" else tur, "metin": metin[:128]})
        isaretle25()
        kaydet()
        await durum_uygula(self.bot, len(d["liste"]) - 1)
        await ctx.send(f"✅ Eklendi (**#{len(d['liste'])}**) ve hemen gösterildi: `{tur} {metin[:128]}`")

    @commands.command(name="botaciklama", aliases=["botaçıklama", "botbio", "botdesc"], usage="[yeni açıklama | varsayilan]")
    async def botaciklama(self, ctx, *, yazi: str = ""):
        """📝 Botun profil açıklamasını (Hakkında) göster ya da değiştir (bot sahibi)"""
        if not await self.bot.is_owner(ctx.author):
            return await ctx.send("❌ Bot açıklamasını sadece bot sahibi değiştirebilir.")
        yazi = yazi.strip()
        if not yazi:
            try:
                bilgi = await self.bot.application_info()
                simdi = bilgi.description or "(boş)"
            except discord.HTTPException:
                simdi = "(okunamadı)"
            return await ctx.send(f"📝 **Şu anki açıklama:**\n>>> {simdi[:1500]}\n\n"
                                  "`td!botaciklama <yazı>` → yeni açıklama (en fazla 400 karakter)\n"
                                  "`td!botaciklama varsayilan` → hazır tanıtım yazısını koyar")
        if yazi.lower() in ("varsayilan", "varsayılan", "hazir", "hazır"):
            yazi = BOT_ACIKLAMA
        if len(yazi) > 400:
            return await ctx.send(f"❌ Açıklama en fazla 400 karakter olabilir (şu an {len(yazi)}).")
        try:
            await self.bot.http.request(discord.http.Route("PATCH", "/applications/@me"), json={"description": yazi})
        except discord.HTTPException as ex:
            return await ctx.send(f"❌ Açıklama değiştirilemedi: `{str(ex)[:150]}`")
        await ctx.send(f"✅ Bot açıklaması güncellendi ({len(yazi)}/400):\n>>> {yazi}")

    @durum.command(name="oyunlar")
    async def durum_oyunlar(self, ctx):
        """Hazır oyun listesini durumlara ekler (süre sayacı hiç sıfırlanmaz)"""
        if not await self.sahip_kontrol(ctx):
            return
        d = durum_kaydi()
        var = {k["metin"].lower() for k in d["liste"]}
        eklenen = 0
        for o in OYUN_LISTESI:
            if len(d["liste"]) >= DURUM_MAX:
                break
            if o.lower() not in var:
                d["liste"].append({"tur": "oynuyor", "metin": o})
                eklenen += 1
        isaretle25()
        kaydet()
        await durum_uygula(self.bot)
        await ctx.send(f"🎮 **{eklenen}** oyun eklendi. Bot artık oyun oynuyormuş gibi görünür, süre sayacı hep ilerler.")

    @durum.command(name="liste")
    async def durum_liste(self, ctx):
        if not await self.sahip_kontrol(ctx):
            return
        d = durum_kaydi()
        if not d["liste"]:
            return await ctx.send("📭 Durum yok. `td!durum ekle izliyor merhaba` ile ekle.")
        satir = [f"{'📌' if d['sabit'] == i else '▫️'} **{i + 1}.** `{k['tur']}` {k['metin']}" for i, k in enumerate(d["liste"])]
        await ctx.send("🟢 **Durumlar**\n" + "\n".join(satir) + f"\n\nDöngü: her **{d['sure']} dk** • mod: `{d['mod']}`"
                       + (f" • 📌 sabit: #{d['sabit'] + 1}" if d["sabit"] is not None else ""))

    @durum.command(name="sil")
    async def durum_sil(self, ctx, no: int):
        if not await self.sahip_kontrol(ctx):
            return
        d = durum_kaydi()
        if not 1 <= no <= len(d["liste"]):
            return await ctx.send("❌ Geçersiz numara. `td!durum liste` ile bak.")
        k = d["liste"].pop(no - 1)
        if d["sabit"] is not None:
            d["sabit"] = None if d["sabit"] == no - 1 else (d["sabit"] - 1 if d["sabit"] > no - 1 else d["sabit"])
        isaretle25()
        kaydet()
        await durum_uygula(self.bot)
        await ctx.send(f"🗑️ Silindi: `{k['metin']}`")

    @durum.command(name="sabit")
    async def durum_sabit(self, ctx, no: str):
        if not await self.sahip_kontrol(ctx):
            return
        d = durum_kaydi()
        if no.lower() in ("kapat", "kapali", "kapalı", "yok"):
            d["sabit"] = None
            isaretle25()
            kaydet()
            return await ctx.send("✅ Sabitleme kapandı, durumlar dönecek.")
        if not no.isdigit() or not 1 <= int(no) <= len(d["liste"]):
            return await ctx.send("❌ Geçersiz numara. `td!durum liste` ile bak.")
        d["sabit"] = int(no) - 1
        isaretle25()
        kaydet()
        await durum_uygula(self.bot, d["sabit"])
        await ctx.send(f"📌 **#{no}** sabitlendi.")

    @durum.command(name="simdi")
    async def durum_simdi(self, ctx, no: int):
        if not await self.sahip_kontrol(ctx):
            return
        d = durum_kaydi()
        if not 1 <= no <= len(d["liste"]):
            return await ctx.send("❌ Geçersiz numara.")
        await durum_uygula(self.bot, no - 1)
        await ctx.send("✅ Gösterildi (bir sonraki döngüde yine dönecek, kalıcı yapmak için `sabit`).")

    @durum.command(name="sure")
    async def durum_sure(self, ctx, dakika: int):
        if not await self.sahip_kontrol(ctx):
            return
        if not 1 <= dakika <= 1440:
            return await ctx.send("❌ 1 ile 1440 dakika arasında yaz.")
        durum_kaydi()["sure"] = dakika
        isaretle25()
        kaydet()
        await ctx.send(f"✅ Durum her **{dakika} dk** değişecek (sonraki değişimde geçerli olur).")

    @durum.command(name="mod")
    async def durum_mod(self, ctx, mod: str):
        if not await self.sahip_kontrol(ctx):
            return
        s = DURUM_MODLARI.get(mod.lower())
        if s is None:
            return await ctx.send("❌ `cevrimici`, `bosta`, `rahatsizetme` ya da `gorunmez` yaz.")
        durum_kaydi()["mod"] = {discord.Status.online: "online", discord.Status.idle: "idle",
                                discord.Status.dnd: "dnd", discord.Status.invisible: "invisible"}[s]
        isaretle25()
        kaydet()
        await durum_uygula(self.bot)
        await ctx.send(f"✅ Bot modu: **{mod}**")

    @durum.command(name="temizle")
    async def durum_temizle(self, ctx):
        if not await self.sahip_kontrol(ctx):
            return
        d = durum_kaydi()
        d["liste"].clear()
        d["sabit"] = None
        isaretle25()
        kaydet()
        await durum_uygula(self.bot)
        await ctx.send("🧹 Tüm durumlar silindi.")


def veri_eko(gid):
    return _modul("v15").eko_tum()


async def avatar_oku(uye, boyut):
    if uye is None:
        return b""
    try:
        return await uye.display_avatar.replace(size=boyut, format="png").read()
    except Exception:
        return b""


# ======================================================================
# Yükleme (main.py setup_hook içinden çağrılır)
# ======================================================================
async def kur(bot, g):
    G.clear()
    G.update({k: g.get(k) for k in ("veri_kaydet", "afk_users", "uyarilar", "hatirlatmalar", "hatirlatma_baslat",
                                    "SURUM", "MODUL_DURUM")})
    G["bot"] = bot
    yukle()
    bot.baslangic_zamani = g.get("BASLANGIC", time.time())

    cog = Zemin(bot)
    await bot.add_cog(cog)
    bot.add_check(komut_kilidi)
    g["OZELLIK_ACIK"] = ai_acik            # main.py'deki etiketle-AI sohbeti bu anahtara bakar

    # Kayıtlı olmayan hatalar: olay hataları, slash hataları, arka plan görevleri
    eski_on_error = bot.on_error

    async def on_error(olay, *args, **kwargs):
        tip, hata, tb = sys.exc_info()
        await eski_on_error(olay, *args, **kwargs)
        if hata is not None:
            await hata_raporla(bot, hata, f"olay: {olay}")
    bot.on_error = on_error

    async def tree_hata(interaction, error):
        traceback.print_exception(type(error), error, error.__traceback__)
        await hata_raporla(bot, getattr(error, "original", error), f"slash: {getattr(interaction.command, 'name', '?')}")
    bot.tree.on_error = tree_hata

    loop = asyncio.get_running_loop()
    eski_isleyici = loop.get_exception_handler()

    def loop_hata(lp, baglam):
        hata = baglam.get("exception")
        if eski_isleyici:
            eski_isleyici(lp, baglam)
        else:
            lp.default_exception_handler(baglam)
        if hata is not None and not isinstance(hata, (asyncio.CancelledError, ConnectionError, TimeoutError, asyncio.TimeoutError)):
            lp.create_task(hata_raporla(bot, hata, "arka plan görevi: " + str(baglam.get("message", ""))[:80]))
    loop.set_exception_handler(loop_hata)

    kanca_kur(bot)
    cog.acilis_gorevi = asyncio.create_task(cog.acilis())
    atexit_kaydet()

    g["EK_KATEGORILER"]["🧰 Yönetim Paneli (v2.5)"] = [
        "`panel` Butonlu yönetici paneli: modül durumu, emoji yenile, aç/kapat menüsü",
        "`hatakanal #kanal` Hata raporu kanalı (boş: sahibe DM)  •  `hatatest` Deneme raporu",
        "`durum` Bot durumu: ekle, liste, sil, sabit, sure, mod, temizle (bot sahibi)",
    ]
    g["EK_KATEGORILER"]["🎯 Görev ve Kartlar (v2.5)"] = [
        "`gorevler` Günlük 4 görev + ödül butonu  •  `basarimlar [@kişi]` Başarım listesi",
        "`bakiyekart [@kişi]` Hareketli bakiye kartı  •  `topkart [xp|para]` İlk 10 tablosu (GIF)",
    ]


# ----------------------------------------------------------------------
# Komutların GERÇEKTEN çalıştığını (bekleme mesajı değil) anlamak için önce/sonra karşılaştırması
# ----------------------------------------------------------------------
KANCA_TUR = {"balik": "balik", "maden": "maden", "mesai": "calis", "calis": "calis", "gunluk": "gunluk"}


def _anlik(gid, uid, ad):
    if ad in ("balik", "maden", "mesai"):
        return _modul("v22").env(gid, uid)["cd"].get(ad, 0)
    return eko(gid, uid).get(ad, 0)


def kanca_kur(bot):
    oyun_son = {}

    async def once(ctx):
        try:
            if ctx.guild is not None and ctx.command is not None and ctx.command.name in KANCA_TUR:
                ctx._gorev_once = _anlik(ctx.guild.id, ctx.author.id, ctx.command.name)
        except Exception:
            pass

    async def sonra(ctx):
        try:
            if ctx.guild is None or ctx.command is None or ctx.command_failed:
                return
            ad = ctx.command.name
            if ad in KANCA_TUR and hasattr(ctx, "_gorev_once"):
                if _anlik(ctx.guild.id, ctx.author.id, ad) != ctx._gorev_once:
                    await gorev_say_async(ctx.guild, ctx.author, KANCA_TUR[ad], 1, ctx.message)
            elif ad in OYUN_KOMUTLARI:
                k = (ctx.guild.id, ctx.author.id)
                if time.time() - oyun_son.get(k, 0) >= 10:
                    oyun_son[k] = time.time()
                    await gorev_say_async(ctx.guild, ctx.author, "oyun", 1, ctx.message)
        except Exception as e:
            print(f"görev kancası hatası: {e!r}")

    bot.before_invoke(once)
    bot.after_invoke(sonra)


def atexit_kaydet():
    import atexit
    atexit.register(lambda: kaydet() if kirli else None)
