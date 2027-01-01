# -*- coding: utf-8 -*-
"""
THEDLAX BOT v1.7 - müzik, DM ve ekstra komutlar modülü

main.py bunu otomatik yükler (v15.py'den sonra). İçindekiler:
  - 🎵 Müzik sistemi : cal, durdur, devam, gec, dur, kuyruk, simdi, ses, dongu, karistir, kuyrukcikar
  - ✉️ DM sistemi    : dm, dmduyuru, dmkapat, dmac
  - 🧩 5 yeni komut  : banner, emojibuyut, askolcer, tersyaz, kanalbilgi

Müzik için gerekenler (requirements.txt'te var): discord.py[voice], yt-dlp, PyNaCl, imageio-ffmpeg
Not: Sunucuda libopus kurulu olmalı (Linux: apt install libopus0). ffmpeg yoksa imageio-ffmpeg kullanılır.
"""
import os
import sys
import re
import json
import time
import shlex
import shutil
import random
import asyncio
import builtins
import hashlib
import platform
import zipfile
import urllib.request
import ctypes.util
from collections import deque
from typing import Union

import discord
from discord import app_commands
from discord.ext import commands

try:
    import yt_dlp
except Exception:
    yt_dlp = None

try:
    import nacl  # noqa: F401
    NACL_VAR = True
except Exception:
    NACL_VAR = False

NO_PING = discord.AllowedMentions.none()
MUZIK_BAKIM = "🔧 Müzik özelliği şu an **bakımda**. Daha sonra tekrar dene!"
DOSYA = "veri_v151.json"

# ----------------------------------------------------------------------
# Ayarlar
# ----------------------------------------------------------------------
KUYRUK_MAX = 50              # Sunucu başına kuyruktaki en fazla şarkı
SARKI_MAX_SN = 3 * 3600      # Bundan uzun videolar çalınmaz
BOSTA_SN = 180               # Çalan yoksa kaç saniye sonra kanaldan çıksın
YALNIZ_SN = 60               # Kanalda kimse kalmazsa kaç saniye sonra çıksın
DM_TOPLU_MAX = 100           # dmduyuru tek seferde en fazla kaç kişiye
PARA_BAS_MAX = 1_000_000_000 # parabas tek seferde en fazla ne kadar basar
DM_ARALIK = 1.5              # dmduyuru'da iki mesaj arası saniye (Discord limiti için)

veri = {"dm_kapali": []}
ARKA = set()


# ----------------------------------------------------------------------
# Veri
# ----------------------------------------------------------------------
def veri_yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            v = json.load(f)
        veri["dm_kapali"] = [int(x) for x in v.get("dm_kapali", [])]
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"v151 verisi okunamadı: {e!r}")


def veri_kaydet():
    gecici = DOSYA + ".tmp"
    try:
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
    except Exception as e:
        print(f"v151 verisi kaydedilemedi: {e!r}")


# ----------------------------------------------------------------------
# Müzik altyapısı
# ----------------------------------------------------------------------
YDL_AYAR = {
    "format": "bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "no_warnings": True,
    "socket_timeout": 30,                 # 12 sn soğuk başlangıçta (JS çözücü + imza) yetmiyordu
    "retries": 2,
    "extractor_retries": 1,
    "source_address": "0.0.0.0",
    "cachedir": os.path.abspath("ytdlp_cache"),   # imza/JS çözücü önbelleği: her aramada yeniden indirilmesin
}
# YouTube veri merkezi IP'lerini engelliyor. Çözümler (hepsi isteğe bağlı, ortam değişkeni ile):
#   YT_COOKIES = cookies.txt içeriği (Netscape biçimi)  ya da  bot klasörüne cookies.txt koy
#   YT_PROXY   = http://kullanici:sifre@host:port   (ev/residential proxy, en kesin çözüm)
# Ayrıca YouTube'a farklı "istemci" kimlikleriyle sırayla denenir; çalışan hatırlanır.
YT_ISTEMCILER = [None, ["tv"], ["android_vr"], ["ios"], ["mweb"], ["web_safari"]]
_iyi_istemci = [None]          # son çalışan istemcinin YT_ISTEMCILER sırası
GUNCEL_DENENDI = [False]


def _cerez_hazirla():
    """YT_COOKIES ortam değişkenindeki çerezleri cookies.txt'ye yazar (dosya yoksa)."""
    ham = os.getenv("YT_COOKIES", "").strip()
    if ham and not os.path.exists("cookies.txt"):
        try:
            with open("cookies.txt", "w", encoding="utf-8") as f:
                f.write(ham.replace("\\n", "\n") + "\n")
        except Exception as e:
            print(f"cookies.txt yazılamadı: {e!r}")


def ytdlp_guncelle():
    """Açılışta yt-dlp'yi arka planda günceller (YouTube sık değiştiği için eski sürüm çalışmaz)."""
    if GUNCEL_DENENDI[0] or os.getenv("YTDLP_GUNCELLE", "1") == "0":
        return
    GUNCEL_DENENDI[0] = True

    def is_():
        import subprocess
        import sys
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-U", "--quiet", "yt-dlp[default]"],
                           timeout=240, capture_output=True)
            print("yt-dlp güncelleme denemesi bitti (etkili olması için bot yeniden başlamalı).")
        except Exception as e:
            print(f"yt-dlp güncellenemedi: {e!r}")
    import threading
    threading.Thread(target=is_, daemon=True).start()


FF_ONCE = "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5"


def ffmpeg_yolu():
    yol = shutil.which("ffmpeg")
    if yol:
        return yol
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def opus_hazirla():
    if discord.opus.is_loaded():
        return True
    adaylar = [ctypes.util.find_library("opus"), "libopus.so.0", "libopus.so",
               "libopus-0.dll", "libopus.0.dylib", "/opt/homebrew/lib/libopus.dylib"]
    for ad in adaylar:
        if not ad:
            continue
        try:
            discord.opus.load_opus(ad)
            if discord.opus.is_loaded():
                return True
        except Exception:
            continue
    return discord.opus.is_loaded()


def muzik_hata():
    """Müzik için eksik bir şey varsa açıklama döndürür, her şey tamamsa None."""
    if yt_dlp is None:
        return "❌ Müzik için `yt-dlp` kurulu değil. `requirements.txt` içindekileri yükle."
    if not NACL_VAR:
        return "❌ Müzik için `PyNaCl` kurulu değil (`discord.py[voice]`)."
    if ffmpeg_yolu() is None:
        return "❌ `ffmpeg` bulunamadı. `imageio-ffmpeg` paketini yükle ya da ffmpeg kur."
    if not opus_hazirla():
        return "❌ `libopus` bulunamadı. Sunucuya kur (Linux: `apt install libopus0`)."
    return None


def sure_str(sn):
    if not sn:
        return "🔴 CANLI"
    sn = int(sn)
    s, d = sn % 60, (sn // 60) % 60
    h = sn // 3600
    return f"{h}:{d:02d}:{s:02d}" if h else f"{d}:{s:02d}"


def ilerleme(gecen, toplam, n=14):
    if not toplam:
        return "🔴 CANLI"
    k = min(int(n * min(gecen / toplam, 1)), n - 1)
    return "▬" * k + "🔘" + "▬" * (n - k - 1)



# ---- JS çalıştırıcı: YouTube artık imza çözmek için deno/node ister. Yoksa bot deno'yu kendisi indirir. ----
DENO_KLASOR = os.path.abspath("deno_bin")
DENO_YOLU = os.path.join(DENO_KLASOR, "deno")


def js_bul():
    """(ad, yol) döner: sistemdeki deno/node ya da botun indirdiği deno. Yoksa None."""
    ozel = os.getenv("JS_YOLU", "").strip()
    if ozel and os.path.exists(ozel):
        return ("deno" if "deno" in os.path.basename(ozel).lower() else "node"), ozel
    for ad in ("deno", "node"):
        yol = shutil.which(ad)
        if yol:
            return ad, yol
    if os.path.exists(DENO_YOLU) and os.access(DENO_YOLU, os.X_OK):
        return "deno", DENO_YOLU
    return None


def deno_indir():
    """Deno'yu GitHub'dan indirir (bir kez, ~45 MB indirme, ~130 MB disk). Başarılıysa True."""
    if not sys.platform.startswith("linux"):
        raise RuntimeError("Otomatik deno kurulumu sadece Linux için")
    mak = platform.machine().lower()
    ad = "deno-aarch64-unknown-linux-gnu.zip" if mak in ("aarch64", "arm64") else "deno-x86_64-unknown-linux-gnu.zip"
    url = f"https://github.com/denoland/deno/releases/latest/download/{ad}"
    os.makedirs(DENO_KLASOR, exist_ok=True)
    zip_yol = os.path.join(DENO_KLASOR, "deno.zip")
    with urllib.request.urlopen(url, timeout=90) as r, open(zip_yol, "wb") as f:
        while True:
            parca = r.read(1 << 20)
            if not parca:
                break
            f.write(parca)
    with zipfile.ZipFile(zip_yol) as z:
        z.extract("deno", DENO_KLASOR)
    os.chmod(DENO_YOLU, 0o755)
    os.remove(zip_yol)
    return True


def _ydl_ayar(istemci=None, cerez=True):
    ayar = dict(YDL_AYAR)
    if cerez and os.path.exists("cookies.txt"):
        ayar["cookiefile"] = "cookies.txt"
    proxy = os.getenv("YT_PROXY", "").strip()
    if proxy:
        ayar["proxy"] = proxy
        ayar.pop("source_address", None)
    if istemci:
        ayar["extractor_args"] = {"youtube": {"player_client": list(istemci)}}
    js = js_bul()
    if js:
        ayar["js_runtimes"] = {js[0]: {"path": js[1]}}      # YouTube imza çözümü için JS çalıştırıcı
        ayar["remote_components"] = ["ejs:github"]          # imza/n-challenge çözücü betiği (yeni yt-dlp için şart)
    return ayar


def _bilgi_al(hedef, ayar):
    with yt_dlp.YoutubeDL(ayar) as ydl:
        return ydl.extract_info(hedef, download=False)


def _youtube(hedef):
    """YouTube'u farklı istemcilerle sırayla dener. Başarısız olursa son hatayı fırlatır."""
    sira = list(range(len(YT_ISTEMCILER)))
    if _iyi_istemci[0] in sira:                        # önce en son çalışan
        sira.remove(_iyi_istemci[0])
        sira.insert(0, _iyi_istemci[0])
    son = None
    bas = time.time()
    for i in sira:
        if son is not None and time.time() - bas > 70:      # 6 istemci x 25 sn = dakikalarca beklemesin
            print("YouTube: toplam süre sınırı aşıldı, kalan istemciler denenmedi")
            break
        try:
            t_i = time.time()
            b = _bilgi_al(hedef, _ydl_ayar(YT_ISTEMCILER[i]))
            if b is not None and b.get("entries"):
                b = next((e for e in b["entries"] if e), None)
            if b is not None and b.get("url"):
                _iyi_istemci[0] = i
                print(f"YouTube istemci {YT_ISTEMCILER[i]} başarılı: {time.time() - t_i:.1f} sn")
                return b
            son = ValueError("Ses akışı bulunamadı")
        except Exception as e:
            son = e
            mesaj = re.sub(r"\x1b\[[0-9;]*m", "", str(e))
            print(f"YouTube istemci {YT_ISTEMCILER[i]} başarısız: {mesaj[:200]}")
            kucuk = mesaj.lower()
            if "format is not available" in kucuk or "no video formats" in kucuk:
                continue                                # istemci format veremedi -> sıradaki istemciyi dene
            if "video unavailable" in kucuk or "private video" in kucuk or "has been removed" in kucuk:
                break                                   # video gerçekten yok, istemci değiştirmek fayda etmez
    # Hepsi "format yok" dediyse çerezler bayatlamış olabilir: çerezsiz bir kez daha dene
    if son is not None and os.path.exists("cookies.txt") and "format" in str(son).lower():
        for i in (0, 1, 2):
            try:
                b = _bilgi_al(hedef, _ydl_ayar(YT_ISTEMCILER[i], cerez=False))
                if b is not None and b.get("entries"):
                    b = next((e for e in b["entries"] if e), None)
                if b is not None and b.get("url"):
                    _iyi_istemci[0] = i
                    print("YouTube çerezsiz çalıştı: cookies.txt bayat olabilir, yenile.")
                    return b
            except Exception as e:
                son = e
    raise son if son else ValueError("YouTube sonuç vermedi")


def _soundcloud(sorgu):
    """SoundCloud'da arar; 30 sn'lik 'önizleme' parçalarını ve çok kısa sonuçları eler."""
    b = _bilgi_al(f"scsearch8:{sorgu}", _ydl_ayar())
    girisler = [e for e in (b.get("entries") or []) if e]
    iyi = [e for e in girisler
           if (e.get("duration") or 0) >= 90 and "preview" not in (e.get("url") or "").lower()
           and "snipped" not in (e.get("title") or "").lower()]
    sec = (iyi or girisler or [None])[0]
    if sec is None:
        raise ValueError("SoundCloud'da sonuç yok")
    if not sec.get("url"):                              # arama sonucu düz olabilir, tam bilgiyi al
        sec = _bilgi_al(sec.get("webpage_url") or sec.get("original_url"), _ydl_ayar())
    return sec


AUDIUS = "https://api.audius.co/v1"


def _audius_json(yol):
    import urllib.parse
    ayirac = "&" if "?" in yol else "?"
    req = urllib.request.Request(f"{AUDIUS}{yol}{ayirac}app_name=thedlaxbot", headers={"User-Agent": "thedlaxbot/5"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _audius_bilgi(t):
    kapak = (t.get("artwork") or {})
    return {
        "baslik": f"{t.get('title') or 'Bilinmeyen'} - {(t.get('user') or {}).get('name') or ''}".strip(" -"),
        "sayfa": "https://audius.co" + (t.get("permalink") or ""),
        "sure": t.get("duration") or 0,
        "canli": False,
        "kucuk": kapak.get("480x480") or kapak.get("150x150"),
        "stream": f"{AUDIUS}/tracks/{t['id']}/stream?app_name=thedlaxbot",
        "basliklar": {},
    }


def _audius(sorgu):
    """Audius'ta arar (YouTube/SoundCloud hosting IP'sini engelliyor, Audius engellemiyor)."""
    import urllib.parse
    d = _audius_json("/tracks/search?limit=8&query=" + urllib.parse.quote(sorgu))
    liste = [t for t in (d.get("data") or []) if t.get("id") and not t.get("is_delete") and t.get("is_streamable", True)]
    if not liste:
        raise ValueError("Audius'ta sonuç yok")
    liste.sort(key=lambda t: -(t.get("play_count") or 0))
    iyi = [t for t in liste if (t.get("duration") or 0) >= 60] or liste
    return _audius_bilgi(iyi[0])


def _audius_link(url):
    import urllib.parse
    d = _audius_json("/resolve?url=" + urllib.parse.quote(url, safe=""))
    t = d.get("data")
    if not t or not t.get("id"):
        raise ValueError("Audius linki çözülemedi")
    return _audius_bilgi(t)


DENO_DENENDI = [False]


def _cozumle(sorgu):
    """Asıl çözümleme. İçeride oluşan ağ zaman aşımları asyncio.TimeoutError ile karışmasın diye
    (Python 3.11+ ikisi aynı sınıf) burada gerçek hataya çevrilir; böylece sebep ekranda görünür."""
    t0 = time.time()
    try:
        r = _cozumle_ic(sorgu)
        print(f"Müzik çözümleme tamam: {time.time() - t0:.1f} sn")
        return r
    except TimeoutError as e:
        print(f"Müzik çözümleme ağ zaman aşımı ({time.time() - t0:.1f} sn): {e!r}")
        raise RuntimeError(f"Bağlantı zaman aşımına uğradı ({time.time() - t0:.0f} sn), tekrar dene: {e}")


def _cozumle_ic(sorgu):
    _cerez_hazirla()
    if js_bul() is None and not DENO_DENENDI[0]:           # "Requested format is not available" çoğunlukla JS yokluğundandır
        DENO_DENENDI[0] = True
        try:
            deno_indir()
            print("Deno otomatik kuruldu.")
        except Exception as e:
            print(f"Deno otomatik kurulamadı: {e!r}")
    link = bool(re.match(r"https?://", sorgu))
    b = None
    if link and "audius.co" in sorgu:
        return _audius_link(sorgu)
    if not link:
        try:
            return _audius(sorgu)
        except Exception as e:
            print(f"Audius araması başarısız: {str(e)[:150]}")
    if link:
        if "soundcloud.com" in sorgu:
            b = _bilgi_al(sorgu, _ydl_ayar())
        else:
            b = _youtube(sorgu) if re.search(r"youtu\.?be", sorgu) else _bilgi_al(sorgu, _ydl_ayar())
    else:
        try:
            b = _soundcloud(sorgu)                       # önce SoundCloud (YouTube hosting IP'sini engelliyor)
        except Exception as e:
            print(f"SoundCloud araması başarısız, YouTube deneniyor: {str(e)[:200]}")
            if not os.path.exists("cookies.txt") and not os.getenv("YT_PROXY", "").strip():
                raise RuntimeError("Bu isimle şarkı bulunamadı (kaynak: Audius). Başka bir isim dene.")
            try:
                b = _youtube(f"ytsearch1:{sorgu}")
            except Exception as e2:
                raise RuntimeError(f"SoundCloud: {str(e)[:100]} | YouTube: {str(e2)[:100]}")
    if b is not None and b.get("entries"):
        b = next((e for e in b["entries"] if e), None)
    if b is None:
        raise ValueError("Sonuç bulunamadı")
    stream = b.get("url")
    if not stream:
        raise ValueError("Ses akışı bulunamadı")
    return {
        "baslik": b.get("title") or "Bilinmeyen",
        "sayfa": b.get("webpage_url") or sorgu,
        "sure": b.get("duration") or 0,
        "canli": bool(b.get("is_live")),
        "kucuk": b.get("thumbnail"),
        "stream": stream,
        "basliklar": b.get("http_headers") or {},
    }


import concurrent.futures as _cf
_MUZIK_HAVUZ = _cf.ThreadPoolExecutor(max_workers=4, thread_name_prefix="muzik")   # takılan aramalar botun geri kalanını tıkamasın
_COZUM_ONBELLEK = {}
_ISINMA = [False]


async def cozumle(sorgu):
    anahtar = sorgu.strip().lower()
    hit = _COZUM_ONBELLEK.get(anahtar)
    if hit and time.time() - hit[0] < 1800:                 # aynı şarkı 30 dk içinde anında gelir
        return dict(hit[1])
    dongu = asyncio.get_running_loop()
    sonuc = await asyncio.wait_for(dongu.run_in_executor(_MUZIK_HAVUZ, _cozumle, sorgu), timeout=150)
    if len(_COZUM_ONBELLEK) >= 200:
        _COZUM_ONBELLEK.pop(next(iter(_COZUM_ONBELLEK)))
    _COZUM_ONBELLEK[anahtar] = (time.time(), sonuc)
    return dict(sonuc)


class Sarki:
    __slots__ = ("baslik", "sayfa", "sure", "kucuk", "ekleyen", "stream", "stream_zaman", "basliklar")

    def __init__(self, bilgi, ekleyen):
        self.baslik = bilgi["baslik"]
        self.sayfa = bilgi["sayfa"]
        self.sure = bilgi["sure"]
        self.kucuk = bilgi["kucuk"]
        self.stream = bilgi["stream"]
        self.basliklar = bilgi.get("basliklar") or {}
        self.stream_zaman = time.time()
        self.ekleyen = ekleyen


DONGU_ADI = {"kapali": "Kapalı", "sarki": "🔂 Şarkı", "kuyruk": "🔁 Kuyruk"}


class MuzikView(discord.ui.View):
    def __init__(self, o):
        super().__init__(timeout=None)
        self.o = o

    async def interaction_check(self, it):
        vc = it.guild.voice_client if it.guild else None
        if vc is None or getattr(it.user, "voice", None) is None or it.user.voice.channel != vc.channel:
            await it.response.send_message("❌ Benimle aynı ses kanalında olmalısın.", ephemeral=True)
            return False
        return True

    async def yenile(self, it):
        """Butona basınca paneli yerinde günceller."""
        if self.o.simdi is None:
            return await it.response.send_message("Şu an çalan bir şey yok.", ephemeral=True)
        await it.response.edit_message(embed=self.o.np_embed(self.o.simdi), view=self)

    @discord.ui.button(emoji="⏯️", label="Duraklat", style=discord.ButtonStyle.primary, row=0)
    async def b_duraklat(self, it, btn):
        vc = it.guild.voice_client
        if vc.is_paused():
            self.o.devam_et()
        elif vc.is_playing():
            self.o.duraklat()
        await self.yenile(it)

    @discord.ui.button(emoji="⏭️", label="Geç", style=discord.ButtonStyle.secondary, row=0)
    async def b_gec(self, it, btn):
        if self.o.gec():
            await it.response.send_message("⏭️ Geçildi.", ephemeral=True)
        else:
            await it.response.send_message("Şu an çalan bir şey yok.", ephemeral=True)

    @discord.ui.button(emoji="⏹️", label="Durdur", style=discord.ButtonStyle.danger, row=0)
    async def b_dur(self, it, btn):
        await it.response.send_message("⏹️ Müzik durduruldu, kanaldan ayrılıyorum.", ephemeral=True)
        await self.o.hepsini_durdur()

    @discord.ui.button(emoji="🔉", style=discord.ButtonStyle.secondary, row=1)
    async def b_ses_az(self, it, btn):
        self.o.ses_ayarla(max(0, int(self.o.ses * 100) - 10))
        await self.yenile(it)

    @discord.ui.button(emoji="🔊", style=discord.ButtonStyle.secondary, row=1)
    async def b_ses_cok(self, it, btn):
        self.o.ses_ayarla(min(200, int(self.o.ses * 100) + 10))
        await self.yenile(it)

    @discord.ui.button(emoji="🔁", style=discord.ButtonStyle.secondary, row=1)
    async def b_dongu(self, it, btn):
        sira = ["kapali", "sarki", "kuyruk"]
        self.o.dongu = sira[(sira.index(self.o.dongu) + 1) % 3]
        await self.yenile(it)

    @discord.ui.button(emoji="🔀", style=discord.ButtonStyle.secondary, row=1)
    async def b_karistir(self, it, btn):
        liste = list(self.o.kuyruk)
        random.shuffle(liste)
        self.o.kuyruk = deque(liste)
        await self.yenile(it)

    @discord.ui.button(emoji="📜", label="Sıra", style=discord.ButtonStyle.secondary, row=1)
    async def b_sira(self, it, btn):
        if not self.o.kuyruk:
            return await it.response.send_message("📭 Sırada şarkı yok.", ephemeral=True)
        satirlar = [f"`{i}.` {discord.utils.escape_markdown(x.baslik)[:60]} • {sure_str(x.sure)}"
                    for i, x in enumerate(list(self.o.kuyruk)[:10], 1)]
        ek = f"\n… ve {len(self.o.kuyruk) - 10} şarkı daha" if len(self.o.kuyruk) > 10 else ""
        await it.response.send_message("📜 **Sıradakiler**\n" + "\n".join(satirlar) + ek, ephemeral=True)


class Oynatici:
    """Her sunucu için ayrı müzik oynatıcı (kuyruk, ses seviyesi, döngü)."""

    def __init__(self, cog, guild):
        self.cog = cog
        self.guild = guild
        self.kuyruk = deque()
        self.simdi = None
        self.ses = 0.5
        self.dongu = "kapali"          # kapali / sarki / kuyruk
        self.kanal = None              # bildirimlerin gideceği metin kanalı
        self.baslangic = 0.0
        self.durak_zaman = None
        self.duraklama = 0.0
        self.atla = False
        self.np_mesaj = None
        self.np_view = None
        self.bosta = None
        self.kilit = asyncio.Lock()

    # ---------------- Süre takibi ----------------
    def gecen(self):
        if not self.simdi:
            return 0
        son = self.durak_zaman or time.time()
        return max(0, son - self.baslangic - self.duraklama)

    # ---------------- Kontroller ----------------
    def duraklat(self):
        vc = self.guild.voice_client
        if vc and vc.is_playing():
            vc.pause()
            self.durak_zaman = time.time()

    def devam_et(self):
        vc = self.guild.voice_client
        if vc and vc.is_paused():
            vc.resume()
            if self.durak_zaman:
                self.duraklama += time.time() - self.durak_zaman
            self.durak_zaman = None

    def gec(self):
        vc = self.guild.voice_client
        if vc and (vc.is_playing() or vc.is_paused()):
            self.atla = True
            if vc.is_paused():
                self.devam_et()
            vc.stop()
            return True
        return False

    def ses_ayarla(self, yuzde):
        self.ses = yuzde / 100
        vc = self.guild.voice_client
        if vc and vc.source is not None and hasattr(vc.source, "volume"):
            vc.source.volume = self.ses

    async def hepsini_durdur(self):
        self.kuyruk.clear()
        self.simdi = None
        self.dongu = "kapali"
        vc = self.guild.voice_client
        if vc is not None:
            try:
                await vc.disconnect()
            except Exception:
                pass
        await self.temizle()

    # ---------------- Yardımcılar ----------------
    async def yaz(self, metin=None, **kw):
        if self.kanal is None:
            return None
        try:
            return await self.kanal.send(metin, allowed_mentions=NO_PING, **kw)
        except discord.HTTPException:
            return None

    async def np_temizle(self):
        if self.np_view is not None:
            self.np_view.stop()
            self.np_view = None
        if self.np_mesaj is not None:
            try:
                await self.np_mesaj.edit(view=None)
            except discord.HTTPException:
                pass
            self.np_mesaj = None

    def bosta_iptal(self):
        if self.bosta is not None:
            self.bosta.cancel()
            self.bosta = None

    async def temizle(self):
        self.bosta_iptal()
        self.simdi = None
        await self.np_temizle()

    def bosta_baslat(self):
        self.bosta_iptal()
        self.bosta = asyncio.create_task(self._bosta_bekle())

    async def _bosta_bekle(self):
        try:
            await asyncio.sleep(BOSTA_SN)
        except asyncio.CancelledError:
            return
        vc = self.guild.voice_client
        if str(self.guild.id) in getattr(builtins, "nobet", {}):
            return
        if vc and vc.is_connected() and not vc.is_playing() and not vc.is_paused() and not self.kuyruk:
            await self.yaz("👋 Uzun süredir çalan bir şey olmadığı için kanaldan ayrıldım.")
            try:
                await vc.disconnect()
            except Exception:
                pass

    # ---------------- Çalma ----------------
    async def kaynak(self, s):
        sabit = (s.basliklar or {}).get("_sabit")                # v2.7 şablon müzik: radyo / yerel dosya
        if not sabit and (not s.stream or time.time() - s.stream_zaman > 300):   # akış linkleri süresi dolar, yenile
            bilgi = await cozumle(s.sayfa)
            s.stream = bilgi["stream"]
            s.basliklar = bilgi.get("basliklar") or {}
            s.stream_zaman = time.time()
        once = "" if (s.basliklar or {}).get("_yerel") else FF_ONCE
        if s.basliklar and not sabit:                            # bazı akışlar tarayıcı başlığı ister
            ham = "".join(f"{k}: {v}\r\n" for k, v in s.basliklar.items()
                          if k.lower() in ("user-agent", "referer", "origin", "accept-language"))
            if ham:
                once += " -headers " + shlex.quote(ham)
        src = discord.FFmpegPCMAudio(
            s.stream, executable=ffmpeg_yolu(), before_options=once, options="-vn")
        return discord.PCMVolumeTransformer(src, volume=self.ses)

    def bitti(self, hata):
        if hata:
            print(f"Müzik oynatma hatası: {hata!r}")
        asyncio.run_coroutine_threadsafe(self.sonraki(), self.cog.bot.loop)

    async def sonraki(self):
        async with self.kilit:
            vc = self.guild.voice_client
            if vc is None or not vc.is_connected():
                await self.temizle()
                self.kuyruk.clear()
                return
            if vc.is_playing() or vc.is_paused():
                return
            while True:
                if self.simdi and self.dongu == "sarki" and not self.atla:
                    sarki = self.simdi
                else:
                    if self.simdi and self.dongu == "kuyruk":
                        self.kuyruk.append(self.simdi)
                    sarki = self.kuyruk.popleft() if self.kuyruk else None
                self.atla = False
                self.simdi = sarki
                if sarki is None:
                    await self.np_temizle()
                    self.bosta_baslat()
                    return
                try:
                    src = await self.kaynak(sarki)
                except Exception as e:
                    print(f"Şarkı açılamadı: {e!r}")
                    await self.yaz(f"❌ **{discord.utils.escape_markdown(sarki.baslik)}** çalınamadı, sıradakine geçiyorum.")
                    self.simdi = None
                    continue
                self.bosta_iptal()
                self.baslangic = time.time()
                self.duraklama = 0.0
                self.durak_zaman = None
                if getattr(vc.source, "nobet", False):
                    vc.stop()                    # 7/24 sesi susturup şarkıyı çal
                vc.play(src, after=self.bitti)
                await self.np_gonder(sarki)
                return

    def np_embed(self, s):
        vc = self.guild.voice_client
        durum = "⏸️ Duraklatıldı" if vc is not None and vc.is_paused() else "▶️ Çalıyor"
        gecen = self.gecen()
        zaman = f"`{sure_str(gecen)}` {ilerleme(gecen, s.sure)} `{sure_str(s.sure)}`" if s.sure else "🔴 **CANLI YAYIN**"
        e = discord.Embed(
            title=f"🎶 {durum}",
            description=f"### [{discord.utils.escape_markdown(s.baslik)}]({s.sayfa})\n{zaman}",
            color=discord.Color.from_rgb(88, 101, 242) if durum.startswith("▶") else discord.Color.orange(),
        )
        e.add_field(name="👤 Ekleyen", value=s.ekleyen.mention, inline=True)
        e.add_field(name="🔊 Ses", value=f"%{int(self.ses * 100)}", inline=True)
        e.add_field(name="🔁 Döngü", value=DONGU_ADI[self.dongu], inline=True)
        if self.kuyruk:
            siradaki = discord.utils.escape_markdown(self.kuyruk[0].baslik)[:50]
            e.add_field(name=f"⏭️ Sıradaki ({len(self.kuyruk)} şarkı)", value=siradaki, inline=False)
        if s.kucuk:
            e.set_image(url=s.kucuk)
        e.set_footer(text="Kontroller aşağıda • Aynı ses kanalında olmalısın")
        return e

    async def np_gonder(self, s):
        await self.np_temizle()
        self.np_view = MuzikView(self)
        self.np_mesaj = await self.yaz(embed=self.np_embed(s), view=self.np_view)


class Onay(discord.ui.View):
    def __init__(self, yazar_id):
        super().__init__(timeout=60)
        self.yazar_id = yazar_id
        self.sonuc = False

    async def interaction_check(self, it):
        if it.user.id == self.yazar_id:
            return True
        await it.response.send_message("Bu onay sana ait değil.", ephemeral=True)
        return False

    @discord.ui.button(label="Gönder", emoji="📨", style=discord.ButtonStyle.success)
    async def evet(self, it, btn):
        self.sonuc = True
        self.stop()
        await it.response.edit_message(content="📨 Gönderiliyor...", embed=None, view=None)

    @discord.ui.button(label="İptal", style=discord.ButtonStyle.danger)
    async def hayir(self, it, btn):
        self.stop()
        await it.response.edit_message(content="❎ İptal edildi.", embed=None, view=None)


# ----------------------------------------------------------------------
# Yardım satırları (/help menüsüne eklenir)
# ----------------------------------------------------------------------
YARDIM = {
    "🎵 Müzik": [
        "`cal <şarkı adı / link>` Şarkı çal ya da kuyruğa ekle (ses kanalında olmalısın)",
        "`durdur` / `devam` Duraklat / devam ettir",
        "`gec` Şarkıyı geç",
        "`dur` Müziği bitir ve kanaldan çık",
        "`kuyruk [sayfa]` Sıradaki şarkılar",
        "`simdi` Çalan şarkı ve süre çubuğu",
        "`ses [1-100]` Ses seviyesi",
        "`dongu [kapali/sarki/kuyruk]` Döngü modu",
        "`karistir` Kuyruğu karıştır",
        "`kuyrukcikar <sıra>` Kuyruktan şarkı çıkar",
        "`jskur` JS çalıştırıcıyı kur  •  `muzikdurum` YouTube engeli var mı test et (Sunucuyu Yönet)",
        "Çalan şarkının mesajındaki butonlarla da yönetebilirsin ⏯️ ⏭️ 🔁 ⏹️",
    ],
    "✉️ DM": [
        "`dm @kişi <mesaj>` Botla özelden mesaj gönder (Mesajları Yönet)",
        "`dmduyuru @rol <mesaj>` Roldeki herkese özelden duyuru (Yönetici, onaylı)",
        "`dmkapat` Sunucudan DM almayı kapat",
        "`dmac` DM almayı tekrar aç",
    ],
    "🧩 Ekstra": [
        "`banner [@kişi]` Profil banner'ı",
        "`emojibuyut <emoji>` Sunucu emojisini büyüt",
        "`askolcer @kişi` Aşk ölçer 💘",
        "`tersyaz <metin>` Yazıyı ters çevir",
        "`kanalbilgi [#kanal]` Kanal bilgisi",
        "`parabas @kişi <miktar>` Birinin cüzdanına para bas (sadece bot sahibi)",
    ],
}


# ----------------------------------------------------------------------
# Komutlar
# ----------------------------------------------------------------------
class V151(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.oynaticilar = {}

    def oynatici(self, guild):
        o = self.oynaticilar.get(guild.id)
        if o is None:
            o = self.oynaticilar[guild.id] = Oynatici(self, guild)
        return o

    @staticmethod
    def ayni_kanal_hata(ctx):
        vc = ctx.guild.voice_client
        if vc is None:
            return "❌ Şu an bir ses kanalında değilim."
        if ctx.author.voice is None or ctx.author.voice.channel != vc.channel:
            return "❌ Benimle aynı ses kanalında olmalısın."
        return None

    def cog_unload(self):
        for o in self.oynaticilar.values():
            o.bosta_iptal()

    # ================= 🎵 Müzik =================
    @commands.hybrid_command(name="cal", aliases=["çal", "play", "p"], usage="<şarkı adı ya da link>")
    @app_commands.describe(sorgu="Şarkı adı ya da YouTube linki")
    @commands.guild_only()
    async def cal(self, ctx, *, sorgu: str):
        """Şarkı çal ya da kuyruğa ekle"""
        hata = muzik_hata()
        if hata:
            return await ctx.send(hata)
        if ctx.author.voice is None or ctx.author.voice.channel is None:
            return await ctx.send("❌ Önce bir ses kanalına gir.")
        kanal = ctx.author.voice.channel
        o = self.oynatici(ctx.guild)
        if len(o.kuyruk) >= KUYRUK_MAX:
            return await ctx.send(f"❌ Kuyruk dolu (en fazla {KUYRUK_MAX} şarkı).")
        vc = ctx.guild.voice_client
        if vc is not None and vc.channel != kanal and (vc.is_playing() or vc.is_paused()):
            return await ctx.send("❌ Ben başka bir ses kanalında çalıyorum, o kanala gel.")
        if ctx.interaction is not None and not ctx.interaction.response.is_done():
            await ctx.defer()
        mesaj = await ctx.send(f"🔎 Aranıyor: **{discord.utils.escape_markdown(sorgu[:80])}**", allowed_mentions=NO_PING)
        try:
            bilgi = await cozumle(sorgu.strip())
        except Exception as e:
            ham = re.sub(r"\x1b\[[0-9;]*m", "", str(e)) or "zaman aşımı"
            return await mesaj.edit(content=f"❌ Şarkı bulunamadı ya da açılamadı: `{ham[:180]}`\nBaşka bir isim ya da link dene.")
        if not bilgi["canli"] and bilgi["sure"] > SARKI_MAX_SN:
            return await mesaj.edit(content=f"❌ Bu video çok uzun (en fazla {SARKI_MAX_SN // 3600} saat).")
        s = Sarki(bilgi, ctx.author)
        o.kanal = ctx.channel
        try:
            if vc is None or not vc.is_connected():
                vc = await kanal.connect(self_deaf=True)
            elif vc.channel != kanal:
                await vc.move_to(kanal)
        except Exception as e:
            return await mesaj.edit(content=f"❌ Ses kanalına giremedim: `{str(e)[:150]}` (izinleri kontrol et)")
        o.kuyruk.append(s)
        bos = not (vc.is_playing() or vc.is_paused())
        ad = discord.utils.escape_markdown(s.baslik)[:90]
        if bos:
            await mesaj.edit(content=f"✅ Çalınıyor: **{ad}**")
            await o.sonraki()
        else:
            await mesaj.edit(content=f"➕ Kuyruğa eklendi (**{len(o.kuyruk)}.** sırada): **{ad}**")

    @commands.hybrid_command(name="durdur", aliases=["pause", "duraklat"])
    @commands.guild_only()
    async def durdur(self, ctx):
        """Müziği duraklat"""
        h = self.ayni_kanal_hata(ctx)
        if h:
            return await ctx.send(h)
        self.oynatici(ctx.guild).duraklat()
        await ctx.send("⏸️ Duraklatıldı.")

    @commands.hybrid_command(name="devam", aliases=["resume", "surdur"])
    @commands.guild_only()
    async def devam(self, ctx):
        """Duraklatılan müziği devam ettir"""
        h = self.ayni_kanal_hata(ctx)
        if h:
            return await ctx.send(h)
        self.oynatici(ctx.guild).devam_et()
        await ctx.send("▶️ Devam ediyor.")

    @commands.hybrid_command(name="gec", aliases=["geç", "skip", "s"])
    @commands.guild_only()
    async def gec(self, ctx):
        """Şarkıyı geç"""
        h = self.ayni_kanal_hata(ctx)
        if h:
            return await ctx.send(h)
        if self.oynatici(ctx.guild).gec():
            await ctx.send("⏭️ Geçildi.")
        else:
            await ctx.send("Şu an çalan bir şey yok.")

    @commands.hybrid_command(name="dur", aliases=["stop", "ayril", "ayrıl", "leave"])
    @commands.guild_only()
    async def dur(self, ctx):
        """Müziği bitir, kuyruğu temizle ve kanaldan çık"""
        h = self.ayni_kanal_hata(ctx)
        if h:
            return await ctx.send(h)
        await self.oynatici(ctx.guild).hepsini_durdur()
        await ctx.send("⏹️ Müzik durduruldu, kanaldan ayrıldım.")

    @commands.hybrid_command(name="kuyruk", aliases=["queue", "q"], usage="[sayfa]")
    @app_commands.describe(sayfa="Sayfa numarası")
    @commands.guild_only()
    async def kuyruk(self, ctx, sayfa: int = 1):
        """Sıradaki şarkıları göster"""
        o = self.oynatici(ctx.guild)
        if not o.simdi and not o.kuyruk:
            return await ctx.send("📭 Kuyruk boş. `td!cal <şarkı>` ile ekle.")
        liste = list(o.kuyruk)
        sayfa = max(1, sayfa)
        bas = (sayfa - 1) * 10
        satir = [f"`{bas + i}.` {discord.utils.escape_markdown(x.baslik)[:60]} • {sure_str(x.sure)}"
                 for i, x in enumerate(liste[bas:bas + 10], 1)]
        e = discord.Embed(title="📜 Müzik kuyruğu", color=0xF1C40F)
        if o.simdi:
            e.add_field(name="🎶 Şimdi", value=discord.utils.escape_markdown(o.simdi.baslik)[:100], inline=False)
        e.description = "\n".join(satir) or "Bu sayfada şarkı yok."
        e.set_footer(text=f"Sayfa {sayfa}/{max(1, (len(liste) + 9) // 10)} • {len(liste)} şarkı sırada")
        await ctx.send(embed=e)

    @commands.hybrid_command(name="simdi", aliases=["np", "calan", "çalan"])
    @commands.guild_only()
    async def simdi(self, ctx):
        """Çalan şarkıyı göster"""
        o = self.oynatici(ctx.guild)
        if not o.simdi:
            return await ctx.send("Şu an çalan bir şey yok.")
        await ctx.send(embed=o.np_embed(o.simdi))

    @commands.hybrid_command(name="ses", aliases=["volume", "vol"], usage="[1-100]")
    @app_commands.describe(deger="Ses seviyesi (1-100), boşsa mevcut seviye gösterilir")
    @commands.guild_only()
    async def ses(self, ctx, deger: int = None):
        """Ses seviyesini ayarla"""
        o = self.oynatici(ctx.guild)
        if deger is None:
            return await ctx.send(f"🔊 Ses seviyesi: **%{int(o.ses * 100)}**")
        h = self.ayni_kanal_hata(ctx)
        if h:
            return await ctx.send(h)
        if not 1 <= deger <= 100:
            return await ctx.send("❌ 1 ile 100 arasında bir sayı yaz.")
        o.ses_ayarla(deger)
        await ctx.send(f"🔊 Ses **%{deger}** yapıldı.")

    @commands.hybrid_command(name="dongu", aliases=["döngü", "loop"], usage="[kapali/sarki/kuyruk]")
    @app_commands.describe(mod="Döngü modu (boşsa sıradaki moda geçer)")
    @app_commands.choices(mod=[
        app_commands.Choice(name="Kapalı", value="kapali"),
        app_commands.Choice(name="Şarkı", value="sarki"),
        app_commands.Choice(name="Kuyruk", value="kuyruk"),
    ])
    @commands.guild_only()
    async def dongu(self, ctx, mod: str = None):
        """Döngü modunu ayarla"""
        o = self.oynatici(ctx.guild)
        sira = ["kapali", "sarki", "kuyruk"]
        mod = (mod or "").lower().replace("ı", "i").replace("ş", "s")
        o.dongu = mod if mod in sira else sira[(sira.index(o.dongu) + 1) % 3]
        await ctx.send(f"🔁 Döngü: **{DONGU_ADI[o.dongu]}**")

    @commands.hybrid_command(name="karistir", aliases=["karıştır", "shuffle"])
    @commands.guild_only()
    async def karistir(self, ctx):
        """Kuyruğu karıştır"""
        h = self.ayni_kanal_hata(ctx)
        if h:
            return await ctx.send(h)
        o = self.oynatici(ctx.guild)
        liste = list(o.kuyruk)
        random.shuffle(liste)
        o.kuyruk = deque(liste)
        await ctx.send("🔀 Kuyruk karıştırıldı.")

    @commands.hybrid_command(name="kuyrukcikar", aliases=["kuyrukçıkar", "remove"], usage="<sıra>")
    @commands.guild_only()
    async def kuyrukcikar(self, ctx, sira: int):
        """Kuyruktan şarkı çıkar"""
        h = self.ayni_kanal_hata(ctx)
        if h:
            return await ctx.send(h)
        o = self.oynatici(ctx.guild)
        if not 1 <= sira <= len(o.kuyruk):
            return await ctx.send("❌ Geçersiz sıra numarası. `td!kuyruk` ile bak.")
        liste = list(o.kuyruk)
        gidenler = liste.pop(sira - 1)
        o.kuyruk = deque(liste)
        await ctx.send(f"🗑️ Kuyruktan çıkarıldı: **{discord.utils.escape_markdown(gidenler.baslik)[:90]}**", allowed_mentions=NO_PING)

    @commands.hybrid_command(name="jskur")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def jskur(self, ctx):
        """YouTube için gereken JS çalıştırıcıyı (deno) indirip kurar (yetkili)"""
        if js_bul() is not None:
            return await ctx.send(f"✅ JS çalıştırıcı zaten kurulu: `{js_bul()[0]}`")
        m = await ctx.send("⏳ Deno indiriliyor...")
        try:
            await asyncio.get_running_loop().run_in_executor(None, deno_indir)
            await m.edit(content="✅ Deno kuruldu.")
        except Exception as e:
            await m.edit(content=f"❌ Kurulamadı: `{str(e)[:150]}`")

    @commands.Cog.listener()
    async def on_ready(self):
        """Bot açılınca bir kez sahte arama yapar: JS çözücü ve önbellek hazır olsun, ilk gerçek şarkı hızlı gelsin."""
        if _ISINMA[0]:
            return
        _ISINMA[0] = True

        async def isin():
            t0 = time.perf_counter()
            try:
                await asyncio.wait_for(asyncio.get_running_loop().run_in_executor(_MUZIK_HAVUZ, _audius, "test"), 150)
                print(f"Müzik ısınma tamam: {time.perf_counter() - t0:.1f} sn")
            except Exception as e:
                print(f"Müzik ısınma başarısız: {str(e)[:200]}")
        self._isinma_gorevi = asyncio.create_task(isin())

    @commands.hybrid_command(name="muzikdurum", aliases=["muziktest"])
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def muzikdurum(self, ctx):
        """Müzik sisteminin durumunu ve YouTube engelini test et (yetkili)"""
        e = discord.Embed(title="🎵 Müzik durumu", color=0xF1C40F)
        e.add_field(name="Eksik", value=muzik_hata() or "✅ Yok", inline=False)
        js = js_bul()
        e.add_field(name="JS çalıştırıcı", value=js[0] if js else "❌ yok", inline=True)
        e.add_field(name="yt-dlp", value=getattr(getattr(yt_dlp, "version", None), "__version__", "?") if yt_dlp else "❌", inline=True)
        m = await ctx.send(embed=e)
        try:
            t0 = time.time()
            await asyncio.wait_for(cozumle("test"), 100)
            e.add_field(name="Arama testi", value=f"✅ {time.time() - t0:.1f} sn", inline=False)
        except Exception as ex:
            e.add_field(name="Arama testi", value=f"❌ {str(ex)[:200] or 'zaman aşımı'}", inline=False)
        await m.edit(embed=e)

    # ---- Müzik olayları: kanalda kimse kalmazsa / bot atılırsa ----
    @commands.Cog.listener()
    async def on_voice_state_update(self, uye, before, after):
        guild = uye.guild
        if self.bot.user is not None and uye.id == self.bot.user.id and after.channel is None:
            o = self.oynaticilar.pop(guild.id, None)
            if o is not None:
                o.kuyruk.clear()
                await o.temizle()
            return
        vc = guild.voice_client
        if vc is None or uye.bot or str(guild.id) in getattr(builtins, "nobet", {}):
            return
        if before.channel == vc.channel and after.channel != vc.channel:
            if any(not m.bot for m in vc.channel.members):
                return
            await asyncio.sleep(YALNIZ_SN)
            vc = guild.voice_client
            if vc is not None and vc.is_connected() and not any(not m.bot for m in vc.channel.members):
                o = self.oynaticilar.get(guild.id)
                if o is not None:
                    await o.yaz("👋 Kanalda kimse kalmadığı için ayrıldım.")
                try:
                    await vc.disconnect()
                except Exception:
                    pass

    # ================= ✉️ DM =================
    # ---- hazır müzik / radyo komutları: şablon müzikler kaldırıldı, komutlar "bakımda" der ----
    @commands.command(name="sablon", aliases=["radyo", "sablonmuzik", "hazirmuzik"], usage="[ad | no | karisik]")
    async def sablon_bakim(self, ctx, *, _: str = ""):
        """Hazır müzik şablonu (bakımda)"""
        await ctx.send(MUZIK_BAKIM)

    @commands.command(name="radyoekle", usage="<ad> <link>")
    async def radyoekle_bakim(self, ctx, *, _: str = ""):
        """Radyo ekle (bakımda)"""
        await ctx.send(MUZIK_BAKIM)

    @commands.command(name="radyosil", usage="<ad | no>")
    async def radyosil_bakim(self, ctx, *, _: str = ""):
        """Radyo sil (bakımda)"""
        await ctx.send(MUZIK_BAKIM)

    @commands.command(name="muzikyukle", aliases=["mp3yukle", "muzikekle"], usage="(mesaja mp3 ekle)")
    async def muzikyukle_bakim(self, ctx, *, _: str = ""):
        """Müzik dosyası yükle (bakımda)"""
        await ctx.send(MUZIK_BAKIM)

    @commands.command(name="muziksil", usage="<ad | no>")
    async def muziksil_bakim(self, ctx, *, _: str = ""):
        """Müzik dosyası sil (bakımda)"""
        await ctx.send(MUZIK_BAKIM)

    @commands.hybrid_command(name="dm", usage="@kişi <mesaj>")
    @app_commands.describe(uye="Mesaj gönderilecek kişi", mesaj="Gönderilecek mesaj")
    @commands.has_permissions(manage_messages=True)
    @commands.guild_only()
    @commands.cooldown(1, 10, commands.BucketType.user)
    async def dm(self, ctx, uye: discord.Member, *, mesaj: str):
        """Botla bir kişiye özelden mesaj gönder"""
        if uye.bot:
            return await ctx.send("🤖 Botlara DM atamam.", ephemeral=True)
        if uye.id in veri["dm_kapali"]:
            return await ctx.send("🔕 Bu kişi DM almayı kapatmış.", ephemeral=True)
        parcalar = [mesaj[i:i + 2000] for i in range(0, len(mesaj), 2000)][:2]   # v2.0: yazdığın gibi, düz yazı
        try:
            for parca in parcalar:
                await uye.send(parca)
        except discord.Forbidden:
            return await ctx.send("❌ Mesaj gönderilemedi, kişinin DM'leri kapalı.", ephemeral=True)
        except discord.HTTPException:
            return await ctx.send("❌ Mesaj gönderilemedi.", ephemeral=True)
        await ctx.send(f"✅ **{uye.display_name}** kişisine özelden mesaj gönderildi.", ephemeral=True,
                       allowed_mentions=NO_PING)

    @commands.hybrid_command(name="dmduyuru", aliases=["dmtoplu"], usage="@rol <mesaj>")
    @app_commands.describe(rol="Duyurunun gideceği rol", mesaj="Duyuru metni")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    @commands.cooldown(1, 600, commands.BucketType.guild)
    async def dmduyuru(self, ctx, rol: discord.Role, *, mesaj: str):
        """Roldeki herkese özelden duyuru gönder"""
        if rol.is_default():
            ctx.command.reset_cooldown(ctx)
            return await ctx.send("❌ `@everyone` kullanılamaz, belirli bir rol seç.")
        hedef = [m for m in rol.members
                 if not m.bot and m.id not in veri["dm_kapali"] and m.id != ctx.author.id]
        if not hedef:
            ctx.command.reset_cooldown(ctx)
            return await ctx.send("❌ Bu rolde mesaj gönderilebilecek kimse yok.")
        if len(hedef) > DM_TOPLU_MAX:
            ctx.command.reset_cooldown(ctx)
            return await ctx.send(f"❌ Tek seferde en fazla **{DM_TOPLU_MAX}** kişiye gönderilir (bu rolde {len(hedef)} kişi var). "
                                  "Discord toplu DM'i spam sayabilir, daha küçük bir rol seç.")

        e = discord.Embed(description=mesaj[:3800], color=discord.Color.orange())
        e.set_author(name=f"{ctx.guild.name} duyurusu",
                     icon_url=ctx.guild.icon.url if ctx.guild.icon else None)
        e.set_footer(text="DM almak istemiyorsan sunucuda td!dmkapat yaz")

        view = Onay(ctx.author.id)
        onay_mesaji = await ctx.send(
            f"📨 **{rol.name}** rolündeki **{len(hedef)}** kişiye özelden gönderilecek. Önizleme:",
            embed=e, view=view, allowed_mentions=NO_PING)
        await view.wait()
        if not view.sonuc:
            ctx.command.reset_cooldown(ctx)
            try:
                await onay_mesaji.edit(content="❎ İptal edildi ya da süre doldu.", embed=None, view=None)
            except discord.HTTPException:
                pass
            return

        gorev = asyncio.create_task(self._toplu_dm(ctx, onay_mesaji, hedef, e))
        ARKA.add(gorev)
        gorev.add_done_callback(ARKA.discard)

    async def _toplu_dm(self, ctx, onay_mesaji, hedef, embed):
        basarili = hatali = 0
        for m in hedef:
            try:
                await m.send(embed=embed)
                basarili += 1
            except discord.HTTPException:
                hatali += 1
            await asyncio.sleep(DM_ARALIK)
        sonuc = f"✅ Duyuru bitti: **{basarili}** kişiye gitti, **{hatali}** kişiye gönderilemedi (DM kapalı)."
        try:
            await onay_mesaji.edit(content=sonuc)
        except discord.HTTPException:
            await ctx.channel.send(sonuc)

    @commands.hybrid_command(name="dmkapat", aliases=["dmoff"])
    @commands.guild_only()
    async def dmkapat(self, ctx):
        """Bottan DM almayı kapat"""
        if ctx.author.id not in veri["dm_kapali"]:
            veri["dm_kapali"].append(ctx.author.id)
            veri_kaydet()
        await ctx.send("🔕 Artık bottan DM almayacaksın. Tekrar açmak için `dmac`.", ephemeral=True)

    @commands.hybrid_command(name="dmac", aliases=["dmon", "dmaç"])
    @commands.guild_only()
    async def dmac(self, ctx):
        """Bottan DM almayı tekrar aç"""
        if ctx.author.id in veri["dm_kapali"]:
            veri["dm_kapali"].remove(ctx.author.id)
            veri_kaydet()
        await ctx.send("🔔 Bottan DM almayı tekrar açtın.", ephemeral=True)

    # ================= 🧩 5 yeni komut =================
    @commands.hybrid_command(name="banner", usage="[@kişi]")
    @app_commands.describe(uye="Kimin bannerına bakılacak (boşsa sen)")
    @commands.guild_only()
    async def banner(self, ctx, uye: discord.Member = None):
        """Profil banner'ını göster"""
        uye = uye or ctx.author
        try:
            kullanici = await self.bot.fetch_user(uye.id)
        except discord.HTTPException:
            return await ctx.send("❌ Banner alınamadı.")
        if kullanici.banner is None:
            return await ctx.send(f"🖼️ **{uye.display_name}** kişisinin banner'ı yok.", allowed_mentions=NO_PING)
        e = discord.Embed(title=f"🖼️ {uye.display_name} banner'ı", color=kullanici.accent_color or discord.Color.blurple())
        e.set_image(url=kullanici.banner.url)
        await ctx.send(embed=e)

    @commands.hybrid_command(name="emojibuyut", aliases=["emoji", "buyut"], usage="<emoji>")
    @commands.guild_only()
    async def emojibuyut(self, ctx, emoji: str):
        """Özel (sunucu) emojisini büyüt"""
        m = re.search(r"<(a?):(\w+):(\d+)>", emoji)
        if not m:
            return await ctx.send("❌ Bir sunucu emojisi gir. (Standart emojiler desteklenmiyor.)")
        animasyonlu, ad, eid = m.group(1) == "a", m.group(2), m.group(3)
        url = f"https://cdn.discordapp.com/emojis/{eid}.{'gif' if animasyonlu else 'png'}?size=256"
        e = discord.Embed(title=f":{ad}:", color=discord.Color.blurple())
        e.set_image(url=url)
        await ctx.send(embed=e)

    @commands.hybrid_command(name="askolcer", aliases=["aşkölçer", "ask", "love"], usage="@kişi")
    @commands.guild_only()
    async def askolcer(self, ctx, uye: discord.Member):
        """İki kişi arasındaki aşkı ölç 💘"""
        a, b = sorted([ctx.author.id, uye.id])
        yuzde = int(hashlib.md5(f"{a}-{b}".encode()).hexdigest(), 16) % 101
        dolu = yuzde // 10
        cubuk = "❤️" * dolu + "🖤" * (10 - dolu)
        if yuzde >= 90:
            yorum = "Ruh eşi! 💍"
        elif yuzde >= 70:
            yorum = "Çok tatlı bir çift olursunuz 😍"
        elif yuzde >= 50:
            yorum = "Fena değil, şans verin 😉"
        elif yuzde >= 25:
            yorum = "Biraz çaba lazım 😅"
        else:
            yorum = "Arkadaş kalın bence 😬"
        e = discord.Embed(
            title="💘 Aşk Ölçer",
            description=f"{ctx.author.mention} ❤️ {uye.mention}\n\n{cubuk}\n**%{yuzde}** — {yorum}",
            color=discord.Color.from_rgb(255, 105, 180))
        await ctx.send(embed=e, allowed_mentions=NO_PING)

    @commands.hybrid_command(name="tersyaz", aliases=["ters", "reverse"], usage="<metin>")
    async def tersyaz(self, ctx, *, metin: str):
        """Yazıyı tersten yaz"""
        if len(metin) > 1000:
            return await ctx.send("❌ En fazla 1000 karakter.")
        await ctx.send(f"🔄 {metin[::-1]}", allowed_mentions=NO_PING)

    @commands.hybrid_command(name="kanalbilgi", aliases=["channelinfo", "kanal"], usage="[#kanal]")
    @commands.guild_only()
    async def kanalbilgi(self, ctx, kanal: Union[discord.TextChannel, discord.VoiceChannel] = None):
        """Kanal bilgisini göster"""
        kanal = kanal or ctx.channel
        tur = "🔊 Ses" if isinstance(kanal, discord.VoiceChannel) else "💬 Metin"
        e = discord.Embed(title=f"{tur} kanalı: {kanal.name}", color=discord.Color.blurple())
        e.add_field(name="ID", value=f"`{kanal.id}`", inline=True)
        e.add_field(name="Kategori", value=kanal.category.name if kanal.category else "Yok", inline=True)
        e.add_field(name="Oluşturulma", value=discord.utils.format_dt(kanal.created_at, "R"), inline=True)
        if isinstance(kanal, discord.TextChannel):
            e.add_field(name="Yavaş mod", value=f"{kanal.slowmode_delay} sn" if kanal.slowmode_delay else "Kapalı", inline=True)
            e.add_field(name="NSFW", value="Evet" if kanal.is_nsfw() else "Hayır", inline=True)
            if kanal.topic:
                e.add_field(name="Konu", value=kanal.topic[:500], inline=False)
        else:
            e.add_field(name="Kişi sınırı", value=str(kanal.user_limit) if kanal.user_limit else "Sınırsız", inline=True)
            e.add_field(name="Bitrate", value=f"{kanal.bitrate // 1000} kbps", inline=True)
            e.add_field(name="Şu an içeride", value=str(len(kanal.members)), inline=True)
        await ctx.send(embed=e)


    # ================= 💰 Admin araçları =================
    @commands.hybrid_command(name="parabas", aliases=["paraver", "moneyadd"], usage="@kişi <miktar>")
    @app_commands.describe(uye="Para basılacak kişi", miktar="Basılacak miktar")
    @commands.is_owner()
    @commands.guild_only()
    async def parabas(self, ctx, uye: discord.Member, miktar: int):
        """Birinin cüzdanına para bas (SADECE bot sahibi)"""
        if uye.bot:
            return await ctx.send("🤖 Botların cüzdanı yok.")
        if not 1 <= miktar <= PARA_BAS_MAX:
            return await ctx.send(f"❌ Miktar 1 ile {PARA_BAS_MAX:,} arasında olmalı.".replace(",", "."))
        from v15 import eko, eko_ekle, para
        eko_ekle(ctx.guild.id, uye.id, miktar)
        yeni = eko(ctx.guild.id, uye.id)["bakiye"]
        await ctx.send(f"🖨️ {uye.mention} cüzdanına **{para(miktar)} 🪙** basıldı. Yeni bakiye: **{para(yeni)} 🪙**",
                       allowed_mentions=NO_PING)


# ----------------------------------------------------------------------
# Yükleme (main.py setup_hook içinden çağrılır)
# ----------------------------------------------------------------------
async def kur(bot, g):
    veri_yukle()
    g["EK_KATEGORILER"].update(YARDIM)
    await bot.add_cog(V151(bot))

