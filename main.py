import io
import os
import re
import ast
import json
import time
import random
import asyncio
import operator
import datetime
import urllib.request
import urllib.error
import traceback
import importlib
# ======================================================================
# Modüller moduller/ klasöründe. Normal `import v15` gibi çalışır.
# Bir modülü düzenlemek için moduller/v22.py gibi dosyasına bak.
# ======================================================================
import sys
import linecache
import importlib.abc
import importlib.util

MODUL_KAYNAK = {}


class _GomuluYukleyici(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, ad, yol=None, hedef=None):
        if ad in MODUL_KAYNAK:
            return importlib.util.spec_from_loader(ad, self)
        return None

    def create_module(self, spec):
        return None

    def exec_module(self, modul):
        ad = modul.__name__
        kaynak = MODUL_KAYNAK[ad]
        dosya = f"<{ad}>"
        linecache.cache[dosya] = (len(kaynak), None, kaynak.splitlines(True), dosya)   # hata satırları okunabilsin
        modul.__file__ = dosya
        exec(compile(kaynak, dosya, "exec"), modul.__dict__)


sys.meta_path.insert(0, _GomuluYukleyici())


import discord
from discord import app_commands
from discord.ext import commands

# ---- Yarı siyah + sarı tema: tüm embed'lerin rengi merkezden sarıya çekilir (kırmızı/turuncu/sarı tonlar korunur) ----
TEMA_SARI = 0xFFCC00


def _tema_rengi(v):
    try:
        n = int(getattr(v, "value", v))
    except (TypeError, ValueError):
        return TEMA_SARI
    r, g, b = (n >> 16) & 255, (n >> 8) & 255, n & 255
    ust, alt = max(r, g, b), min(r, g, b)
    if n == 0 or ust - alt < 28:                  # siyah, beyaz, gri tonlar
        return TEMA_SARI
    import colorsys
    ton = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)[0] * 360
    if ton <= 65 or ton >= 340:                   # kırmızı, turuncu, sarı: hata/uyarı/nadirlik renkleri kalsın
        return n
    return TEMA_SARI                              # mavi, yeşil, mor, pembe...


try:
    _orj_renk = discord.Embed.colour

    def _renk_ata(self, v):
        _orj_renk.fset(self, discord.Colour(TEMA_SARI if v is None else _tema_rengi(v)))

    discord.Embed.colour = _orj_renk.setter(_renk_ata)
    discord.Embed.color = discord.Embed.colour
except Exception as _tema_hata:
    print(f"Tema yaması uygulanamadı: {_tema_hata!r}")


SURUM = "5.4.0"
DEGISIKLIKLER = (
    "**v5.4**: • 🐷 `td!gsezon` yeni arayüz ve 2. sezonda (1 Ocak) sezon kumbarası • 🏪 `td!isletme`, 🤝 `td!ortak`, 🔨 `td!acikartirma` + `td!artirmateklif`, 🎁 `td!hediyepaketi` "
    "• 🧾 %10 TDV: PREMIUM, dükkan, rol marketi ve alet geliştirme fiyatlarına eklendi • 💸 `td!gonder` %5 kesinti • 🤖 `td!help` içinde AI yardımı • 📉 Her Cuma %25 indirim "
    "• 💎 1 Ocak'tan itibaren PREMIUM %50 zamlı, TDV dahil: Pro 165.000, Max 330.000, Ultra 825.000 🪙 (otomatik yenilemeler de yeni fiyattan)\n"
    "**v5.0.0**: • ⚔️ Boss, keşif, lig ve 50 başarım • 💹 Borsa, çiftlik, kredi, loto, servet vergisi, `td!ekonomipanel` • 🔨 Mezat, craft, bağış, günün ürünü • 🏰 Klan, wordle, turnuva, sunucu ligi, vitrin, takvim • 🃏 Kart koleksiyonu, oyuncu pazarı, emlak, şirket • 💼 73 meslek • 🎵 Müzik geri geldi (Audius) • ✨ 110+ yeni animasyonlu emoji • 🛡️ Scam/nuke koruma, güven puanı • 🎄 Yılbaşı etkinlikleri ve 20 Aralık %50 indirim • 🎨 Yeni sarı-siyah tema\n"
    "**v4.9.1**: • 🔁 **X Coin ile Al** butonu artık her satın alımda: PREMIUM, 🛒 dükkan (`td!dukkanal`), rol marketi (`td!satinal`) ve alet geliştirme (`td!gelistir`) • fiyat otomatik hesaplanır (1 🪙 = 1,6 X Coin), hata olursa ödeme iade edilir • 🤖 yapay zeka cevaplarının altındaki butonlar artık kalıcı: süre dolunca kalkmaz, bot yeniden başlasa da son 400 cevapta çalışır\n"
    "**v4.9.0**: • 🔁 X-Coin köprüsü: `td!premiumsatinal` ekranında **X Coin ile Al** butonu (1 🪙 = 1,6 X Coin, günlük limitli, hata olursa otomatik iade)\n"
    "**v4.8.0**: • 🤖 Dlax yapay zeka modelleri (`td!model`): plana göre 1-13 model, güç ve hız puanları • 👍 👎 🔄 🔊 butonları her yapay zeka cevabının altında • model seçme menüsü\n"
    "**v4.7.0**: • 🛒 `td!dukkan` 30 ürünlü dükkan (`td!dukkanal`, `td!urunlerim`, `td!kullan`) • 🎯 `td!gorevler` 5 günlük küresel görev ve `td!gorevdm` gece DM • 💰 `td!kazanc` günlük kazanç dökümü\n"
    "**v4.6.0**: • 🌍 Seviye tüm sunucularda ortak, eski XP'ler otomatik toplandı • 🏅 Rütbeler • 🔥 Günlük seri bonusu • 💎 PREMIUM artık 3 kademe: Pro 100K, Max 200K, Ultra 500K (`td!premium`, `td!premiumsatinal`) • 🎟️ Günlük limitler: AI 30 mesaj, TTS+STT toplam 3, PREMIUM kademesine göre artar (`td!haklarim`) • 🔨 `td!aiban`, otomatik küfür/spam engeli • 🔒 `parabas` ve `premiumver` sadece bot sahibi, `td!parasifirla` eklendi • 🌍 `td!globalsira`\n"
    "**v4.5.1**: • 🖥️ Ayrı web sitesi: Botu Ekle, Discord ile giriş, sunucu seç ve hoş geldin mesajı / otorol / koruma / seviye / sezon / otomod ayarlarını siteden yönet (bot siteye kendisi bağlanır) • 🌍 Türkçe / Azərbaycanca / English (`td!dil`): bot mesajları, butonlar ve şablon kanal/rol isimleri otomatik çevrilir • 🃏 `td!blackjack`, `td!rulet`, `td!cark` • 🤝 `td!takas` • 🏆 aylık XP sezonu • 🧪 yeni hesap filtresi • 🔗 link beyaz listesi • 🕵️ alt hesap uyarısı • 📏 `td!otokural` • 🖼️ `td!rankkart` • 👻 `td!editsnipe` • ⏰ `td!hatirlatmalarim` • 🗄️ SQLite\n"
    "**v4.3.98**: • 🗣️ Text to Speech (`td!konus`) ve Speech to Text (`td!yaziyacevir`) • 💻 `td!kod`: yapay zekayla kod yazdırma (Discord botu dahil) + butonlu Canvas paneli (✏️ düzenle, 🔁 yapay zekayla değiştir, 🧪 kontrol, ▶️ çalıştır) • 🤖 `td!botprofil`: PREMIUM üyeler botun kendi sunucusundaki adını/avatarını/banner'ını değiştirir • 🛡️ Tüm moderasyon komutlarında rol hiyerarşisi koruması (ban, kick, timeout, rolver...) • 🎬 `td!video` gerçek video desteği (isteğe bağlı) • 💎 THEDLAXBOT PREMIUM (Beta): eski VIP bu sisteme geçti. 300.000 🪙 ile her yerden satın alınır (`td!premiumsatinal`), tüm sunucularda geçerli; aylık 100.000 🪙 (`td!premiumaylik`), sınırsız `td!ciz`, `td!video` (hareketli GIF), sınırsız yapay zeka sohbeti, kişiselleştirme (`td!kisisel`, `td!premiumprofil`) • 💰 Ekonomi 2.0: tüm sunucularda ortak cüzdan ve banka, `td!servet`, `td!servetsira`, `td!haftalik`, günlük seri bonusu • 🔄 Otomatik güncelleme duyurusu (`td!guncellemekanal`) • ❓ `td!sss` • 📜 Düzenlenebilir `td!kurallar` + kabul butonu • 🎫 Destek / 🐞 Hata / 💡 Öneri butonlu sistem (`td!geribildirimkur`) • 🛡️ Vaka sistemi, notlar, `td!tempban`, `td!temprol` • 📅 `td!etkinlik` • 💎 Boost teşekkürü, 👻 hayalet ping • 📨 ModMail artık yetkililere DM olarak gelir • 🧹 `td!temizle` butonlu (◀ ▶ önizleme, ✏️ kutu, onay) • ⚙️ `td!ayarpanel` • 🛡️ Güvenlik: hız sınırı, kilitli menüler, yetki kontrolleri, sır temizleme\n"
    "**v4.1.56**: 🧩 10 yeni sunucu şablonu (bot sunucusu dahil), 📜 `td!kurallar` ile hazır kural şablonu, 🎮 botun durumunda gerçek oyunlar (süre sayacı hiç sıfırlanmaz), 🤖 `td!botaciklama` ile bot açıklamasını değiştir, 📨 ModMail sessiz (\"iletildi\" mesajı ve emoji yok), 📝 kayıt sistemi onarıldı (başvuru yetkiliye ulaşmazsa takılmaz, otomatik başvuru kanalı)\n"
    "**v4.0**: 🟢 yeşil-siyah yeni tema (embed'ler, hareketli yardım, profil, bakiye ve istatistik kartları), butonlar orijinal renklerine döndü (mavi, yeşil, kırmızı, gri), "
    "🧠 günün sorusunda `Cevapla` butonu + yazı kutusu, 📝 kayıtta `Doğrula` butonu (`td!kayitpanel`): sorular kutuda açılır, başvuru yetkililere ve sunucu sahibine DM gelir\n"
    "**v3.3**: 🔧 müzik özelliği kaldırıldı (bütün müzik komutları \"bakımda\" der), şablon müzikler ve otomatik yedekleme kaldırıldı, bot daha hafif\n"
    "**v3.2**: 🏷️ `td!rolmenu` (butona basan rolü alır, tekrar basınca geri verir, 25 role kadar) ve `td!rolsablon` (duyuru/aktiflik/anket... ping rollerini otomatik açıp menüye koyar) ve `td!toplukur` (bütün sistemleri tek komutla kurar)\n"
    "**v3.1**: 🧠 `td!akilimod` (yapay zekalı moderasyon, silmez, düğmeli uyarı atar) ve 🗂️ `td!hafiza` (yapay zeka sunucuyu tanır, `td!hafizasil` ile çıkılır)\n"
    "**v3.0**: kırmızı-siyah yeni tema (tüm embed'ler, hareketli yardım, profil, bakiye ve istatistik kartları), sade yardım menüsü. "
    "Yapay zeka artık kanalı ve yanıtladığın mesajı okuyor, sahibini tanıyor, varsayılan olarak emoji kullanmıyor (`td!aiemoji ac`)\n"
    "**v2.9**: `td!sesdm` (sese girip çıkınca DM), bot sahibine sunucu bildirimi, `td!sunucular`, `td!sunucuayril`, `td!karaliste`, `td!bakim`, `td!aisil hepsi evet`\n"
    "**v2.8**: `td!depolama`, `td!botduyuru`, `td!sunucusablon`\n"
    "🎧 **v2.7**: `td!sablon` ile hazır müzikler: radyolar ve `td!muzikyukle` ile yüklediğin mp3'ler, YouTube gerekmez\n"
    "📜 **v2.6**: kategorili log sistemi (mesaj, üye, ses, rol, sunucu, mod, DM...), davet takibi, starboard, ModMail, mapushane, `td!istatistik`, adam asmaca / kelime zinciri / sayı sayma, kademeli ceza, tekrarlayan duyuru, çalma listesi + şarkı sözü, AI kişilikleri, bot köprüsü, balon durum ve yeni sayfalı `td!panel`\n"
    "🧰 **v2.5**: `td!panel` yönetici paneli, otomatik yedek ve geri yükleme (`yedekkanal`, `geriyukle`), hata raporu (`hatakanal`), günlük `gorevler` ve `basarimlar`, GIF `bakiyekart` / `topkart`, `td!durum` ile bot durumu\n"
    "✨ **v2.2**: doğrulama butonu, raid koruması, balık/maden/meslek/düello, hareketli profil kartı, doğum günü, namaz/hava/döviz/altın, YouTube bildirimi. Hepsi animasyonlu\n"
    "🔀 **Slash menüsü yenilendi**: `/muzik` yaz, listeden `cal`, `durdur`, `gec`... seç (`/mod`, `/ekonomi`, `/xp`... hepsi böyle). `td!` komutları aynı\n"
    "🗣️ **Komutsuz komutlar**: `despacito çal`, `kırmızı araba çiz`, `bakiyem ne kadar`, `ping`... yazman yeterli. Her kanalda sorulara da cevap verir (`td!sohbet`)\n"
    "👁️ **Yapay zeka** artık görsel okuyor, bilmediğini webde arıyor, gerekirse uzun cevap yazıyor (`td!ai`)\n"
    "💬 **Komutsuz sohbet**: biri `sa` yazarsa `as`, `selam` yazarsa `selam sana` der (`td!sohbet` ile ayarla)\n"
    "🧠 `ogret` ile yapay zekaya hazır cevap ve bilgi öğretebilirsin\n"
    "👑 **VIP**: 3 kademe, seri bonuslu `vipgunluk`, `viprol`, `vipkanal [ses]`, süre uyarısı, hoş geldin DM'i\n"
    "🎨 **Çiz**: VIP'lere özel `ciz` (yapay zekayla resim çizer)\n"
    "🔤 Komutlar artık Türkçe harfle de çalışıyor (`td!satınal`, `td!çiz`...)\n"
    "✉️ **DM**: `dm` artık yazdığın mesajı olduğu gibi iletir (gönderen adı yok)\n"
    "🧠 **Günün Sorusu** ve 💬 **Aktiflik**: panelsiz, normal yazı + @everyone\n"
    "💰 Ekonomi+, 🛡️ moderasyon+, 🎵 müzik v1.8'deki gibi çalışıyor"
)

intents = discord.Intents.default()
intents.message_content = True
intents.members = True   # giriş/çıkış logları için (Developer Portal'da Server Members Intent açık olmalı)
PREFIXLER = ("td/", "td!")

class SinirsizTree(app_commands.CommandTree):
    """Modüller yüklenirken 100 slash sınırına takılıp modülün tamamen düşmesini engeller.
    Fazla komutlar geçici olarak ağaca girer; v21_slash.py menülere toplayıp sayıyı 100'ün altına indirir."""

    def add_command(self, command, /, **kwargs):
        try:
            return super().add_command(command, **kwargs)
        except app_commands.CommandLimitReached:
            if kwargs.get("guild") or kwargs.get("guilds"):
                raise
            self._global_commands[command.name] = command


bot = commands.Bot(
    tree_cls=SinirsizTree,
    command_prefix=list(PREFIXLER),
    intents=intents,
    help_command=None,
    case_insensitive=True,
    allowed_mentions=discord.AllowedMentions(everyone=False),   # yankılanan yazı @everyone atamasın
)

# TD! / Td! / tD! da çalışsın: mesaj olayı dağıtılmadan önce önek küçük harfe çevrilir (tüm dinleyiciler aynı halini görür)
try:
    _orj_dispatch = bot._connection.dispatch

    def _onek_kucult(olay, *a, **k):
        if olay == "message" and a and isinstance(a[0], discord.Message):
            c = a[0].content
            if c and c[:3].lower() in PREFIXLER and c[:3] != c[:3].lower():
                a[0].content = c[:3].lower() + c[3:]
        return _orj_dispatch(olay, *a, **k)

    bot._connection.dispatch = _onek_kucult
except Exception as _onek_hata:
    print(f"Büyük/küçük harf yaması uygulanamadı: {_onek_hata!r}")

# Türkçe karakterli yazılan komutlar da çalışsın: td!satınal -> satinal, td!çiz -> ciz, td!ŞİFRE -> sifre
_TR_TABLO = str.maketrans("ıİşŞğĞüÜöÖçÇ", "iissgguuoocc")
_orijinal_get_context = bot.get_context


async def _get_context_turkce(message, *, cls=commands.Context):
    # Slash komutları da buradan geçer ve onlarda mesaj metni yoktur: dokunmadan devam et
    if not isinstance(message, discord.Message):
        return await _orijinal_get_context(message, cls=cls)
    icerik = message.content or ""
    for p in PREFIXLER:
        if icerik.startswith(p):
            sonra = icerik[len(p):]
            kelime = sonra.split(None, 1)[0] if sonra.strip() else ""
            if kelime and bot.get_command(kelime) is None:
                duz = kelime.translate(_TR_TABLO)
                if duz != kelime and bot.get_command(duz) is not None:
                    message.content = p + duz + sonra[len(kelime):]
            break
    return await _orijinal_get_context(message, cls=cls)


bot.get_context = _get_context_turkce

# API anahtarı koda YAZILMAZ. Sunucuda ortam değişkeni olarak tanımla:  GEMINI_KEY=anahtarin
GEMINI_KEY = os.getenv("GEMINI_KEY", "").strip()
GEMINI_PREMIUM_KEY = os.getenv("GEMINI_PREMIUM_KEY", "").strip()    # PREMIUM üyelerin yapay zeka sohbeti için ayrı anahtar (boşsa normal anahtar)
if not GEMINI_KEY:
    print("UYARI: GEMINI_KEY ortam değişkeni yok, yapay zeka ve çizim çalışmaz!")


AI_MODELLER = ["gemini-3.1-flash-lite", "gemini-3.6-flash"]
AI_BEKLEME = 3          # aynı kişi en az kaç saniye arayla soru sorabilir
AI_HAFIZA_SURE = 3600   # sohbet hafızası kaç saniye tutulur
AI_HAFIZA_MAX = 16      # hafızada en fazla kaç mesaj tutulur

SISTEM = (
    "Senin adın THEDLAX-BOT. Seni TheDlax kodladı. "
    "Sadece biri seni kimin yaptığını ya da kodladığını sorarsa 'Kodlayan TheDlax' de, "
    "kendiliğinden ya da her cevapta bunu söyleme. "
    "Başka hiç kimse hakkında lider, komutan gibi bir bilgin yok, uydurma. "
    "Her zaman Türkçe konuş. Samimi, günlük dille ve çok KISA cevap ver, "
    "en fazla 2-3 cümle. Robot gibi resmi konuşma, uzun açıklama yapma, "
    "kullanıcı özellikle detay istemedikçe madde madde yazma."
)

OTOMATIK_UYARI_SINIRI = 3    # Bu kadar uyarıda otomatik susturur (0 = kapalı)
OTOMATIK_TIMEOUT_DK = 60     # Otomatik susturma süresi (dakika)

NO_PING = discord.AllowedMentions.none()
BASLANGIC = time.time()
VERI_DOSYASI = "veri.json"

# Bellekte tutulanlar
afk_users = {}        # {kullanici_id: {"sebep", "zaman", "etiketler": [[yazar_id, link]]}}  (kaydedilir)
uyarilar = {}         # {sunucu_id: {kullanici_id: [(sebep, yetkili_id, zaman)]}}             (kaydedilir)
hatirlatmalar = []    # [{"kanal", "kullanici", "zaman", "mesaj"}]                            (kaydedilir)
silinenler = {}       # {kanal_id: (yazar, icerik, zaman)}
ai_gecmis = {}        # {(kanal_id, kullanici_id): {"mesajlar": [(rol, metin)], "son": zaman}}
ai_son_soru = {}      # {kullanici_id: zaman}
arkaplan_gorevleri = set()
EK_KOMUTLAR = []   # ek.py buraya yeni komutların yardım satırını ekler
OTOMOD = None      # v14.py güvenlik filtresini buraya bağlar (v15.py üstüne ek filtre ekler)
SEVIYE_HOOK = None   # v15.py seviye sistemini buraya bağlar
KUR_PANEL = None     # v15.py yeni sunucukur panelini buraya bağlar
OZELLIK_ACIK = None   # v25.py: (sunucu_id) -> yapay zeka sohbeti açık mı
MODUL_DURUM = {}      # hangi modül yüklendi / hata verdi (td!modul ile görülür)
EK_KATEGORILER = {}  # v15.py: {"kategori adı": ["yardım satırı", ...]}  (/help menüsüne eklenir)


# ----------------------------------------------------------------------
# Veri kaydetme (bot yeniden başlayınca silinmesin)
# ----------------------------------------------------------------------
def veri_yukle():
    try:
        with open(VERI_DOSYASI, "r", encoding="utf-8") as f:
            v = json.load(f)
    except FileNotFoundError:
        return
    except Exception as e:
        print(f"Veri dosyası okunamadı: {e!r}")
        return
    for uid, d in v.get("afk", {}).items():
        afk_users[int(uid)] = d
    for gid, kisiler in v.get("uyarilar", {}).items():
        uyarilar[int(gid)] = {
            int(uid): [tuple(x) for x in liste] for uid, liste in kisiler.items()
        }
    hatirlatmalar.extend(v.get("hatirlatmalar", []))


def veri_kaydet():
    v = {
        "afk": {str(k): d for k, d in afk_users.items()},
        "uyarilar": {
            str(g): {str(u): [list(x) for x in liste] for u, liste in kisiler.items()}
            for g, kisiler in uyarilar.items()
        },
        "hatirlatmalar": hatirlatmalar,
    }
    gecici = VERI_DOSYASI + ".tmp"
    try:
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(v, f, ensure_ascii=False)
        os.replace(gecici, VERI_DOSYASI)
    except Exception as e:
        print(f"Veri kaydedilemedi: {e!r}")


# ----------------------------------------------------------------------
# Yardımcılar
# ----------------------------------------------------------------------
def hiyerarsi_kontrol(ctx, hedef):
    """Yetkili ve bot, hedef üyeye işlem yapabilir mi? (ok, hata_mesaji)"""
    if hedef.id == ctx.guild.owner_id:
        return False, "❌ Sunucu sahibine bunu yapamazsın."
    if hedef.id == ctx.author.id:
        return False, "❌ Bunu kendine yapamazsın."
    if hedef.id == ctx.guild.me.id:
        return False, "❌ Bunu bana yapamazsın."
    if ctx.author.id != ctx.guild.owner_id and hedef.top_role >= ctx.author.top_role:
        return False, "❌ Bu kişinin rolü seninkiyle aynı ya da senden yüksek."
    if hedef.top_role >= ctx.guild.me.top_role:
        return False, "❌ Bu kişinin rolü benimkiyle aynı ya da benden yüksek."
    return True, ""


def sure_yaz(saniye):
    saniye = int(saniye)
    gun, saniye = divmod(saniye, 86400)
    saat, saniye = divmod(saniye, 3600)
    dk, saniye = divmod(saniye, 60)
    parcalar = []
    if gun:
        parcalar.append(f"{gun} gün")
    if saat:
        parcalar.append(f"{saat} saat")
    if dk:
        parcalar.append(f"{dk} dakika")
    if saniye or not parcalar:
        parcalar.append(f"{saniye} saniye")
    return " ".join(parcalar)


_BIRIMLER = {
    "s": 1, "sn": 1, "sec": 1, "saniye": 1,
    "m": 60, "dk": 60, "min": 60, "dakika": 60,
    "h": 3600, "sa": 3600, "saat": 3600,
    "d": 86400, "g": 86400, "gun": 86400, "gün": 86400,
}


def sure_coz(metin, varsayilan="dk"):
    """'30', '30s', '5m', '2h', '1d', '1h30m' -> saniye. Anlaşılmazsa None."""
    metin = metin.strip().lower().replace(" ", "")
    if not metin:
        return None
    if metin.isdigit():
        metin += varsayilan
    parcalar = re.findall(r"(\d+)([a-zçğıöşü]+)", metin)
    if not parcalar or "".join(f"{s}{b}" for s, b in parcalar) != metin:
        return None
    toplam = 0
    for sayi, birim in parcalar:
        if birim not in _BIRIMLER:
            return None
        toplam += int(sayi) * _BIRIMLER[birim]
    return toplam


async def dm_gonder(uye, metin):
    """Kişiye özelden mesaj atar, kapalıysa sessizce geçer."""
    try:
        await uye.send(metin)
    except Exception:
        pass


_ISLEMLER = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}


def guvenli_hesapla(ifade):
    def _hesap(node):
        if isinstance(node, ast.Expression):
            return _hesap(node.body)
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, (int, float))
            and not isinstance(node.value, bool)
        ):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _ISLEMLER:
            sol = _hesap(node.left)
            sag = _hesap(node.right)
            if isinstance(node.op, ast.Pow) and (abs(sag) > 100 or abs(sol) > 1e6):
                raise ValueError("Üs çok büyük")
            return _ISLEMLER[type(node.op)](sol, sag)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            deger = _hesap(node.operand)
            return deger if isinstance(node.op, ast.UAdd) else -deger
        raise ValueError("Geçersiz ifade")

    return _hesap(ast.parse(ifade, mode="eval"))


# ----------------------------------------------------------------------
# Hatırlatmalar (kaydedilir, bot yeniden başlasa da çalışır)
# ----------------------------------------------------------------------
async def hatirlatma_gorevi(kayit):
    await bot.wait_until_ready()
    bekle = kayit["zaman"] - time.time()
    gec_kaldi = bekle < -60
    if bekle > 0:
        await asyncio.sleep(bekle)

    metin = f"⏰ <@{kayit['kullanici']}> hatırlatma: {kayit['mesaj']}"
    if gec_kaldi:
        metin += "\n*(Bot kapalıyken zamanı geçmişti, geç kaldım.)*"
    izin = discord.AllowedMentions(users=[discord.Object(id=kayit["kullanici"])])

    gonderildi = False
    kanal = bot.get_channel(kayit["kanal"])
    if kanal is None:
        try:
            kanal = await bot.fetch_channel(kayit["kanal"])
        except Exception:
            kanal = None
    if kanal is not None:
        try:
            await kanal.send(metin, allowed_mentions=izin)
            gonderildi = True
        except Exception:
            pass
    if not gonderildi:
        try:
            kisi = await bot.fetch_user(kayit["kullanici"])
            await kisi.send(metin)
        except Exception:
            pass

    if kayit in hatirlatmalar:
        hatirlatmalar.remove(kayit)
        veri_kaydet()


def hatirlatma_baslat(kayit):
    gorev = asyncio.create_task(hatirlatma_gorevi(kayit))
    arkaplan_gorevleri.add(gorev)
    gorev.add_done_callback(arkaplan_gorevleri.discard)


# ----------------------------------------------------------------------
# Yapay zeka (Gemini)
# ----------------------------------------------------------------------
def gemini_istek(contents, sistem):
    """İnternete bağlanır (ayrı thread'de çalışır). (cevap, hata) döner."""
    son_hata = "bilinmiyor"
    for model in AI_MODELLER:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            payload = {
                "systemInstruction": {"parts": [{"text": sistem}]},
                "contents": contents,
                "generationConfig": {"maxOutputTokens": 400},
            }
            veri = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=veri,
                headers={
                    "Content-Type": "application/json; charset=utf-8",
                    "x-goog-api-key": GEMINI_KEY,
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as r:
                sonuc = json.loads(r.read().decode("utf-8"))
            adaylar = sonuc.get("candidates") or []
            parcalar = (adaylar[0].get("content", {}).get("parts") or []) if adaylar else []
            metin = "".join(p.get("text", "") for p in parcalar).strip()
            if metin:
                return metin, ""
            son_hata = "bos"
        except urllib.error.HTTPError as e:
            govde = e.read().decode("utf-8", errors="ignore")
            print(f"Gemini hatası ({model}) HTTP {e.code}: {govde[:500]}")
            son_hata = f"HTTP {e.code}"
        except Exception as e:
            print(f"Gemini hatası ({model}): {e!r}")
            son_hata = type(e).__name__
    return None, son_hata


async def ai_cevapla(kullanici, kanal_id, soru):
    """Her zaman gönderilecek bir metin döner (cevap ya da hata mesajı)."""
    simdi = time.time()
    kalan = AI_BEKLEME - (simdi - ai_son_soru.get(kullanici.id, 0))
    if kalan > 0:
        return f"⏳ Biraz yavaş, {int(kalan) + 1} saniye sonra tekrar sor."
    ai_son_soru[kullanici.id] = simdi

    anahtar = (kanal_id, kullanici.id)
    kayit = ai_gecmis.get(anahtar)
    if kayit and simdi - kayit["son"] > AI_HAFIZA_SURE:
        kayit = None
    mesajlar = list(kayit["mesajlar"]) if kayit else []
    mesajlar.append(("user", soru))

    contents = [{"role": r, "parts": [{"text": t}]} for r, t in mesajlar]
    sistem = SISTEM + f" Şu an konuştuğun kişinin adı: {kullanici.display_name}."
    cevap, hata = await asyncio.to_thread(gemini_istek, contents, sistem)

    if cevap:
        mesajlar.append(("model", cevap))
        mesajlar = mesajlar[-AI_HAFIZA_MAX:]
        while mesajlar and mesajlar[0][0] != "user":
            mesajlar.pop(0)
        ai_gecmis[anahtar] = {"mesajlar": mesajlar, "son": simdi}
        return cevap
    if hata == "HTTP 429":
        return "⏳ Şu an çok fazla istek var, biraz sonra tekrar dene."
    if hata == "bos":
        return "🤐 Buna cevap veremedim, başka türlü sor."
    return f"😵 Şu an cevap veremiyorum. ({hata})"


# ----------------------------------------------------------------------
# Genel olaylar
# ----------------------------------------------------------------------
async def setup_hook():
    veri_yukle()
    for kayit in list(hatirlatmalar):
        hatirlatma_baslat(kayit)
    # Modülleri sırayla yükle; biri hata verirse sebebi hem konsola hem `td!modul` komutuna yazılır
    for ad, giris in (("v15", "yukle"), ("v151", "kur"), ("v18", "kur"), ("v20", "kur"), ("v20_ai", "kur"), ("v22", "kur"), ("v23", "kur"), ("v24", "kur"), ("v25", "kur"), ("v26", "kur"), ("v28", "kur"), ("v29", "kur"), ("v30", "kur"), ("v31", "kur"), ("v32", "kur"), ("v33", "kur"), ("v34", "kur"), ("v35", "kur"), ("v36", "kur"), ("v37", "kur"), ("v38", "kur"), ("v39", "kur"), ("v40", "kur"), ("v41", "kur"), ("v42", "kur"), ("v43", "kur"), ("v44", "kur"), ("v45", "kur"), ("v46", "kur"), ("v47", "kur"), ("v48", "kur"), ("v49", "kur"), ("v50", "kur"), ("v51", "kur"), ("v52", "kur"), ("v53", "kur"), ("v54", "kur"), ("v55", "kur"), ("v56", "kur"), ("v57", "kur"), ("v58", "kur"), ("v59", "kur"), ("v60", "kur"), ("v62", "kur"), ("v63", "kur"), ("v21_slash", "kur")):
        try:
            modul = importlib.import_module(ad)
            await getattr(modul, giris)(bot, globals())
            MODUL_DURUM[ad] = "✅ yüklendi"
        except Exception as e:
            traceback.print_exc()
            MODUL_DURUM[ad] = f"❌ {type(e).__name__}: {str(e)[:200]}"
            print(f"{ad}.py yüklenemedi: {e!r}")
    try:
        senkron = await bot.tree.sync()
        print(f"{len(senkron)} slash komutu kaydedildi.")
    except Exception as e:
        print(f"Slash komutları kaydedilemedi: {e!r}")


bot.setup_hook = setup_hook


@bot.hybrid_command(name="modul", aliases=["moduller"])
@commands.has_permissions(manage_guild=True)
async def modul(ctx):
    """Hangi modüllerin yüklendiğini göster (yetkili)"""
    satirlar = []
    for ad in ("v15", "v151", "v18", "v20", "v20_ai", "v22", "v23", "v24", "v25", "v26", "v28", "v29", "v30", "v31", "v32", "v33", "v34", "v35", "v36", "v37", "v38", "v39", "v40", "v41", "v42", "v43", "v44", "v45", "v46", "v47", "v48", "v49", "v50", "v51", "v52", "v53", "v54", "v55", "v56", "v57", "v58", "v59", "v60", "v62", "v63", "v21_slash"):
        satirlar.append(f"`{ad}`: {MODUL_DURUM.get(ad, '⏳ denenmedi')}")
    kontrol = ", ".join(f"{k} {'✅' if bot.get_command(k) else '❌'}" for k in ("premium", "ciz", "satinal", "ogret"))
    await ctx.send(f"📦 **Modüller** (v{SURUM})\n" + "\n".join(satirlar) + f"\nKomut kontrolü: {kontrol}")


@bot.event
async def on_ready():
    print(f"Bot {bot.user} olarak sorunsuz aktif!")


@bot.check
async def sadece_sunucu(ctx):
    if ctx.guild is None and ctx.command.name not in ("ai", "aisifirla", "help", "ping", "surum"):
        raise commands.NoPrivateMessage()
    return True


_ONERILEN = []          # son önerilen mesaj kimlikleri (aynı mesaja iki kez öneri yapılmasın)


def _kontrol_adi(c):
    return [getattr(x, "__qualname__", "") for x in c.checks]


async def _komut_oner(ctx):
    """Bilinmeyen komut yakın bir komuta benziyorsa: 'şunu mu demek istediniz?' der ve komutu çalıştırır."""
    import difflib
    msg = ctx.message
    if ctx.prefix is None or msg.id in _ONERILEN or msg.author.bot:
        return True
    kelime = (ctx.invoked_with or "").lower().translate(_TR_TABLO)
    if not 3 <= len(kelime) <= 25:
        return False
    adaylar = {}
    for ad, c in bot.all_commands.items():
        q = _kontrol_adi(c)
        if c.hidden or any("is_owner" in x for x in q):
            continue
        adaylar[ad.lower().translate(_TR_TABLO)] = c
    bul = difflib.get_close_matches(kelime, list(adaylar), n=1, cutoff=0.78)
    if not bul:
        return False
    c = adaylar[bul[0]]
    _ONERILEN.append(msg.id)
    del _ONERILEN[:-200]
    kalan = ctx.view.buffer[ctx.view.index:].strip()
    yetkili_komut = any(("has_permissions" in x or "has_guild_permissions" in x or "has_role" in x or "has_any_role" in x) for x in _kontrol_adi(c))
    if yetkili_komut:        # ban/kick gibi yetkili komutları yanlış anlama ile çalıştırmayız, sadece öneririz
        await ctx.send(f"🤔 Ne demek istediğinizi anlamadım, şunu mu demeye çalıştınız? `td!{c.name}`\n"
                       "(Yetki gerektiren bir komut olduğu için kendim çalıştırmadım, doğruysa yeniden yaz.)", delete_after=20)
        return True
    await ctx.send(f"🤔 Ne demek istediğinizi anlamadım, şunu mu demeye çalıştınız? `td!{c.name}`  ➜ çalıştırıyorum...", delete_after=12)
    msg.content = f"td!{c.name} {kalan}".strip()
    yeni = await bot.get_context(msg)
    if yeni.command is not None:
        await bot.invoke(yeni)
    return True


_ANLAMSIZ_SON = {}          # (kanal, kişi) -> son yanıt zamanı (aynı kişiye art arda cevap verilmesin)
ANLAMSIZ_YANIT = "Ne anlatıyon be abla gözünü seviyim be abew 🫲😔🫱"


async def _anlamsiz_yanit(msg):
    z = time.time()
    k = (msg.channel.id, msg.author.id)
    if z - _ANLAMSIZ_SON.get(k, 0) < 5:
        return
    _ANLAMSIZ_SON[k] = z
    if len(_ANLAMSIZ_SON) > 2000:
        for x in [x for x, t in _ANLAMSIZ_SON.items() if z - t > 60]:
            _ANLAMSIZ_SON.pop(x, None)
    try:
        await msg.reply(ANLAMSIZ_YANIT, mention_author=False)
    except discord.HTTPException:
        pass


@bot.listen("on_message")
async def _bos_td_dinleyici(msg):
    """Sadece 'td!' yazıp bırakanlara (komut adı yok) cevap verir."""
    if msg.author.bot or msg.guild is None:
        return
    if msg.content.strip().lower() == "td!":
        await _anlamsiz_yanit(msg)


@bot.event
async def on_command_error(ctx, error):
    # Komutun kendi hata yakalayıcısı varsa karışma
    if ctx.command is not None and ctx.command.has_error_handler():
        return
    if isinstance(error, commands.MissingRequiredArgument) and ctx.command is not None and ctx.command.name in ("kick", "ban", "timeout", "untimeout", "rolver", "rolal", "unban"):
        try:      # argümansız moderasyon komutu -> butonlu panel
            if sys.modules.get("v60") and await sys.modules["v60"].panel(ctx):
                return
        except Exception as e:
            print(f"Mod paneli hatası: {e!r}")
    if isinstance(error, commands.CommandNotFound):
        try:
            if not await _komut_oner(ctx) and (ctx.prefix or "").lower() == "td!":
                await _anlamsiz_yanit(ctx.message)      # hiçbir komuta benzemiyor
        except Exception as e:
            print(f"Komut önerisi hatası: {e!r}")
        return
    if hasattr(commands, "HybridCommandError") and isinstance(error, commands.HybridCommandError):
        error = error.original
    if isinstance(error, commands.CommandInvokeError):
        error = error.original

    kullanim = ""
    if ctx.command is not None:
        kullanim = f"`td!{ctx.command.name} {ctx.command.usage or ''}`".replace(" `", "`")

    if isinstance(error, commands.NoPrivateMessage):
        await ctx.send("❌ Bu komut sadece sunucuda kullanılır.")
    elif isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Bunun için yetkin yok.")
    elif isinstance(error, commands.BotMissingPermissions):
        eksik = ", ".join(error.missing_permissions)
        await ctx.send(f"❌ Benim yetkim eksik: `{eksik}`")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"Eksik bilgi girdin. Kullanım: {kullanim}", view=AiYardimView(ctx.command.qualified_name) if ctx.command else None)
    elif isinstance(error, (commands.BadArgument, commands.BadUnionArgument)):
        await ctx.send(f"❌ Geçersiz değer girdin. Kullanım: {kullanim}", view=AiYardimView(ctx.command.qualified_name) if ctx.command else None)
    elif isinstance(error, discord.Forbidden):
        await ctx.send("❌ Discord bu işlemi yapmama izin vermedi (rol sırası ya da yetki sorunu).")
    elif isinstance(error, commands.CommandOnCooldown):
        await ctx.send(f"⏳ Biraz bekle: **{error.retry_after:.0f} sn** sonra tekrar dene.")
    elif isinstance(error, commands.CheckFailure):
        return
    else:
        print(f"Komut hatası ({ctx.command}): {_gizle(repr(error))}")
        await ctx.send("❌ Bir hata oluştu.")


@bot.event
async def on_message_delete(message):
    if message.author.bot or not message.content:
        return
    silinenler[message.channel.id] = (
        str(message.author),
        message.content,
        int(time.time()),
    )


# ----------------------------------------------------------------------
# AI komutları
# ----------------------------------------------------------------------
@bot.hybrid_command(name="ai", usage="<soru>")
@app_commands.describe(soru="Yapay zekaya sorun")
async def ai(ctx, *, soru: str = None):
    """Yapay zekayla sohbet et (konuşmayı hatırlar)"""
    if not soru:
        await ctx.send("Efendim? Sorunu yazmak için: `td/ai <sorun>`")
        return
    async with ctx.typing():
        cevap = await ai_cevapla(ctx.author, ctx.channel.id, soru)
    for i in range(0, len(cevap), 1900):
        await ctx.send(cevap[i:i + 1900], allowed_mentions=NO_PING)


@bot.hybrid_command(name="aisifirla", aliases=["aireset", "unut"])
async def aisifirla(ctx):
    """Yapay zekanın seninle olan sohbet hafızasını temizle"""
    ai_gecmis.pop((ctx.channel.id, ctx.author.id), None)
    await ctx.send("🧠 Bu kanaldaki sohbet hafızan temizlendi.")


# ----------------------------------------------------------------------
# AFK
# ----------------------------------------------------------------------
@bot.hybrid_command(name="afk", usage="[sebep]")
@app_commands.describe(sebep="AFK sebebin")
async def afk(ctx, *, sebep: str = "Sebep belirtilmedi"):
    """AFK moduna geç"""
    sebep = sebep[:200]
    afk_users[ctx.author.id] = {"sebep": sebep, "zaman": int(time.time()), "etiketler": []}
    veri_kaydet()
    await ctx.send(
        f"💤 {ctx.author.mention} artık AFK: **{sebep}**",
        allowed_mentions=NO_PING,
    )


# ----------------------------------------------------------------------
# Kanal yönetimi: yavaş mod, kilit, gizle
# ----------------------------------------------------------------------
@bot.hybrid_command(name="yavasmod", aliases=["yavaşmod", "slowmode"], usage="<süre> [#kanal]")
@app_commands.describe(
    sure="Süre: 10, 30s, 5m, 1h (0 = kapat)",
    kanal="Hangi kanal (boş bırakırsan bu kanal)",
)
@commands.has_permissions(manage_channels=True)
@commands.bot_has_permissions(manage_channels=True)
async def yavasmod(ctx, sure: str, kanal: discord.TextChannel = None):
    """Kanalın yavaş modunu ayarla (0 = kapat)"""
    saniye = sure_coz(sure, "s")
    if saniye is None or saniye > 21600:
        await ctx.send("❌ Süreyi `10`, `30s`, `5m` ya da `1h` gibi yaz (en fazla 6 saat).")
        return
    hedef = kanal or ctx.channel
    await hedef.edit(slowmode_delay=saniye)
    if saniye == 0:
        await ctx.send(f"✅ {hedef.mention} yavaş modu kapatıldı.")
    else:
        await ctx.send(f"🐢 {hedef.mention} yavaş modu **{sure_yaz(saniye)}** olarak ayarlandı.")


@yavasmod.error
async def yavasmod_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Bunun için **Kanalları Yönet** yetkin olmalı.")
    elif isinstance(error, commands.BotMissingPermissions):
        await ctx.send("❌ Benim **Kanalları Yönet** yetkim yok.")
    elif isinstance(error, (commands.MissingRequiredArgument, commands.BadArgument)):
        await ctx.send("Kullanım: `td!yavasmod <süre> [#kanal]` (kapatmak için `0`)")


@bot.hybrid_command(name="lock", aliases=["kilitle"], usage="[#kanal]")
@app_commands.describe(kanal="Hangi kanal (boş bırakırsan bu kanal)")
@commands.has_permissions(manage_channels=True)
@commands.bot_has_permissions(manage_channels=True)
async def lock(ctx, kanal: discord.TextChannel = None):
    """Kanalı kilitle (herkesin mesaj yazmasını kapat)"""
    hedef = kanal or ctx.channel
    # Bot kilitlenen kanalda yazmaya devam edebilsin
    await hedef.set_permissions(ctx.guild.me, send_messages=True)
    ow = hedef.overwrites_for(ctx.guild.default_role)
    ow.send_messages = False
    await hedef.set_permissions(ctx.guild.default_role, overwrite=ow)
    await ctx.send(f"🔒 {hedef.mention} kilitlendi. Kimse mesaj yazamaz.")


@bot.hybrid_command(name="unlock", aliases=["kilitac", "kilitaç"], usage="[#kanal]")
@app_commands.describe(kanal="Hangi kanal (boş bırakırsan bu kanal)")
@commands.has_permissions(manage_channels=True)
@commands.bot_has_permissions(manage_channels=True)
async def unlock(ctx, kanal: discord.TextChannel = None):
    """Kanal kilidini aç"""
    hedef = kanal or ctx.channel
    ow = hedef.overwrites_for(ctx.guild.default_role)
    ow.send_messages = None
    await hedef.set_permissions(ctx.guild.default_role, overwrite=ow)
    await ctx.send(f"🔓 {hedef.mention} kilidi açıldı.")


@lock.error
@unlock.error
async def kilit_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Bunun için **Kanalları Yönet** yetkin olmalı.")
    elif isinstance(error, commands.BotMissingPermissions):
        await ctx.send("❌ Benim **Kanalları Yönet** yetkim yok.")
    elif isinstance(error, commands.BadArgument):
        await ctx.send("❌ Kanalı bulamadım. `#kanal` şeklinde etiketle.")


@bot.hybrid_command(name="gizle", aliases=["hide"], usage="[#kanal]")
@app_commands.describe(kanal="Hangi kanal (boş bırakırsan bu kanal)")
@commands.has_permissions(manage_channels=True)
@commands.bot_has_permissions(manage_channels=True)
async def gizle(ctx, kanal: discord.TextChannel = None):
    """Kanalı herkesten gizle"""
    hedef = kanal or ctx.channel
    await hedef.set_permissions(ctx.guild.me, view_channel=True, send_messages=True)
    ow = hedef.overwrites_for(ctx.guild.default_role)
    ow.view_channel = False
    await hedef.set_permissions(ctx.guild.default_role, overwrite=ow)
    await ctx.send(f"🙈 {hedef.mention} herkesten gizlendi.")


@bot.hybrid_command(name="goster", aliases=["göster", "show"], usage="[#kanal]")
@app_commands.describe(kanal="Hangi kanal (boş bırakırsan bu kanal)")
@commands.has_permissions(manage_channels=True)
@commands.bot_has_permissions(manage_channels=True)
async def goster(ctx, kanal: discord.TextChannel = None):
    """Gizli kanalı tekrar göster"""
    hedef = kanal or ctx.channel
    ow = hedef.overwrites_for(ctx.guild.default_role)
    ow.view_channel = None
    await hedef.set_permissions(ctx.guild.default_role, overwrite=ow)
    await ctx.send(f"👀 {hedef.mention} tekrar görünür.")


# ----------------------------------------------------------------------
# Moderasyon
# ----------------------------------------------------------------------
@bot.hybrid_command(name="kick", aliases=["at"], usage="@kişi [sebep]")
@app_commands.describe(uye="Atılacak kişi", sebep="Sebep")
@commands.has_permissions(kick_members=True)
@commands.bot_has_permissions(kick_members=True)
async def kick(ctx, uye: discord.Member, *, sebep: str = "Sebep belirtilmedi"):
    """Üyeyi sunucudan at"""
    ok, mesaj = hiyerarsi_kontrol(ctx, uye)
    if not ok:
        return await ctx.send(mesaj)
    await dm_gonder(uye, f"👢 **{ctx.guild.name}** sunucusundan atıldın.\nSebep: {sebep}")
    await uye.kick(reason=f"{ctx.author}: {sebep}")
    await ctx.send(f"👢 **{uye}** sunucudan atıldı. Sebep: {sebep}", allowed_mentions=NO_PING)


@bot.hybrid_command(name="ban", aliases=["yasakla"], usage="@kişi/ID [sebep]")
@app_commands.describe(kisi="Yasaklanacak kişi", sebep="Sebep")
@commands.has_permissions(ban_members=True)
@commands.bot_has_permissions(ban_members=True)
async def ban(ctx, kisi: discord.User, *, sebep: str = "Sebep belirtilmedi"):
    """Üyeyi sunucudan yasakla"""
    uye = ctx.guild.get_member(kisi.id)
    if uye is not None:
        ok, mesaj = hiyerarsi_kontrol(ctx, uye)
        if not ok:
            return await ctx.send(mesaj)
        await dm_gonder(uye, f"🔨 **{ctx.guild.name}** sunucusundan yasaklandın.\nSebep: {sebep}")
    elif kisi.id == ctx.author.id:
        return await ctx.send("❌ Bunu kendine yapamazsın.")
    await ctx.guild.ban(kisi, reason=f"{ctx.author}: {sebep}")
    await ctx.send(f"🔨 **{kisi}** yasaklandı. Sebep: {sebep}", allowed_mentions=NO_PING)


@bot.hybrid_command(name="unban", aliases=["yasakkaldir"], usage="<kişi ID>")
@app_commands.describe(kisi="Yasağı kalkacak kişi")
@commands.has_permissions(ban_members=True)
@commands.bot_has_permissions(ban_members=True)
async def unban(ctx, kisi: discord.User):
    """Yasağı kaldır (kişinin ID'sini yaz)"""
    try:
        await ctx.guild.unban(kisi)
    except discord.NotFound:
        return await ctx.send("❌ Bu kişi yasaklı değil.")
    await ctx.send(f"✅ **{kisi}** kişisinin yasağı kaldırıldı.", allowed_mentions=NO_PING)


@bot.hybrid_command(name="timeout", aliases=["sustur", "mute"], usage="@kişi <süre> [sebep]")
@app_commands.describe(
    uye="Susturulacak kişi",
    sure="Süre: 30m, 2h, 1d (en fazla 28 gün)",
    sebep="Sebep",
)
@commands.has_permissions(moderate_members=True)
@commands.bot_has_permissions(moderate_members=True)
async def timeout(ctx, uye: discord.Member, sure: str, *, sebep: str = "Sebep belirtilmedi"):
    """Üyeyi belirli süre susturur (en fazla 28 gün)"""
    saniye = sure_coz(sure, "dk")
    if saniye is None or saniye < 1 or saniye > 28 * 86400:
        return await ctx.send("❌ Süreyi `30m`, `2h` ya da `1d` gibi yaz (en fazla 28 gün).")
    ok, mesaj = hiyerarsi_kontrol(ctx, uye)
    if not ok:
        return await ctx.send(mesaj)
    await uye.timeout(datetime.timedelta(seconds=saniye), reason=f"{ctx.author}: {sebep}")
    await dm_gonder(
        uye,
        f"🔇 **{ctx.guild.name}** sunucusunda **{sure_yaz(saniye)}** susturuldun.\nSebep: {sebep}",
    )
    await ctx.send(
        f"🔇 **{uye}** {sure_yaz(saniye)} susturuldu. Sebep: {sebep}",
        allowed_mentions=NO_PING,
    )


@bot.hybrid_command(name="untimeout", aliases=["unmute", "susturkaldir"], usage="@kişi")
@app_commands.describe(uye="Susturması kalkacak kişi")
@commands.has_permissions(moderate_members=True)
@commands.bot_has_permissions(moderate_members=True)
async def untimeout(ctx, uye: discord.Member):
    """Susturmayı kaldır"""
    await uye.timeout(None, reason=f"{ctx.author} susturmayı kaldırdı")
    await ctx.send(f"🔊 **{uye}** susturması kaldırıldı.", allowed_mentions=NO_PING)


@bot.hybrid_command(name="temizle", aliases=["sil", "purge", "clear"], usage="<1-100> [@kişi]")
@app_commands.describe(
    adet="Silinecek mesaj sayısı (1-100)",
    kisi="Sadece bu kişinin mesajlarını sil (isteğe bağlı)",
)
@commands.has_permissions(manage_messages=True)
@commands.bot_has_permissions(manage_messages=True, read_message_history=True)
async def temizle(ctx, adet: int, kisi: discord.Member = None):
    """Kanaldan toplu mesaj sil (istersen sadece bir kişinin)"""
    if adet < 1 or adet > 100:
        return await ctx.send("❌ 1 ile 100 arasında bir sayı gir.")
    slash = ctx.interaction is not None
    if slash:
        await ctx.defer(ephemeral=True)

    if kisi is None:
        silinen = await ctx.channel.purge(limit=adet if slash else adet + 1)
        sayi = len(silinen) if slash else max(len(silinen) - 1, 0)
    else:
        sayac = 0

        def kontrol(m):
            nonlocal sayac
            if m.author.id != kisi.id or sayac >= adet:
                return False
            sayac += 1
            return True

        silinen = await ctx.channel.purge(limit=300, check=kontrol)
        sayi = len(silinen)
        if not slash:
            try:
                await ctx.message.delete()
            except Exception:
                pass

    if slash:
        await ctx.send(f"🧹 {sayi} mesaj silindi.", ephemeral=True)
    else:
        await ctx.send(f"🧹 {sayi} mesaj silindi.", delete_after=5)


@bot.hybrid_command(name="warn", aliases=["uyar"], usage="@kişi [sebep]")
@app_commands.describe(uye="Uyarılacak kişi", sebep="Sebep")
@commands.has_permissions(manage_messages=True)
async def warn(ctx, uye: discord.Member, *, sebep: str = "Sebep belirtilmedi"):
    """Üyeyi uyar (DM atar, çok uyarıda otomatik susturur)"""
    if uye.bot:
        return await ctx.send("❌ Botları uyaramazsın.")
    liste = uyarilar.setdefault(ctx.guild.id, {}).setdefault(uye.id, [])
    liste.append((sebep[:200], ctx.author.id, int(time.time())))
    veri_kaydet()
    await dm_gonder(uye, f"⚠️ **{ctx.guild.name}** sunucusunda uyarıldın ({len(liste)}. uyarı).\nSebep: {sebep}")

    ek = ""
    if OTOMATIK_UYARI_SINIRI and len(liste) % OTOMATIK_UYARI_SINIRI == 0:
        ok, _ = hiyerarsi_kontrol(ctx, uye)
        if ok and ctx.guild.me.guild_permissions.moderate_members:
            try:
                await uye.timeout(
                    datetime.timedelta(minutes=OTOMATIK_TIMEOUT_DK),
                    reason=f"Otomatik: {len(liste)} uyarı",
                )
                ek = f"\n🔇 {len(liste)} uyarıya ulaştığı için **{OTOMATIK_TIMEOUT_DK} dakika** susturuldu."
            except discord.HTTPException:
                pass
    await ctx.send(
        f"⚠️ **{uye}** uyarıldı ({len(liste)}. uyarı). Sebep: {sebep}{ek}",
        allowed_mentions=NO_PING,
    )


@bot.hybrid_command(name="warnings", aliases=["uyarilar", "uyarılar"], usage="[@kişi]")
@app_commands.describe(uye="Uyarılarına bakılacak kişi")
@commands.has_permissions(manage_messages=True)
async def warnings(ctx, uye: discord.Member = None):
    """Üyenin uyarılarını göster"""
    uye = uye or ctx.author
    liste = uyarilar.get(ctx.guild.id, {}).get(uye.id, [])
    if not liste:
        return await ctx.send(f"✅ **{uye}** kişisinin uyarısı yok.", allowed_mentions=NO_PING)
    satirlar = [
        f"**{i}.** {sebep} — <@{yetkili}> (<t:{zaman}:R>)"
        for i, (sebep, yetkili, zaman) in enumerate(liste[-10:], start=1)
    ]
    embed = discord.Embed(
        title=f"⚠️ {uye} uyarıları ({len(liste)})",
        description="\n".join(satirlar),
        color=discord.Color.orange(),
    )
    await ctx.send(embed=embed, allowed_mentions=NO_PING)


@bot.hybrid_command(name="clearwarns", aliases=["uyarisil", "uyarısil"], usage="@kişi")
@app_commands.describe(uye="Uyarıları silinecek kişi")
@commands.has_permissions(manage_messages=True)
async def clearwarns(ctx, uye: discord.Member):
    """Üyenin tüm uyarılarını sil"""
    uyarilar.get(ctx.guild.id, {}).pop(uye.id, None)
    veri_kaydet()
    await ctx.send(f"🧽 **{uye}** kişisinin uyarıları silindi.", allowed_mentions=NO_PING)


@bot.hybrid_command(name="nick", aliases=["takmaad"], usage="@kişi [yeni isim]")
@app_commands.describe(uye="Kişi", isim="Yeni takma ad (boş bırakırsan sıfırlanır)")
@commands.has_permissions(manage_nicknames=True)
@commands.bot_has_permissions(manage_nicknames=True)
async def nick(ctx, uye: discord.Member, *, isim: str = None):
    """Üyenin takma adını değiştir (isim yazmazsan sıfırlanır)"""
    ok, mesaj = hiyerarsi_kontrol(ctx, uye)
    if not ok and uye.id != ctx.author.id:
        return await ctx.send(mesaj)
    await uye.edit(nick=isim[:32] if isim else None, reason=f"{ctx.author}")
    if isim:
        await ctx.send(f"✏️ Takma ad **{isim[:32]}** olarak değiştirildi.", allowed_mentions=NO_PING)
    else:
        await ctx.send("✏️ Takma ad sıfırlandı.")


@bot.hybrid_command(name="rolver", aliases=["addrole"], usage="@kişi @rol")
@app_commands.describe(uye="Rol verilecek kişi", rol="Verilecek rol")
@commands.has_permissions(manage_roles=True)
@commands.bot_has_permissions(manage_roles=True)
async def rolver(ctx, uye: discord.Member, rol: discord.Role):
    """Üyeye rol ver"""
    if rol >= ctx.guild.me.top_role or (
        ctx.author.id != ctx.guild.owner_id and rol >= ctx.author.top_role
    ):
        return await ctx.send("❌ Bu rol senin ya da benim yetkimin üstünde.")
    await uye.add_roles(rol, reason=f"{ctx.author}")
    await ctx.send(f"✅ **{uye}** kişisine **{rol.name}** rolü verildi.", allowed_mentions=NO_PING)


@bot.hybrid_command(name="rolal", aliases=["removerole"], usage="@kişi @rol")
@app_commands.describe(uye="Rolü alınacak kişi", rol="Alınacak rol")
@commands.has_permissions(manage_roles=True)
@commands.bot_has_permissions(manage_roles=True)
async def rolal(ctx, uye: discord.Member, rol: discord.Role):
    """Üyeden rol al"""
    if rol >= ctx.guild.me.top_role or (
        ctx.author.id != ctx.guild.owner_id and rol >= ctx.author.top_role
    ):
        return await ctx.send("❌ Bu rol senin ya da benim yetkimin üstünde.")
    await uye.remove_roles(rol, reason=f"{ctx.author}")
    await ctx.send(f"✅ **{uye}** kişisinden **{rol.name}** rolü alındı.", allowed_mentions=NO_PING)


# ----------------------------------------------------------------------
# Bilgi komutları
# ----------------------------------------------------------------------
@bot.hybrid_command(name="ping")
async def ping(ctx):
    """Botun gecikmesi"""
    await ctx.send(f"🏓 Pong! **{round(bot.latency * 1000)} ms**")


@bot.hybrid_command(name="uptime", aliases=["calisma"])
async def uptime(ctx):
    """Bot ne kadardır açık"""
    await ctx.send(f"⏱️ Bot **{sure_yaz(time.time() - BASLANGIC)}** önce başladı.")


class SunucuDavetView(discord.ui.View):
    """td!sunucular sayfasındaki sunuculara tek tıkla davet linki üretir (sadece bot sahibi).
    Davetler 10 dakika geçerli ve tek kullanımlıktır; sunucunun denetim kaydında botun adıyla görünür."""

    def __init__(self, sunucular):
        super().__init__(timeout=300)
        self.sunucular = list(sunucular)
        sec = discord.ui.Select(
            placeholder="🔗 Katılmak istediğin sunucuyu seç...",
            options=[discord.SelectOption(label=g.name[:100] or "?", value=str(g.id),
                                          description=f"{g.member_count or '?'} üye • ID {g.id}"[:100])
                     for g in self.sunucular[:25]])
        sec.callback = self.sec_callback
        self.add_item(sec)

    async def interaction_check(self, it):
        if await bot.is_owner(it.user):
            return True
        await it.response.send_message("❌ Bu menü sadece bot sahibine ait.", ephemeral=True)
        return False

    @staticmethod
    async def davet_olustur(g):
        """(link, hata) döner. Botun davet oluşturabildiği ilk kanalda 10 dk'lık, tek kullanımlık davet açar."""
        me = g.me or g.get_member(bot.user.id)
        adaylar = []
        if g.system_channel is not None:
            adaylar.append(g.system_channel)
        adaylar += [c for c in g.text_channels if c not in adaylar]
        adaylar += list(g.voice_channels)
        for k in adaylar:
            if me is None or not k.permissions_for(me).create_instant_invite:
                continue
            try:
                d = await k.create_invite(max_age=600, max_uses=1, unique=True,
                                          reason="Bot sahibi katılmak için davet istedi")
                return d.url, None
            except discord.HTTPException:
                continue
        return None, "Davet oluşturma (Create Invite) yetkim yok"

    async def sec_callback(self, it):
        g = bot.get_guild(int(it.data["values"][0]))
        await it.response.defer(ephemeral=True, thinking=True)
        if g is None:
            return await it.followup.send("❌ Bot artık bu sunucuda değil.", ephemeral=True)
        link, hata = await self.davet_olustur(g)
        ad = discord.utils.escape_markdown(g.name)
        if link:
            await it.followup.send(f"✅ **{ad}**\n{link}\n_10 dakika geçerli, tek kullanımlık._", ephemeral=True)
        else:
            await it.followup.send(f"❌ **{ad}**: {hata}", ephemeral=True)

    @discord.ui.button(label="Sayfadakilerin hepsine katıl", emoji="🚪", style=discord.ButtonStyle.success, row=1)
    async def hepsi(self, it, button):
        await it.response.defer(ephemeral=True, thinking=True)
        satirlar = []
        for g in self.sunucular:
            link, hata = await self.davet_olustur(g)
            ad = discord.utils.escape_markdown(g.name)[:60]
            satirlar.append(f"✅ **{ad}** → {link}" if link else f"❌ **{ad}**: {hata}")
            await asyncio.sleep(0.6)          # Discord hız sınırına takılmamak için
        parca, mesajlar = "", []
        for satir in satirlar:
            if len(parca) + len(satir) + 1 > 1900:
                mesajlar.append(parca)
                parca = ""
            parca += satir + "\n"
        if parca:
            mesajlar.append(parca)
        for m in mesajlar or ["Bu sayfada sunucu yok."]:
            await it.followup.send(m, ephemeral=True, suppress_embeds=True)
        await it.followup.send("_Davetler 10 dakika geçerli ve tek kullanımlık._", ephemeral=True)


@bot.hybrid_command(name="sunucular", aliases=["sunucularim", "guilds", "serverlist"], usage="[sayfa]")
async def sunucular(ctx, sayfa: int = 1):
    """🌐 Botun bulunduğu sunucuları listele (sadece bot sahibi)"""
    if not await bot.is_owner(ctx.author):
        return await ctx.send("❌ Bu komutu sadece bot sahibi kullanabilir.", ephemeral=True)
    liste = sorted(bot.guilds, key=lambda x: x.member_count or 0, reverse=True)
    if not liste:
        return await ctx.send("Bot hiçbir sunucuda değil.", ephemeral=True)
    boyut = 15
    toplam_sayfa = max(1, (len(liste) + boyut - 1) // boyut)
    sayfa = min(max(sayfa, 1), toplam_sayfa)
    baslangic = (sayfa - 1) * boyut
    satirlar = []
    for i, g in enumerate(liste[baslangic:baslangic + boyut], start=baslangic + 1):
        sahip = f"<@{g.owner_id}>" if g.owner_id else "?"
        satirlar.append(f"**{i}. {discord.utils.escape_markdown(g.name)}**\n"
                        f"　ID: `{g.id}` • 👥 {g.member_count or '?'} • 👑 {sahip}")
    toplam_uye = sum(g.member_count or 0 for g in liste)
    embed = discord.Embed(
        title=f"🌐 Bot {len(liste)} sunucuda",
        description="\n".join(satirlar)[:4000],
        color=discord.Color.blurple(),
    )
    embed.set_footer(text=f"Sayfa {sayfa}/{toplam_sayfa} • toplam {toplam_uye} üye"
                          + (f" • td!sunucular {sayfa + 1}" if sayfa < toplam_sayfa else ""))
    embed.add_field(name="🔗 Katılmak için", value="Aşağıdaki menüden sunucuyu seç ya da sayfadakilerin hepsi için yeşil butona bas.", inline=False)
    await ctx.send(embed=embed, view=SunucuDavetView(liste[baslangic:baslangic + boyut]), allowed_mentions=NO_PING, ephemeral=True)


BASLANGIC_ZAMANI = time.time()


def _gizle(metin):
    """Konsola/loga giden hata metninden token ve API anahtarlarını siler."""
    import re as _re
    metin = str(metin)
    for ad in ("DISCORD_TOKEN", "GEMINI_KEY", "GEMINI_PREMIUM_KEY", "YT_PROXY", "YT_COOKIES"):
        deger = os.getenv(ad, "").strip()
        if len(deger) >= 6:
            metin = metin.replace(deger, f"<{ad}>")
    metin = _re.sub(r"(?i)(key|token|api_key|apikey|password|secret)=([^&\s'\"]+)", r"\1=<gizli>", metin)
    return _re.sub(r"[A-Za-z0-9_\-]{24}\.[A-Za-z0-9_\-]{6}\.[A-Za-z0-9_\-]{27,}", "<discord-token>", metin)


def surum_embed(guncelleme=False, eski=None):
    """td!surum ve otomatik güncelleme duyurusu için sürüm kartı (sarı-siyah tema)."""
    ilk = DEGISIKLIKLER.split("\n")[0]
    govde = ilk.split(":", 1)[1].strip() if ":" in ilk else ilk
    if " • " in govde:
        maddeler = [m.strip(" •") for m in govde.split(" • ") if m.strip(" •")]
        metin = "\n".join(f"▸ {m}" for m in maddeler)
    else:
        metin = govde
    e = discord.Embed(title=(f"✅ Güncellendim!  ·  THEDLAX v{SURUM}" if guncelleme else f"⚡ THEDLAX v{SURUM}"),
                      description=("**✨ Yenilikler**\n" + metin)[:4000], color=0xFFCC00)
    try:
        if bot.user is not None:
            e.set_thumbnail(url=bot.user.display_avatar.url)
    except Exception:
        pass
    e.add_field(name="🏷️ Sürüm", value=f"`v{SURUM}`" + (f"\n_önceki: `v{eski}`_" if eski and eski != SURUM else ""), inline=True)
    e.add_field(name="🌐 Sunucu", value=f"**{len(bot.guilds)}**", inline=True)
    sa, dk = divmod(int(time.time() - BASLANGIC_ZAMANI) // 60, 60)
    e.add_field(name="⏱️ Çalışma", value=f"{sa} sa {dk} dk", inline=True)
    yuklu = sum(1 for v in MODUL_DURUM.values() if str(v).startswith("✅"))
    e.add_field(name="🧩 Modül", value=f"{yuklu}/{len(MODUL_DURUM)}", inline=True)
    e.add_field(name="📡 Ping", value=f"{round(bot.latency * 1000)} ms", inline=True)
    e.add_field(name="⌨️ Komut", value=f"{len(bot.commands)}", inline=True)
    e.set_footer(text="Tüm komutlar için: td!yardim  •  THEDLAX-BOT")
    return e


@bot.hybrid_command(name="surum", aliases=["version", "yenilikler"])
async def surum(ctx):
    """Botun sürümü ve son yenilikler"""
    embed = surum_embed()                                # sadece güncel sürümün yenilikleri
    banner = await yardim_banner_al("THEDLAX BOT", f"Sürüm {SURUM}")
    if banner:
        embed.set_image(url="attachment://surum.gif")
        return await ctx.send(embed=embed, file=discord.File(io.BytesIO(banner), "surum.gif"))
    await ctx.send(embed=embed)


@bot.hybrid_command(name="avatar", aliases=["pp"], usage="[@kişi]")
@app_commands.describe(uye="Profil fotoğrafına bakılacak kişi")
async def avatar(ctx, uye: discord.Member = None):
    """Profil fotoğrafını büyük göster"""
    uye = uye or ctx.author
    embed = discord.Embed(title=f"🖼️ {uye.display_name}", color=discord.Color.blurple())
    embed.set_image(url=uye.display_avatar.url)
    await ctx.send(embed=embed)


@bot.hybrid_command(name="userinfo", aliases=["kullanici", "kullanıcı", "ui"], usage="[@kişi]")
@app_commands.describe(uye="Bilgisine bakılacak kişi")
async def userinfo(ctx, uye: discord.Member = None):
    """Kullanıcı bilgileri"""
    uye = uye or ctx.author
    roller = [r.mention for r in reversed(uye.roles) if r != ctx.guild.default_role]
    embed = discord.Embed(title=f"👤 {uye}", color=uye.color)
    embed.set_thumbnail(url=uye.display_avatar.url)
    embed.add_field(name="ID", value=str(uye.id), inline=True)
    embed.add_field(name="Bot mu?", value="Evet" if uye.bot else "Hayır", inline=True)
    embed.add_field(
        name="Hesap açılışı",
        value=discord.utils.format_dt(uye.created_at, "F"),
        inline=False,
    )
    if uye.joined_at:
        embed.add_field(
            name="Sunucuya katılış",
            value=discord.utils.format_dt(uye.joined_at, "F"),
            inline=False,
        )
    roller_yazi = " ".join(roller[:15]) or "Yok"
    if len(roller) > 15:
        roller_yazi += f" (+{len(roller) - 15})"
    embed.add_field(name=f"Roller ({len(roller)})", value=roller_yazi, inline=False)
    await ctx.send(embed=embed, allowed_mentions=NO_PING)


@bot.hybrid_command(name="serverinfo", aliases=["sunucu", "si"])
async def serverinfo(ctx):
    """Sunucu bilgileri"""
    g = ctx.guild
    embed = discord.Embed(title=f"🏠 {g.name}", color=discord.Color.blurple())
    if g.icon:
        embed.set_thumbnail(url=g.icon.url)
    embed.add_field(name="Sahip", value=f"<@{g.owner_id}>", inline=True)
    embed.add_field(name="Üye sayısı", value=str(g.member_count), inline=True)
    embed.add_field(name="Kanal", value=f"{len(g.text_channels)} yazı / {len(g.voice_channels)} ses", inline=True)
    embed.add_field(name="Rol sayısı", value=str(len(g.roles)), inline=True)
    embed.add_field(name="Boost", value=f"Seviye {g.premium_tier} ({g.premium_subscription_count})", inline=True)
    embed.add_field(name="ID", value=str(g.id), inline=True)
    embed.add_field(name="Kuruluş", value=discord.utils.format_dt(g.created_at, "F"), inline=False)
    await ctx.send(embed=embed, allowed_mentions=NO_PING)


@bot.hybrid_command(name="rolbilgi", aliases=["roleinfo"], usage="@rol")
@app_commands.describe(rol="Bilgisine bakılacak rol")
async def rolbilgi(ctx, rol: discord.Role):
    """Rol bilgileri"""
    embed = discord.Embed(title=f"🏷️ {rol.name}", color=rol.color)
    embed.add_field(name="ID", value=str(rol.id), inline=True)
    embed.add_field(name="Üye sayısı", value=str(len(rol.members)), inline=True)
    embed.add_field(name="Sıra", value=str(rol.position), inline=True)
    embed.add_field(name="Etiketlenebilir", value="Evet" if rol.mentionable else "Hayır", inline=True)
    embed.add_field(name="Ayrı gösterilir", value="Evet" if rol.hoist else "Hayır", inline=True)
    embed.add_field(name="Oluşturulma", value=discord.utils.format_dt(rol.created_at, "F"), inline=False)
    await ctx.send(embed=embed)


@bot.hybrid_command(name="snipe", aliases=["sonsilinen"])
async def snipe(ctx):
    """Kanalda en son silinen mesajı göster"""
    veri = silinenler.get(ctx.channel.id)
    if not veri:
        return await ctx.send("🤷 Bu kanalda silinen mesaj bulamadım.")
    yazar, icerik, zaman = veri
    embed = discord.Embed(description=icerik[:2000], color=discord.Color.red())
    embed.set_author(name=yazar)
    embed.set_footer(text="Son silinen mesaj")
    embed.timestamp = datetime.datetime.fromtimestamp(zaman, datetime.timezone.utc)
    await ctx.send(embed=embed, allowed_mentions=NO_PING)


# ----------------------------------------------------------------------
# Araçlar ve eğlence
# ----------------------------------------------------------------------
@bot.hybrid_command(name="say", aliases=["söyle", "soyle"], usage="<mesaj>")
@app_commands.describe(mesaj="Botun söyleyeceği mesaj")
@commands.has_permissions(manage_messages=True)
async def say(ctx, *, mesaj: str):
    """Bot senin yazdığını söylesin"""
    if ctx.interaction is not None:
        await ctx.send("✅ Gönderildi.", ephemeral=True)
        await ctx.channel.send(mesaj[:2000], allowed_mentions=NO_PING)
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    await ctx.send(mesaj[:2000], allowed_mentions=NO_PING)


@bot.hybrid_command(name="embed", usage="Başlık | Açıklama")
@app_commands.describe(metin="Başlık | Açıklama")
@commands.has_permissions(manage_messages=True)
async def embed_komutu(ctx, *, metin: str):
    """Şık bir embed mesaj gönder"""
    if "|" in metin:
        baslik, aciklama = [p.strip() for p in metin.split("|", 1)]
    else:
        baslik, aciklama = "", metin.strip()
    embed = discord.Embed(
        title=baslik[:256] or None,
        description=aciklama[:4000] or None,
        color=discord.Color.blurple(),
    )
    embed.set_footer(text=f"{ctx.author.display_name} tarafından")
    if ctx.interaction is not None:
        await ctx.send("✅ Gönderildi.", ephemeral=True)
        await ctx.channel.send(embed=embed, allowed_mentions=NO_PING)
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    await ctx.send(embed=embed, allowed_mentions=NO_PING)


@bot.hybrid_command(name="anket", aliases=["poll"], usage="Soru | Seçenek1 | Seçenek2 ...")
@app_commands.describe(metin="Soru | Seçenek1 | Seçenek2 ...")
@commands.has_permissions(manage_messages=True)
async def anket(ctx, *, metin: str):
    """Anket başlat (seçenek yazmazsan 👍/👎 olur, en fazla 10 seçenek)"""
    parcalar = [p.strip() for p in metin.split("|") if p.strip()]
    soru, secenekler = parcalar[0], parcalar[1:11]
    emojiler = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
    if secenekler:
        aciklama = "\n".join(f"{emojiler[i]} {s}" for i, s in enumerate(secenekler))
    else:
        aciklama = "👍 Evet   |   👎 Hayır"
    embed = discord.Embed(title=f"📊 {soru[:250]}", description=aciklama, color=discord.Color.green())
    embed.set_footer(text=f"{ctx.author.display_name} başlattı")
    if ctx.interaction is not None:
        await ctx.send("✅ Anket başlatıldı.", ephemeral=True)
        mesaj = await ctx.channel.send(embed=embed)
    else:
        mesaj = await ctx.send(embed=embed)
    tepkiler = emojiler[: len(secenekler)] if secenekler else ["👍", "👎"]
    for e in tepkiler:
        try:
            await mesaj.add_reaction(e)
        except discord.HTTPException:
            break


@bot.hybrid_command(name="zar", aliases=["dice"], usage="[kaç yüzlü, varsayılan 6]")
@app_commands.describe(yuz="Zarın yüz sayısı (varsayılan 6)")
async def zar(ctx, yuz: int = 6):
    """Zar at"""
    if yuz < 2 or yuz > 1000000:
        return await ctx.send("❌ Zarın yüz sayısı 2 ile 1000000 arasında olmalı.")
    await ctx.send(f"🎲 {ctx.author.mention} zar attı: **{random.randint(1, yuz)}** (1-{yuz})", allowed_mentions=NO_PING)


@bot.hybrid_command(name="yazitura", aliases=["yazıtura", "coinflip"])
async def yazitura(ctx):
    """Yazı tura at"""
    await ctx.send(f"🪙 **{random.choice(['Yazı', 'Tura'])}** geldi!")


@bot.hybrid_command(name="sec", aliases=["seç", "choose"], usage="seçenek1 | seçenek2 | ...")
@app_commands.describe(secenekler="a | b | c şeklinde seçenekler")
async def sec(ctx, *, secenekler: str):
    """Seçeneklerden birini rastgele seç"""
    liste = [s.strip() for s in secenekler.split("|") if s.strip()]
    if len(liste) < 2:
        return await ctx.send("❌ En az 2 seçenek yaz, aralarına `|` koy.")
    await ctx.send(f"🤔 Bence: **{random.choice(liste)[:500]}**", allowed_mentions=NO_PING)


@bot.hybrid_command(name="sor", aliases=["8ball"], usage="<soru>")
@app_commands.describe(soru="Sihirli 8 topa sorun")
async def sor(ctx, *, soru: str):
    """Sihirli 8 topa soru sor"""
    cevaplar = [
        "Kesinlikle evet.", "Bence evet.", "Büyük ihtimalle.", "Görünüşe göre evet.",
        "Şu an belli değil, tekrar sor.", "Bilemiyorum.", "Şimdi söylemesem daha iyi.",
        "Pek sanmıyorum.", "Cevabım hayır.", "Kesinlikle hayır.", "Hiç sanmıyorum.",
    ]
    await ctx.send(f"🎱 {random.choice(cevaplar)}")


@bot.hybrid_command(name="hesapla", aliases=["calc"], usage="<işlem>  örn: 5*(3+2)")
@app_commands.describe(ifade="İşlem, örn: 5*(3+2)")
async def hesapla(ctx, *, ifade: str):
    """Hesap makinesi (+ - * / // % ** ^)"""
    ifade = ifade.replace("^", "**").replace(",", ".").replace("x", "*").replace("×", "*")
    if len(ifade) > 100:
        return await ctx.send("❌ İfade çok uzun.")
    try:
        sonuc = guvenli_hesapla(ifade)
    except Exception:
        return await ctx.send("❌ Hesaplayamadım. Örnek: `td!hesapla 5*(3+2)`")
    if isinstance(sonuc, float) and sonuc.is_integer():
        sonuc = int(sonuc)
    await ctx.send(f"🧮 `{ifade}` = **{str(sonuc)[:200]}**")


@bot.hybrid_command(name="hatirlat", aliases=["hatırlat", "remind"], usage="<süre> <mesaj>")
@app_commands.describe(
    sure="Ne kadar sonra: 10m, 2h, 1d, 1h30m (en fazla 7 gün)",
    mesaj="Hatırlatılacak şey",
)
async def hatirlat(ctx, sure: str, *, mesaj: str):
    """Belirli süre sonra seni etiketleyip hatırlatır (bot kapansa da unutmaz)"""
    saniye = sure_coz(sure, "dk")
    if saniye is None or saniye < 5 or saniye > 7 * 86400:
        return await ctx.send("❌ Süreyi `10m`, `2h` ya da `1d` gibi yaz (5 saniye - 7 gün).")
    kayit = {
        "kanal": ctx.channel.id,
        "kullanici": ctx.author.id,
        "zaman": time.time() + saniye,
        "mesaj": mesaj[:1500],
    }
    hatirlatmalar.append(kayit)
    veri_kaydet()
    hatirlatma_baslat(kayit)
    await ctx.send(f"⏰ Tamam, **{sure_yaz(saniye)}** sonra hatırlatacağım.")


@bot.hybrid_command(name="fake", aliases=["fakemesaj"], usage="@kişi <mesaj>")
@app_commands.describe(kisi="Taklit edilecek kişi", mesaj="Göndereceği mesaj")
@commands.has_permissions(administrator=True)
@commands.bot_has_permissions(manage_webhooks=True)
async def fake(ctx, kisi: discord.Member, *, mesaj: str):
    """Etiketlenen kişinin adı ve profil fotoğrafıyla mesaj at"""
    mesaj = mesaj[:2000]
    if ctx.interaction is not None:
        await ctx.defer(ephemeral=True)

    # Thread içindeyse webhook ana kanalda aranır
    thread = None
    kanal = ctx.channel
    if isinstance(ctx.channel, discord.Thread):
        thread = ctx.channel
        kanal = ctx.channel.parent

    # Kanalda botun webhook'u varsa onu kullan, yoksa oluştur
    hooks = await kanal.webhooks()
    hook = next(
        (h for h in hooks if h.name == "THEDLAX-fake" and h.user and h.user.id == bot.user.id),
        None,
    )
    if hook is None:
        hook = await kanal.create_webhook(name="THEDLAX-fake")

    kwargs = {}
    if thread is not None:
        kwargs["thread"] = thread

    try:
        await hook.send(
            content=mesaj,
            username=kisi.display_name[:80],
            avatar_url=kisi.display_avatar.url,
            allowed_mentions=NO_PING,
            **kwargs,
        )
    except discord.HTTPException:
        await ctx.send("❌ Bu kişinin adıyla mesaj atılamadı (isim Discord kurallarına uymuyor olabilir).")
        return

    # Slash ile kullanıldıysa sadece sana görünen onay, normal komutta komut mesajını sil
    if ctx.interaction is not None:
        await ctx.send("✅ Gönderildi.", ephemeral=True)
    else:
        try:
            await ctx.message.delete()
        except Exception:
            pass


@fake.error
async def fake_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Bu komutu sadece **Yönetici** yetkisi olanlar kullanabilir.")
    elif isinstance(error, commands.MemberNotFound):
        await ctx.send("❌ Kişiyi bulamadım. Etiketle: `td!fake @kişi mesaj`")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("Kullanım: `td!fake @kişi mesaj`")
    elif isinstance(error, commands.BotMissingPermissions):
        await ctx.send("❌ Benim **Webhook Yönet** yetkim yok.")


# ----------------------------------------------------------------------
# Yardım
# ----------------------------------------------------------------------
YARDIM_ANA = {
    "🛡️ Moderasyon": (
        "`kick @kişi [sebep]` Sunucudan at\n"
        "`ban @kişi/ID [sebep]` Yasakla\n"
        "`unban <ID>` Yasağı kaldır\n"
        "`timeout @kişi <süre> [sebep]` Sustur\n"
        "`untimeout @kişi` Susturmayı kaldır\n"
        "`temizle <1-100> [@kişi]` Mesaj sil\n"
        "`warn @kişi [sebep]` Uyar (3 uyarıda otomatik susturur)\n"
        "`warnings [@kişi]` Uyarıları göster\n"
        "`clearwarns @kişi` Uyarıları sil\n"
        "`nick @kişi [isim]` Takma ad\n"
        "`rolver @kişi @rol` Rol ver\n"
        "`rolal @kişi @rol` Rol al"
    ),
    "🔧 Kanal": (
        "`yavasmod <süre> [#kanal]` Yavaş mod (0 = kapat)\n"
        "`lock [#kanal]` / `unlock [#kanal]` Kilitle / aç\n"
        "`gizle [#kanal]` / `goster [#kanal]` Gizle / göster"
    ),
    "ℹ️ Bilgi": (
        "`ping` Gecikme\n"
        "`uptime` Bot ne kadardır açık\n"
        "`surum` Sürüm ve yenilikler\n"
        "`avatar [@kişi]` Profil fotoğrafı\n"
        "`userinfo [@kişi]` Kullanıcı bilgisi\n"
        "`serverinfo` Sunucu bilgisi\n"
        "`rolbilgi @rol` Rol bilgisi\n"
        "`snipe` Son silinen mesaj"
    ),
    "🎮 Araçlar ve Eğlence": (
        "`ai <soru>` Yapay zekayla sohbet (konuşmayı hatırlar, botu etiketleyebilir ya da mesajına yanıt verebilirsin)\n"
        "`aisifirla` AI hafızanı temizle\n"
        "`afk [sebep]` AFK ol (mesaj yazınca çıkarsın)\n"
        "`say <mesaj>` Bot söylesin\n"
        "`embed Başlık | Açıklama` Embed mesaj\n"
        "`anket Soru | Seçenek1 | Seçenek2` Anket\n"
        "`zar [yüz]` Zar at\n"
        "`yazitura` Yazı tura\n"
        "`sec a | b | c` Rastgele seç\n"
        "`sor <soru>` Sihirli 8 top\n"
        "`hesapla <işlem>` Hesap makinesi\n"
        "`hatirlat <süre> <mesaj>` Hatırlatıcı\n"
        "`fake @kişi <mesaj>` Kişinin adıyla mesaj (sadece Yönetici)"
    ),
}


def yardim_ad_temizle(ad):
    """Kategori adlarından sürüm etiketlerini ve 'yeni' yazılarını kaldırır: '✨ Yeni (v1.7)' -> '✨ Ekstralar'."""
    ad = re.sub(r"\s*\(v?\d+(?:\.\d+)*\)", "", ad)
    ad = re.sub(r"\bv\d+(?:\.\d+)*\s+", "", ad).strip()
    return {"✨ Yeni": "✨ Ekstralar", "✨ Komutları": "✨ Ek Komutlar"}.get(ad, ad)


def yardim_sayfalari():
    sayfalar = {}

    def ekle(ad, metin):
        ad = yardim_ad_temizle(ad)
        sayfalar[ad] = (sayfalar[ad] + "\n" + metin) if ad in sayfalar else metin

    for ad, metin in YARDIM_ANA.items():
        ekle(ad, metin)
    if EK_KOMUTLAR:
        ekle("✨ Ek Komutlar", "\n".join(EK_KOMUTLAR))
    for ad, satirlar in EK_KATEGORILER.items():
        ekle(ad, "\n".join(satirlar))
    return sayfalar


# ---- Yardım menüsü: yeşil-siyah çerçeve, hareketli banner, animasyonlu tuşlar ----
YARDIM_MAVI = 0xFFCC00      # (eski ad) artık sarı-siyah tema rengi (yarı siyah tema)
YARDIM_YUKLEME = ["▱▱▱▱▱▱▱▱▱▱ **%0**", "▰▰▰▱▱▱▱▱▱▱ **%30**", "▰▰▰▰▰▰▱▱▱▱ **%60**",
                  "▰▰▰▰▰▰▰▰▱▱ **%85**", "▰▰▰▰▰▰▰▰▰▰ **%100**"]
try:
    from PIL import Image, ImageDraw, ImageFont
    PIL_VAR = True
except Exception:
    PIL_VAR = False
_banner_onbellek = {}


def _yazi_tipi(boyut, kalin=True):
    for yol in (("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf") if kalin
                else ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf", "arial.ttf")):
        try:
            return ImageFont.truetype(yol, boyut)
        except OSError:
            continue
    try:
        return ImageFont.load_default(boyut)
    except TypeError:
        return ImageFont.load_default()


def yardim_banner_olustur(ad="THEDLAX BOT", alt="Yardım Merkezi"):
    """Yarı siyah + sarı tema: siyah zemin, altın harfler üzerinden geçen parlama (shine) ve yanıp sönen yıldızlar,
    altta kayan sarı-siyah şerit. Yazılar sabit durur (süzülme yok). Sonsuz döngü GIF; ayrı thread'de çalışır."""
    import math
    import io as _io
    W, H, N = 760, 190, 30
    zemin = Image.new("RGB", (W, H))
    px = zemin.load()
    for y in range(H):
        for x in range(W):
            t = (y / H) * 0.6 + (x / W) * 0.4
            px[x, y] = (int(10 + 26 * t * t), int(10 + 20 * t * t), int(10 + 2 * t * t))
    boyut = 60
    f_baslik = _yazi_tipi(boyut)
    olcu = ImageDraw.Draw(zemin)
    while olcu.textlength(ad, font=f_baslik) > W - 100 and boyut > 22:
        boyut -= 4
        f_baslik = _yazi_tipi(boyut)
    f_alt = _yazi_tipi(24, False)
    bx = int((W - olcu.textlength(ad, font=f_baslik)) / 2)
    by = 36
    # altın harf maskesi (parlama sadece harflerin üstünde görünür)
    maske = Image.new("L", (W, H), 0)
    ImageDraw.Draw(maske).text((bx, by), ad, font=f_baslik, fill=255)
    altin = Image.new("RGB", (W, H))
    ap = altin.load()
    for y in range(H):
        for x in range(W):
            k = min(1.0, max(0.0, (y - by) / (boyut * 1.1)))
            ap[x, y] = (255, int(214 - 40 * k), int(40 - 30 * k))
    yildizlar = [(70, 48, 0.0), (150, 150, 1.7), (255, 36, 3.1), (520, 150, 0.9), (640, 44, 2.4), (705, 128, 4.0), (360, 156, 5.2), (455, 30, 3.8)]
    alt_x = int((W - olcu.textlength(alt, font=f_alt)) / 2)
    kareler = []
    for i in range(N):
        ilerleme = i / N
        kare = zemin.copy()
        kare.paste(altin, (0, 0), maske)
        # parlama: harflerin üzerinden soldan sağa geçen eğik beyaz ışık
        pk = Image.new("L", (W, H), 0)
        pd = ImageDraw.Draw(pk)
        cx = -120 + (W + 240) * ilerleme
        pd.polygon([(cx - 26, 0), (cx + 4, 0), (cx - 34 + 60, H), (cx - 64 + 60, H)], fill=190)
        from PIL import ImageChops
        parla = ImageChops.multiply(pk, maske)
        beyaz = Image.new("RGB", (W, H), (255, 250, 220))
        kare.paste(beyaz, (0, 0), parla)
        c = ImageDraw.Draw(kare)
        c.text((alt_x, 118), alt, font=f_alt, fill=(235, 235, 235))
        for sx, sy, f in yildizlar:           # yanıp sönen dört köşeli yıldızlar
            a = 0.5 + 0.5 * math.sin(2 * math.pi * ilerleme * 2 + f)
            r = 2 + 5 * a
            ton = (255, int(190 + 60 * a), int(40 + 150 * a))
            c.polygon([(sx, sy - r * 1.6), (sx + r * 0.4, sy - r * 0.4), (sx + r * 1.6, sy), (sx + r * 0.4, sy + r * 0.4),
                       (sx, sy + r * 1.6), (sx - r * 0.4, sy + r * 0.4), (sx - r * 1.6, sy), (sx - r * 0.4, sy - r * 0.4)], fill=ton)
        # alt şerit: kayan sarı-siyah çizgiler
        sh = 14
        c.rectangle((18, H - 18 - sh, W - 19, H - 18), fill=(14, 14, 14))
        kayma = int(ilerleme * 56)
        for sx in range(-60 + kayma, W, 28 * 2):
            c.polygon([(sx, H - 18), (sx + 28, H - 18), (sx + 28 + sh, H - 18 - sh), (sx + sh, H - 18 - sh)], fill=(255, 204, 0))
        c.rounded_rectangle((6, 6, W - 7, H - 7), radius=22, outline=(255, 204, 0), width=3)
        kareler.append(kare)
    palet = kareler[N // 3].quantize(colors=220, dither=0)
    kareler = [k.quantize(palette=palet, dither=0) for k in kareler]
    cikti = _io.BytesIO()
    kareler[0].save(cikti, format="GIF", save_all=True, append_images=kareler[1:], duration=60, loop=0, disposal=1)
    return cikti.getvalue()


def hosgeldin_gif_olustur(isim, sunucu, uye_no, avatar_bayt):
    """Yarı siyah + sarı tema hoş geldin GIF'i: nabız atan avatar halkası, parlayan başlık, yanıp sönen yıldızlar. Ayrı thread'de çalışır."""
    import math
    import io as _io
    from PIL import ImageChops
    W, H, N = 640, 220, 24
    zemin = Image.new("RGB", (W, H))
    px = zemin.load()
    for y in range(H):
        for x in range(W):
            t = (y / H) * 0.6 + (x / W) * 0.4
            px[x, y] = (int(10 + 24 * t * t), int(10 + 18 * t * t), int(10 + 2 * t * t))
    try:
        av = Image.open(_io.BytesIO(avatar_bayt)).convert("RGB").resize((110, 110))
    except Exception:
        av = Image.new("RGB", (110, 110), (40, 40, 40))
    maske_av = Image.new("L", (110, 110), 0)
    ImageDraw.Draw(maske_av).ellipse((0, 0, 109, 109), fill=255)
    f_b = _yazi_tipi(46)
    f_i = _yazi_tipi(26)
    f_k = _yazi_tipi(17, False)
    isim = isim if len(isim) <= 22 else isim[:21] + "…"
    maske = Image.new("L", (W, H), 0)
    ImageDraw.Draw(maske).text((190, 36), "HOŞ GELDİN", font=f_b, fill=255)
    altin = Image.new("RGB", (W, H))
    ap = altin.load()
    for y in range(H):
        for x in range(W):
            k = min(1.0, max(0.0, (y - 36) / 50))
            ap[x, y] = (255, int(214 - 40 * k), int(40 - 30 * k))
    yildiz = [(170, 30, 0.0), (590, 40, 1.5), (240, 200, 3.0), (560, 190, 4.4), (610, 110, 2.2), (30, 120, 5.0)]
    kareler = []
    for i in range(N):
        p = i / N
        kare = zemin.copy()
        kare.paste(altin, (0, 0), maske)
        pk = Image.new("L", (W, H), 0)
        cx = -100 + (W + 200) * p
        ImageDraw.Draw(pk).polygon([(cx - 24, 0), (cx + 4, 0), (cx + 26, H), (cx - 2, H)], fill=190)
        kare.paste(Image.new("RGB", (W, H), (255, 250, 220)), (0, 0), ImageChops.multiply(pk, maske))
        c = ImageDraw.Draw(kare)
        r = 62 + int(5 * math.sin(2 * math.pi * p))
        c.ellipse((90 - r, 110 - r, 90 + r, 110 + r), outline=(255, 204, 0), width=4)
        kare.paste(av, (35, 55), maske_av)
        c.text((190, 108), isim, font=f_i, fill=(245, 245, 245))
        c.text((190, 150), f"{sunucu[:28]} • {uye_no}. üye", font=f_k, fill=(255, 204, 0))
        for sx, sy, f in yildiz:
            a = 0.5 + 0.5 * math.sin(2 * math.pi * p * 2 + f)
            rr = 2 + 4 * a
            c.polygon([(sx, sy - rr * 1.6), (sx + rr * .4, sy - rr * .4), (sx + rr * 1.6, sy), (sx + rr * .4, sy + rr * .4),
                       (sx, sy + rr * 1.6), (sx - rr * .4, sy + rr * .4), (sx - rr * 1.6, sy), (sx - rr * .4, sy - rr * .4)],
                      fill=(255, int(190 + 60 * a), int(40 + 150 * a)))
        c.rounded_rectangle((5, 5, W - 6, H - 6), radius=20, outline=(255, 204, 0), width=3)
        kareler.append(kare)
    palet = kareler[N // 3].quantize(colors=200, dither=0)
    kareler = [k.quantize(palette=palet, dither=0) for k in kareler]
    cikti = _io.BytesIO()
    kareler[0].save(cikti, format="GIF", save_all=True, append_images=kareler[1:], duration=70, loop=0, disposal=1)
    return cikti.getvalue()


async def yardim_banner_al(ad="THEDLAX BOT", alt="Yardım Merkezi"):
    if not PIL_VAR:
        return None
    anahtar = (ad, alt)
    if anahtar not in _banner_onbellek:
        try:
            _banner_onbellek[anahtar] = await asyncio.to_thread(yardim_banner_olustur, ad, alt)
        except Exception as e:
            print(f"Banner oluşturulamadı: {e!r}")
            _banner_onbellek[anahtar] = None
    return _banner_onbellek[anahtar]


def yardim_bol(metin, sinir=1000):
    """Uzun kategori metnini sayfalara böler (satır ortasından kesmez)."""
    sayfalar, cur = [], ""
    for satir in metin.split("\n"):
        if cur and len(cur) + len(satir) + 1 > sinir:
            sayfalar.append(cur)
            cur = ""
        cur += ("\n" if cur else "") + satir[:sinir]
    if cur:
        sayfalar.append(cur)
    return sayfalar or ["(boş)"]


def yardim_simge_ad(ad):
    ilk, _, geri = ad.partition(" ")
    if geri and not any(c.isalnum() for c in ilk):
        return ilk, geri
    return None, ad


def yardim_ana_embed(sayfalar, bot_kullanici=None, banner=False):
    adlar = [yardim_simge_ad(ad)[1] for ad in sayfalar]
    embed = discord.Embed(
        title="Yardım Merkezi",
        description=("Aşağıdaki menüden bir kategori seç, ◀ ▶ ile sayfaları gez.\n\n"
                     + " • ".join(f"**{a}**" for a in adlar))[:4000],
        color=YARDIM_MAVI)
    embed.add_field(
        name="Kullanım",
        value=("Slash: `/muzik` yaz, listeden seç\n"
               "Prefix: `td!cal despacito`\n"
               "Komutsuz: `despacito çal`, `bakiyem ne kadar`"), inline=False)
    embed.add_field(name="Toplam", value=f"**{len(bot.commands)}** komut • **{len(sayfalar)}** kategori", inline=False)
    if banner:
        embed.set_image(url="attachment://yardim.gif")
    embed.set_footer(text="< > zorunlu, [ ] isteğe bağlı • süre: 30s 5m 2h 1d • yetki gereken komutlarda yetkin olmalı")
    return embed


class YardimSecim(discord.ui.Select):
    def __init__(self, parca, baslangic, sira, toplam):
        self.baslangic = baslangic
        secenekler = []
        for i, (ad, _) in enumerate(parca):
            simge, duz = yardim_simge_ad(ad)
            try:
                secenekler.append(discord.SelectOption(label=duz[:100], value=str(baslangic + i), emoji=simge))
            except Exception:
                secenekler.append(discord.SelectOption(label=ad[:100], value=str(baslangic + i)))
        yazi = "Kategori seç..." if toplam == 1 else f"Kategori seç ({sira + 1}/{toplam})"
        super().__init__(placeholder=yazi, options=secenekler, row=sira)

    async def callback(self, interaction):
        v = self.view
        v.kat = int(self.values[0])
        v.sayfa = 0
        await v.goster(interaction)


class YardimView(discord.ui.View):
    def __init__(self, yazar_id, sayfalar, bot_kullanici=None, banner=False):
        super().__init__(timeout=180)
        self.yazar_id, self.sayfalar, self.bot_kullanici, self.banner = yazar_id, sayfalar, bot_kullanici, banner
        self.liste = list(sayfalar.items())
        self.parcalar = {}
        self.kat = None
        self.sayfa = 0
        self.mesaj = None
        parcalar = [self.liste[i:i + 25] for i in range(0, len(self.liste), 25)][:4]
        for sira, parca in enumerate(parcalar):
            self.add_item(YardimSecim(parca, sira * 25, sira, len(parcalar)))
        self.butonlari_ayarla()

    def parca(self, kat):
        if kat not in self.parcalar:
            self.parcalar[kat] = yardim_bol(self.liste[kat][1])
        return self.parcalar[kat]

    def butonlari_ayarla(self):
        coklu = self.kat is not None and len(self.parca(self.kat)) > 1
        self.geri.disabled = not (coklu and self.sayfa > 0)
        self.ileri.disabled = not (coklu and self.sayfa < len(self.parca(self.kat)) - 1)
        self.ana.disabled = self.kat is None

    def _gorsel(self, embed):
        if self.banner:
            embed.set_image(url="attachment://yardim.gif")
        return embed

    def embed_yap(self):
        if self.kat is None:
            return yardim_ana_embed(self.sayfalar, self.bot_kullanici, self.banner)
        ad, _ = self.liste[self.kat]
        parcalar = self.parca(self.kat)
        embed = discord.Embed(title=ad, description=parcalar[self.sayfa], color=YARDIM_MAVI)
        embed.set_footer(text=f"Sayfa {self.sayfa + 1}/{len(parcalar)} • 🏠 ile ana sayfaya dön")
        return self._gorsel(embed)

    async def goster(self, interaction):
        """Tuşa basınca: kategoriye özel hareketli banner + sayfa anında değişir."""
        self.butonlari_ayarla()
        if self.kat is None:
            ad, alt = "THEDLAX BOT", "Yardım Merkezi"
        else:
            ad, alt = yardim_simge_ad(self.liste[self.kat][0])[1], "THEDLAX BOT • Yardım"
        try:
            await interaction.response.defer()
            banner = await yardim_banner_al(ad, alt) if self.banner else None
            if banner:
                await interaction.edit_original_response(
                    embed=self.embed_yap(), view=self, attachments=[discord.File(io.BytesIO(banner), filename="yardim.gif")])
            else:
                await interaction.edit_original_response(embed=self.embed_yap(), view=self)
        except discord.HTTPException as e:
            print(f"Help güncelleme hatası: {e!r}")

    @discord.ui.button(emoji="◀️", style=discord.ButtonStyle.secondary, row=4)
    async def geri(self, interaction, button):
        self.sayfa = max(0, self.sayfa - 1)
        await self.goster(interaction)

    @discord.ui.button(emoji="🏠", label="Ana sayfa", style=discord.ButtonStyle.primary, row=4)
    async def ana(self, interaction, button):
        self.kat, self.sayfa = None, 0
        await self.goster(interaction)

    @discord.ui.button(emoji="▶️", style=discord.ButtonStyle.secondary, row=4)
    async def ileri(self, interaction, button):
        self.sayfa += 1
        await self.goster(interaction)

    @discord.ui.button(emoji="🤖", label="AI'ye sor", style=discord.ButtonStyle.success, row=4)
    async def ai_sor(self, interaction, button):
        await interaction.response.send_modal(AiSoruModal())

    @discord.ui.button(emoji="✖️", style=discord.ButtonStyle.danger, row=4)
    async def kapat(self, interaction, button):
        self.stop()
        try:
            await interaction.message.delete()
        except discord.HTTPException:
            await interaction.response.edit_message(view=None)

    async def interaction_check(self, interaction):
        if interaction.user.id == self.yazar_id:
            return True
        await interaction.response.send_message("Bu menü sana ait, kendi menünü aç: `td!help`", ephemeral=True)
        return False

    async def on_timeout(self):
        for c in self.children:
            c.disabled = True
        if self.mesaj:
            try:
                await self.mesaj.edit(view=self)
            except discord.HTTPException:
                pass


# ---- İndirimli fiyat yazısı (tüm modüller kullanır) ----
import builtins


def indirimli(f):
    return getattr(sys.modules.get("v51"), "kampanya", lambda x: x)(f)


def fiyat_yaz(f, sade=False):
    n = indirimli(f)
    yeni = f"{n:,}".replace(",", ".")
    if n >= f:
        return yeni
    return f"{yeni} (%{round(100 - n * 100 / f)})" if sade else f"~~{f:,}~~ {yeni}".replace(",", ".")


builtins.fiyat_yaz = fiyat_yaz
builtins.tdv = lambda f: f + f // 10   # %10 TDV

ZAM_ZAMANI = 1798750800   # 1 Ocak 2027 00:00 (TR)


def zam(f):
    """1 Ocak'tan itibaren premium fiyatlarına kalıcı %50 zam."""
    return int(f * 1.5) if time.time() >= ZAM_ZAMANI else f


builtins.zam = zam


# ---- Coin kazanınca hatırlatma ----
COIN_MESAJI = "•DAHADA MI ÇOK İSTİYORSUN🤑🤑 `td!rehber` • `td!gsezon`"
_onceki_bakiye = {}


def _bakiye(uid):
    v15 = sys.modules.get("v15")
    return None if v15 is None else v15.eko(0, uid)["bakiye"]


@bot.listen("on_command")
async def _coin_once(ctx):
    _onceki_bakiye[ctx.message.id] = _bakiye(ctx.author.id)


@bot.listen("on_command_completion")
async def _coin_sonra(ctx):
    once, sonra = _onceki_bakiye.pop(ctx.message.id, None), _bakiye(ctx.author.id)
    if once is not None and ctx.command.name in KUMBARA_KAZANDIRAN:
        yazi = bilet_ilerle(ctx.author.id, sonra - once)
        if yazi:
            await ctx.send(yazi)
    if once is not None and ctx.command.name in KUMBARA_KAZANDIRAN and kumbara_ekle(sonra - once):
        await ctx.send("🐷🎉 **KUMBARA DOLDU!** Herkese 1 gün Pro + 10 AI hakkı + 3 ses hakkı + 1.000 🪙 verildi!")
        sonra = _bakiye(ctx.author.id)
    if once is not None and sonra > once:
        try:
            await ctx.send(COIN_MESAJI)
        except discord.HTTPException:
            pass




# ---- 🐷 Sezon kumbarası (1 Ocak'tan itibaren, her ay sıfırlanır) ----
import io
import json
import datetime

KUMBARA_DOSYA = "veri_kumbara.json"
KUMBARA_HEDEF = 1_000_000
KUMBARA_KAZANDIRAN = {"gunluk", "calis", "haftalik", "premiumgunluk", "premiumaylik", "balik", "maden",
                      "sat", "gorevler"}   # transfer, banka ve kumar sayılmaz (istismar)


def _kumbara_oku():
    try:
        with open(KUMBARA_DOSYA, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"ay": "", "miktar": 0, "bitti": False}


kumbara = _kumbara_oku()


def _kumbara_yaz():
    with open(KUMBARA_DOSYA + ".tmp", "w", encoding="utf-8") as f:
        json.dump(kumbara, f)
    os.replace(KUMBARA_DOSYA + ".tmp", KUMBARA_DOSYA)


def _kumbara_ay():
    ay = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).strftime("%Y-%m")
    if kumbara["ay"] != ay:
        kumbara.update(ay=ay, miktar=0, bitti=False)


def kumbara_odul():
    """Herkese: 1 gün Pro, +10 AI, +3 ses hakkı ve 1.000 coin."""
    v15, v20, v45 = sys.modules["v15"], sys.modules["v20"], sys.modules.get("v45")
    z = time.time()
    for u in list(v15.eko_tum()):
        v15.eko_ekle(0, int(u), 1000)
        bitis = v20.veri["genel"].get(u)
        if bitis != 0:                               # süresiz üyeye dokunma
            if bitis and bitis > z:
                v20.veri["genel"][u] = bitis + 86400  # kademesi korunur
            else:
                v20.veri["genel"][u], v20.veri["gk"][u] = z + 86400, 1
        if v45 is not None:
            kredi = v45.env(int(u))["kredi"]
            kredi["ai"] += 10
            kredi["ses"] += 3
    for modul, ad in ((v15, "isaretle"), (v20, "isaretle20"), (v45, "isaretle")):
        if hasattr(modul, ad):
            getattr(modul, ad)()


def kumbara_ekle(n):
    """Kazanılan coinin kopyasını ekler (kişiden para çıkmaz). Hedef dolduysa True."""
    if time.time() < ZAM_ZAMANI or n <= 0:
        return False
    _kumbara_ay()
    if kumbara["bitti"]:
        return False
    kumbara["miktar"] = min(KUMBARA_HEDEF, kumbara["miktar"] + int(n))
    doldu = kumbara["miktar"] >= KUMBARA_HEDEF
    if doldu:
        kumbara["bitti"] = True
    _kumbara_yaz()
    if doldu:
        kumbara_odul()
    return doldu


def kumbara_gif(oran):
    from PIL import Image, ImageDraw
    kareler = []
    for k in range(10):
        im = Image.new("RGB", (260, 280), (43, 45, 49))
        d = ImageDraw.Draw(im)
        ust = 250 - int(190 * oran)
        if oran > 0:
            yuzey = [(x, ust + 5 * math.sin(x / 22 + k * math.pi / 5)) for x in range(50, 211, 4)]
            d.polygon(yuzey + [(210, 250), (50, 250)], fill=(241, 196, 15))
            for i in range(int(oran * 30)):           # altınların üstündeki para çizgileri
                x, y = 62 + (i * 47) % 130, 236 - (i // 5) * 28
                if y > ust + 8:
                    d.ellipse((x, y, x + 20, y + 10), outline=(183, 134, 11), width=2)
        maske = Image.new("L", im.size, 0)            # altınlar kavanozdan taşmasın
        ImageDraw.Draw(maske).rounded_rectangle((48, 52, 212, 252), radius=28, fill=255)
        im = Image.composite(im, Image.new("RGB", im.size, (43, 45, 49)), maske)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((48, 52, 212, 252), radius=28, outline=(220, 230, 240), width=5)
        d.rectangle((70, 36, 190, 52), fill=(150, 160, 175))
        y = 4 + (k * 4) % 36
        d.ellipse((120, y, 140, y + 20), fill=(255, 215, 0), outline=(183, 134, 11), width=2)
        if oran >= 1:                                 # doluyken parıltılar
            for i, (x, y) in enumerate(((22, 70), (232, 100), (30, 190), (235, 210))):
                r = 4 + (k + i * 3) % 8
                d.line((x - r, y, x + r, y), fill=(255, 255, 255), width=2)
                d.line((x, y - r, x, y + r), fill=(255, 255, 255), width=2)
        d.text((115, 260), f"%{int(oran * 100)}", fill=(255, 255, 255))
        kareler.append(im)
    tampon = io.BytesIO()
    kareler[0].save(tampon, "GIF", save_all=True, append_images=kareler[1:], duration=90, loop=0)
    tampon.seek(0)
    return tampon


class SezonView(discord.ui.View):
    def __init__(self, uid, sayfalar):
        super().__init__(timeout=180)
        self.uid, self.sayfalar = uid, sayfalar

    async def interaction_check(self, interaction):
        if interaction.user.id == self.uid:
            return True
        await interaction.response.send_message("Kendi menün için `td!gsezon` yaz.", ephemeral=True)
        return False

    async def _sayfa(self, interaction, ad):
        await interaction.response.edit_message(embed=self.sayfalar[ad], attachments=[])

    @discord.ui.button(label="Normal", emoji="🏆", style=discord.ButtonStyle.primary)
    async def normal_mod(self, interaction, button):
        await self._sayfa(interaction, "genel")

    @discord.ui.button(label="Sıralama", emoji="📊", style=discord.ButtonStyle.secondary)
    async def siralama(self, interaction, button):
        await self._sayfa(interaction, "siralama")

    @discord.ui.button(label="Ödüller", emoji="🎁", style=discord.ButtonStyle.secondary)
    async def oduller(self, interaction, button):
        await self._sayfa(interaction, "odul")

    @discord.ui.button(label="Bilet", emoji="🎫", style=discord.ButtonStyle.primary)
    async def bilet(self, interaction, button):
        if time.time() < ZAM_ZAMANI:
            return await interaction.response.send_message("🎫 Sezon bileti **1 Ocak 00:00**'da açılıyor!", ephemeral=True)
        await interaction.response.edit_message(embed=bilet_embed(interaction.user.id), attachments=[])

    @discord.ui.button(label="Kumbara", emoji="🐷", style=discord.ButtonStyle.success)
    async def kumbara_mod(self, interaction, button):
        if time.time() < ZAM_ZAMANI:
            return await interaction.response.send_message("🐷 Kumbara 1 Ocak'ta yeni sezonla açılıyor!", ephemeral=True)
        _kumbara_ay()
        miktar = kumbara["miktar"]
        oran = miktar / KUMBARA_HEDEF
        e = discord.Embed(title="🐷 Sezon kumbarası", color=0xF1C40F,
                          description=f"**{miktar:,} / {KUMBARA_HEDEF:,} 🪙**\n".replace(",", ".")
                          + ("🎉 Kumbara doldu, ödüller dağıtıldı!" if kumbara["bitti"] else
                             "Kazandığın coinlerin bir kopyası buraya gider, senden para çıkmaz.\n"
                             "Dolunca herkese: **1 gün Pro + 10 AI hakkı + 3 ses hakkı + 1.000 🪙**"))
        e.set_image(url="attachment://kumbara.gif")
        await interaction.response.edit_message(embed=e, attachments=[discord.File(kumbara_gif(oran), "kumbara.gif")])


builtins.SezonView = SezonView


# ---- 🏪 İşletme, 🔨 açık artırma, 🤝 ortak hesap, 🎁 hediye paketi, 💾 yedek ----
import glob
import tempfile
import zipfile

YENI_DOSYA = "veri_yeni.json"
ISLETMELER = {"kafe": (25_000, 1_500), "market": (75_000, 5_000)}   # ad: (fiyat, günlük kazanç)


def _yeni_oku():
    try:
        with open(YENI_DOSYA, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"isletme": {}, "ortak": {}, "es": {}, "artirma": {}, "sezon": ""}


yeni_veri = _yeni_oku()   # bozuk dosyada bilerek hata verir: paraların üstüne boş veri yazılmasın


def _yeni_yaz():
    with open(YENI_DOSYA + ".tmp", "w", encoding="utf-8") as f:
        json.dump(yeni_veri, f)
    os.replace(YENI_DOSYA + ".tmp", YENI_DOSYA)


def _sezon_sifirla():
    """Sezon sıfırlanınca ortak kasa ve birikmiş kazanç da sıfırlanır (sıfırlamadan kaçılamasın)."""
    v42 = sys.modules.get("v42")
    ay = v42.veri.get("sezon") if v42 else None
    if ay and yeni_veri["sezon"] != ay:
        if yeni_veri["sezon"]:
            yeni_veri["ortak"].clear()
            for i in yeni_veri["isletme"].values():
                i["son"] = time.time()
        yeni_veri["sezon"] = ay
        _yeni_yaz()


def _al(uid, n):
    """Cüzdandan n coin düşer; yetmiyorsa False."""
    v15 = sys.modules["v15"]
    if n <= 0 or v15.eko(0, uid)["bakiye"] < n:
        return False
    v15.eko_ekle(0, uid, -n)
    return True


def _ver(uid, n):
    sys.modules["v15"].eko_ekle(0, uid, int(n))


def _sayi(n):
    return f"{int(n):,}".replace(",", ".")


@bot.command(name="isletme", aliases=["işletme"], usage="[kur kafe|market | topla]")
async def isletme(ctx, islem: str = "", tur: str = ""):
    """🏪 İşletme kur, kazancını topla"""
    _sezon_sifirla()
    u, i = str(ctx.author.id), yeni_veri["isletme"].get(str(ctx.author.id))
    if islem == "kur" and tur in ISLETMELER:
        if i:
            return await ctx.send("Zaten bir işletmen var.")
        if not _al(ctx.author.id, tdv(ISLETMELER[tur][0])):   # TDV dahil
            return await ctx.send("❌ Yeterli coinin yok.")
        yeni_veri["isletme"][u] = {"tur": tur, "son": time.time()}
        _yeni_yaz()
        return await ctx.send(f"🏪 **{tur}** kuruldu! (%10 TDV dahil: {_sayi(tdv(ISLETMELER[tur][0]))} 🪙) Kazancı `td!isletme topla` ile al.")
    if not i:
        return await ctx.send("`td!isletme kur kafe` (25.000, günde 1.500) veya `td!isletme kur market` (75.000, günde 5.000)")
    gunluk = ISLETMELER[i["tur"]][1]
    kazanc = int(gunluk * min(1.0, (time.time() - i["son"]) / 86400))   # en fazla 1 günlük birikir
    if islem == "topla" and kazanc > 0:
        i["son"] = time.time()
        _ver(ctx.author.id, kazanc)
        _yeni_yaz()
        return await ctx.send(f"💰 İşletmenden **{_sayi(kazanc)} 🪙** topladın.")
    await ctx.send(f"🏪 {i['tur']} • biriken: **{_sayi(kazanc)} 🪙** • `td!isletme topla`")


class OrtakOnay(discord.ui.View):
    def __init__(self, a, b):
        super().__init__(timeout=60)
        self.a, self.b = a, b

    @discord.ui.button(label="Kabul et", emoji="🤝", style=discord.ButtonStyle.success)
    async def kabul(self, interaction, button):
        if interaction.user.id != self.b:
            return await interaction.response.send_message("Bu teklif sana değil.", ephemeral=True)
        es = yeni_veri["es"]
        if str(self.a) in es or str(self.b) in es:
            return await interaction.response.send_message("Birinizin zaten ortağı var.", ephemeral=True)
        es[str(self.a)], es[str(self.b)] = str(self.b), str(self.a)
        _yeni_yaz()
        self.stop()
        await interaction.response.edit_message(content="🤝 Ortak hesap açıldı! `td!ortak`", view=None)


@bot.command(name="ortak", usage="[kur @kişi | yatir <miktar> | cek <miktar> | ayril]")
async def ortak(ctx, islem: str = "", deger: str = ""):
    """🤝 İki kişilik ortak kasa (ikiniz de çekebilirsiniz)"""
    _sezon_sifirla()
    u = str(ctx.author.id)
    es = yeni_veri["es"].get(u)
    if islem == "kur":
        hedef = ctx.message.mentions[0] if ctx.message.mentions else None
        if es or hedef is None or hedef.bot or hedef.id == ctx.author.id:
            return await ctx.send("Kullanım: `td!ortak kur @kişi` (zaten ortağın varsa önce `td!ortak ayril`)")
        return await ctx.send(f"{hedef.mention}, {ctx.author.mention} ortak hesap açmak istiyor. İkiniz de parayı çekebilirsiniz.",
                              view=OrtakOnay(ctx.author.id, hedef.id))
    if not es:
        return await ctx.send("Ortağın yok: `td!ortak kur @kişi`")
    anahtar = "-".join(sorted((u, es)))
    kasa = yeni_veri["ortak"].get(anahtar, 0)
    n = int(deger) if deger.isdecimal() else 0
    if islem == "yatir" and _al(ctx.author.id, n):
        kasa += n
    elif islem == "cek" and 0 < n <= kasa:
        kasa -= n
        _ver(ctx.author.id, n)
    elif islem == "ayril":
        _ver(ctx.author.id, kasa // 2)
        _ver(int(es), kasa - kasa // 2)
        yeni_veri["es"].pop(u, None)
        yeni_veri["es"].pop(es, None)
        kasa = 0
    elif islem:
        return await ctx.send("❌ Miktar geçersiz ya da yeterli coin yok.")
    yeni_veri["ortak"][anahtar] = kasa
    _yeni_yaz()
    await ctx.send(f"🤝 Ortak kasa: **{_sayi(kasa)} 🪙** • ortağın: <@{es}>", allowed_mentions=discord.AllowedMentions.none())


@bot.command(name="acikartirma", usage="@rol <başlangıç> [dakika]")
@commands.guild_only()
@commands.has_permissions(manage_roles=True)
async def acikartirma(ctx, rol: discord.Role, baslangic: int, dakika: int = 10):
    """🔨 Bir rolü açık artırmayla sat (kazanan paranın tamamı yakılır)"""
    k = str(ctx.channel.id)
    tehlikeli = rol.permissions.administrator or rol.permissions.manage_guild or rol.permissions.manage_roles \
        or rol.permissions.manage_channels or rol.permissions.ban_members or rol.permissions.kick_members \
        or rol.permissions.moderate_members or rol.permissions.manage_messages or rol.permissions.mention_everyone \
        or rol.permissions.manage_webhooks
    if tehlikeli or rol.managed or rol.is_default() or rol >= ctx.guild.me.top_role \
            or (rol >= ctx.author.top_role and ctx.author != ctx.guild.owner):
        return await ctx.send("❌ Bu rol açık artırmaya konamaz (yetkili ya da çok yüksek rol).")
    if k in yeni_veri["artirma"] or baslangic < 1 or not 1 <= dakika <= 1440:
        return await ctx.send("❌ Kanalda zaten artırma var ya da değerler geçersiz.")
    bitis = time.time() + dakika * 60
    yeni_veri["artirma"][k] = {"g": ctx.guild.id, "rol": rol.id, "fiyat": baslangic, "kim": None, "bitis": bitis}
    _yeni_yaz()
    await ctx.send(f"🔨 **{rol.name}** açık artırmada! Başlangıç **{_sayi(baslangic)} 🪙**, bitiş <t:{int(bitis)}:R>. `td!artirmateklif <miktar>`")


@bot.command(name="artirmateklif", usage="<miktar>")
@commands.guild_only()
async def teklif(ctx, miktar: int):
    """🔨 Açık artırmaya teklif ver"""
    a = yeni_veri["artirma"].get(str(ctx.channel.id))
    if not a or time.time() >= a["bitis"]:
        return await ctx.send("Bu kanalda açık artırma yok.")
    if a["kim"] == ctx.author.id:
        return await ctx.send("En yüksek teklif zaten senin.")
    if miktar < a["fiyat"] or (a["kim"] and miktar == a["fiyat"]):
        return await ctx.send(f"❌ En az **{_sayi(a['fiyat'] + (1 if a['kim'] else 0))}** vermelisin.")
    if not _al(ctx.author.id, miktar):
        return await ctx.send("❌ Yeterli coinin yok.")
    if a["kim"]:
        _ver(a["kim"], a["fiyat"])   # geçilen teklif iade
    a["kim"], a["fiyat"] = ctx.author.id, miktar
    _yeni_yaz()
    await ctx.send(f"🔨 {ctx.author.mention} **{_sayi(miktar)} 🪙** teklif etti!")


async def _artirma_dongusu():
    while not bot.is_closed():
        for k, a in list(yeni_veri["artirma"].items()):
            if time.time() < a["bitis"]:
                continue
            yeni_veri["artirma"].pop(k)
            try:
                if a["kim"]:
                    g = bot.get_guild(a["g"])
                    try:
                        uye = await g.fetch_member(a["kim"])
                        await uye.add_roles(g.get_role(a["rol"]), reason="açık artırma")
                        yazi = f"🎉 <@{a['kim']}> rolü **{_sayi(a['fiyat'])} 🪙** ile kazandı!"
                    except Exception:
                        _ver(a["kim"], a["fiyat"])
                        yazi = f"⚠️ Rol verilemedi, <@{a['kim']}> parası iade edildi."
                else:
                    yazi = "🔨 Açık artırma teklif gelmeden bitti."
                _yeni_yaz()
                await bot.get_channel(int(k)).send(yazi)
            except Exception as e:
                print(f"açık artırma hatası: {e!r}")
        await asyncio.sleep(15)


_artirma_gorevi = None


@bot.listen("on_ready")
async def _artirma_baslat():
    global _artirma_gorevi
    if _artirma_gorevi is None or _artirma_gorevi.done():
        _artirma_gorevi = asyncio.create_task(_artirma_dongusu())


@bot.command(name="hediyepaketi", aliases=["paketgonder"], usage="@kişi <miktar> [mesaj]")
@commands.guild_only()
async def hediyepaketi(ctx, uye: discord.Member, miktar: int, *, mesaj: str = "İyi günlerde kullan!"):
    """🎁 Arkadaşına hediye paketi gönder (%5 paketleme ücreti)"""
    ucret = tdv(max(1, miktar // 20))   # paketleme + TDV
    if uye.bot or uye.id == ctx.author.id or not 100 <= miktar <= 1_000_000:
        return await ctx.send("❌ Başka bir kişiye 100 ile 1.000.000 arası gönderebilirsin.")
    if not _al(ctx.author.id, miktar + ucret):
        return await ctx.send(f"❌ {_sayi(miktar + ucret)} 🪙 gerekli ({_sayi(ucret)} paketleme, TDV dahil).")
    _ver(uye.id, miktar)
    e = discord.Embed(title="🎁 Hediye paketi!", color=0xF1C40F,
                      description=f"{ctx.author.mention} → {uye.mention}\n**{_sayi(miktar)} 🪙**\n💌 {mesaj[:200]}")
    await ctx.send(content=uye.mention, embed=e, allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=[uye]))


class YedekSil(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="İndirdim, sil", emoji="🗑️", style=discord.ButtonStyle.danger, custom_id="yedek:sil")
    async def sil(self, interaction, button):
        await interaction.response.defer()
        await interaction.message.delete()


@bot.listen("on_ready")
async def _yedek_butonu():
    bot.add_view(YedekSil())   # yeniden başlatınca da buton çalışsın


@bot.command(name="yedekal", usage="")
@commands.is_owner()
async def yedekal(ctx):
    """💾 (Bot sahibi) Veri yedeğini DM'e gönderir"""
    dosyalar = sorted(set(glob.glob("*veri*.json") + glob.glob("kopru_islemler.json")))
    if not dosyalar:
        return await ctx.send("Yedeklenecek veri dosyası bulunamadı.")
    with tempfile.TemporaryDirectory() as dizin:   # gönderince sunucudaki zip kendiliğinden silinir
        yol = os.path.join(dizin, time.strftime("yedek_%Y%m%d_%H%M.zip"))
        with zipfile.ZipFile(yol, "w", zipfile.ZIP_DEFLATED) as z:
            for d in dosyalar:
                z.write(d)
        try:
            await ctx.author.send(f"💾 {len(dosyalar)} dosya. İndirdikten sonra butona bas, mesaj ve dosya silinsin.",
                                  file=discord.File(yol), view=YedekSil())
        except discord.HTTPException:
            return await ctx.send("❌ DM gönderilemedi (DM'in kapalı olabilir ya da dosya çok büyük).")
    await ctx.send("📩 Yedek DM'ine gönderildi.")


# ---- 🧾 Vergi: transferde %5, her pazartesi 100.000 üstü servetten %2 (toplanan para yakılır) ----
VERGI_SINIR, VERGI_ORAN, TRANSFER_VERGI = 100_000, 0.02, 0.05


def _servet_parcalari(u):
    v15, v18 = sys.modules["v15"], sys.modules.get("v18")
    banka = v18.veri["banka"].get("global", {}).get(u) if v18 else None
    return v15.eko(0, int(u)), banka


def _vergi_hesapla(u):
    cuzdan, banka = _servet_parcalari(u)
    ortak = sum(n // 2 for k, n in yeni_veri["ortak"].items() if u in k.split("-"))
    servet = cuzdan["bakiye"] + (banka["para"] if banka else 0) + ortak
    return int(max(0, servet - VERGI_SINIR) * VERGI_ORAN)


def _vergi_topla():
    """Haftada bir kez çalışır. İlk açılışta sadece haftayı not eder."""
    hafta = "%d-%02d" % datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).isocalendar()[:2]
    if yeni_veri.get("vergi_haftasi") == hafta:
        return
    ilk = "vergi_haftasi" not in yeni_veri
    yeni_veri["vergi_haftasi"] = hafta
    _yeni_yaz()                       # önce haftayı kaydet: yeniden başlayınca iki kez kesilmesin
    if ilk:
        return
    v15, v18 = sys.modules["v15"], sys.modules.get("v18")
    for u in list(v15.eko_tum()):
        cuzdan, banka = _servet_parcalari(u)
        borc = _vergi_hesapla(u)
        al = min(borc, cuzdan["bakiye"])
        cuzdan["bakiye"] -= al
        if banka:
            banka["para"] -= min(borc - al, banka["para"])
    v15.isaretle()
    if v18:
        v18.isaretle18()


async def _vergi_dongusu():
    while not bot.is_closed():
        try:
            if "v15" in sys.modules:
                pass   # haftalık vergi kaldırıldı, yerine ürünlerde TDV var
        except Exception as e:
            print(f"vergi hatası: {e!r}")
        await asyncio.sleep(600)


_vergi_gorevi = None


@bot.listen("on_ready")
async def _vergi_baslat():
    global _vergi_gorevi
    if _vergi_gorevi is None or _vergi_gorevi.done():
        _vergi_gorevi = asyncio.create_task(_vergi_dongusu())


async def _eski_vergi(ctx):
    """🧾 Haftalık vergini gör"""
    await ctx.send(f"🧾 Bu pazartesi tahmini vergin: **{_sayi(_vergi_hesapla(str(ctx.author.id)))} 🪙**\n"
                   f"100.000 üstü servetten haftalık %2, `td!gonder` transferlerinden %5 kesilir.")


# ---- 📊 Komut istatistiği ----
IST_DOSYA = "veri_komutstat.json"
try:
    with open(IST_DOSYA, encoding="utf-8") as _f:
        komut_sayac = json.load(_f)
except (OSError, ValueError):
    komut_sayac = {}
_ist_son_yazim = 0


def _ist_yaz():
    global _ist_son_yazim
    with open(IST_DOSYA + ".tmp", "w", encoding="utf-8") as f:
        json.dump(komut_sayac, f)
    os.replace(IST_DOSYA + ".tmp", IST_DOSYA)
    _ist_son_yazim = time.time()


@bot.listen("on_command_completion")
async def _ist_say(ctx):
    ad = ctx.command.qualified_name
    komut_sayac[ad] = komut_sayac.get(ad, 0) + 1
    if time.time() - _ist_son_yazim > 60:   # diske dakikada en fazla bir kez
        _ist_yaz()


@bot.command(name="komutistatistik", aliases=["komutstat"])
@commands.is_owner()
async def komutistatistik(ctx):
    """📊 (Bot sahibi) En çok ve hiç kullanılmayan komutlar"""
    _ist_yaz()
    adlar = sorted(c.name for c in bot.commands if not c.hidden)
    en_cok = sorted(komut_sayac.items(), key=lambda x: -x[1])[:15]
    hic = [a for a in adlar if a not in komut_sayac]
    e = discord.Embed(title="📊 Komut istatistiği", color=0xF1C40F,
                      description=f"Toplam **{sum(komut_sayac.values())}** kullanım • sayım bu güncellemeden itibaren")
    e.add_field(name="🔥 En çok kullanılan 15", inline=False,
                value="\n".join(f"**{i}.** `{a}` — {n}" for i, (a, n) in enumerate(en_cok, 1))[:1024] or "Henüz veri yok")
    yazi = ", ".join(hic[:80]) + (f" … ve {len(hic) - 80} komut daha" if len(hic) > 80 else "")
    e.add_field(name=f"💤 Hiç kullanılmayan ({len(hic)})", value=yazi[:1024] or "Yok", inline=False)
    await ctx.send(embed=e)


# ---- 🎫 Sezon bileti: 90 adım, 1 Ocak'tan itibaren, her ay sıfırlanır ----
BILET_DOSYA = "veri_bilet.json"
BILET_ADIM, BILET_PUAN = 90, 300                 # adım başına 300 puan = 300 coin kazanmak
BILET_PREMIUM_CARPAN = 2                         # Pro, Max, Ultra: coin ve AI ödülü x2
try:
    with open(BILET_DOSYA, encoding="utf-8") as _f:
        bilet_veri = json.load(_f)
except FileNotFoundError:
    bilet_veri = {"ay": "", "puan": {}}


def _bilet_yaz():
    with open(BILET_DOSYA + ".tmp", "w", encoding="utf-8") as f:
        json.dump(bilet_veri, f)
    os.replace(BILET_DOSYA + ".tmp", BILET_DOSYA)


def _bilet_ay():
    ay = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).strftime("%Y-%m")
    if bilet_veri["ay"] != ay:
        bilet_veri.update(ay=ay, puan={})


def _bilet_kademe(uid):
    v20 = sys.modules.get("v20")
    bitis = v20.veri["genel"].get(str(uid)) if v20 else None
    if bitis is not None and (bitis == 0 or bitis > time.time()):
        k = v20.veri["gk"].get(str(uid), 2)
        return k if k in (1, 2, 3) else 2
    return 0


BILET_AD = {"coin": "🪙", "ai": "AI hakkı", "ses": "ses hakkı", "paket": "kart paketi", "pro": "gün Pro", "max": "gün Max"}


def bilet_odulu(adim):
    """Adımın ödülleri: {tür: miktar}"""
    if adim == BILET_ADIM:
        return {"coin": 3000, "ai": 10, "paket": 3, "max": 3}
    odul = {"coin": 500, "ai": 5, "ses": 3} if adim % 10 == 0 else {"paket": 1} if adim % 5 == 0 else {"coin": 50}
    if adim == 45:
        odul["pro"] = 3
    return odul


def bilet_yazi(odul):
    return " + ".join(f"{n} {BILET_AD[t]}" for t, n in odul.items() if n)


def _bilet_katla(uid, odul):
    """Pro, Max, Ultra: coin, AI, ses ve paket x2 (premium günleri katlanmaz)."""
    if not _bilet_kademe(uid):
        return dict(odul)
    return {t: n if t in ("pro", "max") else n * BILET_PREMIUM_CARPAN for t, n in odul.items()}


def _bilet_ver(uid, odul):
    v15, v20 = sys.modules["v15"], sys.modules.get("v20")
    v45, v54 = sys.modules.get("v45"), sys.modules.get("v54")
    if odul.get("coin"):
        v15.eko_ekle(0, uid, odul["coin"])
    if v45:
        for tur in ("ai", "ses"):
            if odul.get(tur):
                v45.env(uid)["kredi"][tur] += odul[tur]
        getattr(v45, "isaretle", lambda: None)()
    if odul.get("paket") and v54 and v54.PAKETLER:
        kartlarim = v54.veri["kart"].setdefault(str(uid), {})
        for _ in range(odul["paket"]):
            for kart in v54.paket_sonuc()[1]:
                kartlarim[kart] = kartlarim.get(kart, 0) + 1
        v54.isaretle()
    for tur, kademe in (("pro", 1), ("max", 2)):
        if odul.get(tur) and v20:
            u, z = str(uid), time.time()
            bitis = v20.veri["genel"].get(u)
            if bitis == 0:                           # süresiz üyeye dokunma
                continue
            if bitis and bitis > z:                  # üyenin kendi kademesi uzar
                v20.veri["genel"][u] = bitis + odul[tur] * 86400
            else:
                v20.veri["genel"][u], v20.veri["gk"][u] = z + odul[tur] * 86400, kademe
            getattr(v20, "isaretle20", lambda: None)()


def bilet_ilerle(uid, kazanc):
    """Kazanılan coin kadar ilerletir, açılan ödülleri verir. Mesaj döner ya da None."""
    if time.time() < ZAM_ZAMANI or kazanc <= 0:
        return None
    _bilet_ay()
    u = str(uid)
    eski = bilet_veri["puan"].get(u, 0)
    yeni = min(BILET_ADIM * BILET_PUAN, eski + int(kazanc))
    bilet_veri["puan"][u] = yeni
    _bilet_yaz()                                     # önce kaydet: ödül iki kez verilmesin
    adimlar = range(eski // BILET_PUAN + 1, yeni // BILET_PUAN + 1)
    if not adimlar:
        return None
    toplam = {}
    for adim in adimlar:
        for t, n in _bilet_katla(uid, bilet_odulu(adim)).items():
            toplam[t] = toplam.get(t, 0) + n
    _bilet_ver(uid, toplam)
    return f"🎫 Sezon bileti **{adimlar[-1]}/{BILET_ADIM}**! Ödül: **{bilet_yazi(toplam)}**"


def bilet_embed(uid):
    _bilet_ay()
    puan = bilet_veri["puan"].get(str(uid), 0)
    adim = puan // BILET_PUAN
    dolu = adim * 15 // BILET_ADIM
    e = discord.Embed(title="🎫 Sezon bileti", color=0xF1C40F,
                      description=f"{'🟨' * dolu}{'⬛' * (15 - dolu)}\n**Adım {adim}/{BILET_ADIM}**"
                      + (" • ödüllerin **x2**" if _bilet_kademe(uid) else ""))
    if adim < BILET_ADIM:
        e.add_field(name="Sonraki adım", inline=False,
                    value=f"**{BILET_PUAN - puan % BILET_PUAN} 🪙** daha kazan → {bilet_yazi(_bilet_katla(uid, bilet_odulu(adim + 1)))}")
        for ozel in (45, BILET_ADIM):
            if adim < ozel:
                e.add_field(name=f"⭐ {ozel}. adım", inline=False, value=bilet_yazi(_bilet_katla(uid, bilet_odulu(ozel))))
                break
    e.set_footer(text="Ödüller otomatik gelir • Pro, Max, Ultra x2 • her ay sıfırlanır")
    return e


# ---- 🔊 7/24 ses: kanalda kalır, boştayken ses724.m4a döngüde çalar ----
NOBET_DOSYA, NOBET_SES = "veri_724.json", "ses724.m4a"
try:
    with open(NOBET_DOSYA, encoding="utf-8") as _f:
        nobet = json.load(_f)                    # sunucu id -> ses kanalı id
except (OSError, ValueError):
    nobet = {}
builtins.nobet = nobet                           # müzik modülü bu sunuculardan ayrılmaz


def _nobet_yaz():
    with open(NOBET_DOSYA, "w", encoding="utf-8") as f:
        json.dump(nobet, f)


async def _nobet_cal(gid, kid):
    guild = bot.get_guild(int(gid))
    kanal = guild.get_channel(kid) if guild else None
    if kanal is None:
        return
    vc = guild.voice_client
    if vc is None:
        vc = await kanal.connect(self_deaf=True)
    if not vc.is_connected() or vc.is_playing() or vc.is_paused() or not os.path.exists(NOBET_SES):
        return
    muzik = sys.modules.get("v151")
    yol = muzik.ffmpeg_yolu() if muzik else "ffmpeg"
    ses = discord.PCMVolumeTransformer(
        discord.FFmpegPCMAudio(NOBET_SES, executable=yol, before_options="-stream_loop -1", options="-vn"), volume=0.5)
    ses.nobet = True                             # biri şarkı açınca bu durdurulur
    vc.play(ses)


async def _nobet_dongusu():
    while not bot.is_closed():
        for gid, kid in list(nobet.items()):
            try:
                await _nobet_cal(gid, kid)
            except Exception as e:
                print(f"7/24 ses hatası: {e!r}")
        await asyncio.sleep(20)


_nobet_gorevi = None


@bot.listen("on_ready")
async def _nobet_baslat():
    global _nobet_gorevi
    if _nobet_gorevi is None or _nobet_gorevi.done():
        _nobet_gorevi = asyncio.create_task(_nobet_dongusu())


@bot.command(name="724", hidden=True)   # yalnızca sahip; yardım menülerinde görünmez
@commands.guild_only()
@commands.is_owner()
async def ses724(ctx, islem: str = ""):
    """🔊 (Bot sahibi) 7/24 ses: td!724 (ses dosyası ekleyebilirsin) | td!724 kapat"""
    gid = str(ctx.guild.id)
    if islem == "kapat":
        nobet.pop(gid, None)
        _nobet_yaz()
        if ctx.voice_client:
            await ctx.voice_client.disconnect()
        return await ctx.send("🔇 7/24 ses kapatıldı.")
    if ctx.message.attachments:
        ek = ctx.message.attachments[0]
        if not ek.filename.lower().endswith((".m4a", ".mp3", ".ogg", ".wav")) or ek.size > 15_000_000:
            return await ctx.send("❌ En fazla 15 MB m4a, mp3, ogg ya da wav ekle.")
        await ek.save(NOBET_SES)
    if not os.path.exists(NOBET_SES):
        return await ctx.send("🎵 Önce ses dosyasını ekleyerek `td!724` yaz.")
    if not ctx.author.voice:
        return await ctx.send("❌ Önce bir ses kanalına gir.")
    nobet[gid] = ctx.author.voice.channel.id
    _nobet_yaz()
    vc = ctx.voice_client
    if vc:
        await vc.move_to(ctx.author.voice.channel)
        if getattr(vc.source, "nobet", False):
            vc.stop()                            # yeni dosya hemen başlasın
    await _nobet_cal(gid, nobet[gid])
    await ctx.send("🔊 7/24 ses açık. Kapatmak için `td!724 kapat`.")


# ---- 🧭 Komut keşfi: "bunu denedin mi?" + haftada 3 yeni komut görevi ----
KESIF_DOSYA = "veri_kesif.json"
KESIF_ONERI = ("gunluk", "haftalik", "calis", "balik", "maden", "ciftlik", "adamasmaca", "askolcer", "avatar", "banner",
               "gsezon", "isletme", "ortak", "hediyepaketi", "dukkan", "kartpaketi", "gorevler", "takvim", "sat")
try:
    with open(KESIF_DOSYA, encoding="utf-8") as _f:
        kesif = json.load(_f)
except (OSError, ValueError):
    kesif = {}


@bot.listen("on_command_completion")
async def _kesif(ctx):
    ad = ctx.command.qualified_name
    if ctx.command.hidden:
        return
    u = kesif.setdefault(str(ctx.author.id), {"gorulen": [], "hafta": "", "yeni": 0, "oneri": 0})
    hafta = time.strftime("%G-%V")
    if u["hafta"] != hafta:
        u.update(hafta=hafta, yeni=0)
    satirlar = []
    if ad not in u["gorulen"]:
        u["gorulen"].append(ad)
        if u["yeni"] < 3:
            u["yeni"] += 1
            if u["yeni"] < 3:
                satirlar.append(f"🧭 Keşif görevi **{u['yeni']}/3**: bu hafta 3 yeni komut dene!")
            elif "v15" in sys.modules:
                odul = (500, 750, 1000, 1500)[_bilet_kademe(ctx.author.id)]
                sys.modules["v15"].eko_ekle(0, ctx.author.id, odul)
                satirlar.append(f"🎉 Keşif görevi tamam! **+{odul} 🪙**")
    if time.time() - u["oneri"] > 6 * 3600 and random.random() < 0.25:   # kişiye 6 saatte en fazla bir öneri
        adaylar = [c for c in (bot.get_command(a) for a in KESIF_ONERI) if c and c.name not in u["gorulen"]]
        if adaylar:
            c = random.choice(adaylar)
            u["oneri"] = time.time()
            satirlar.append(f"💡 Bunu denedin mi? `td!{c.name}` — {(c.help or '').split(chr(10))[0][:90]}")
    with open(KESIF_DOSYA + ".tmp", "w", encoding="utf-8") as f:
        json.dump(kesif, f)
    os.replace(KESIF_DOSYA + ".tmp", KESIF_DOSYA)
    if satirlar:
        try:
            await ctx.send("\n".join(satirlar), allowed_mentions=discord.AllowedMentions.none())
        except discord.HTTPException:
            pass


def populer_yazi():
    """Help için en çok kullanılan 15 komut; veri azsa öneri listesiyle tamamlanır."""
    sirali = [a for a, _ in sorted(komut_sayac.items(), key=lambda x: -x[1])] + list(KESIF_ONERI)
    secilen = []
    for a in sirali:
        c = bot.get_command(a)
        if c and not c.hidden and "sahib" not in (c.help or "").lower() and c.name not in secilen:
            secilen.append(c.name)
    return "🔥 **Popüler:** " + " ".join(f"`td!{a}`" for a in secilen[:15])


# ---- 📮 Süresi geçen premium iadesi: DM "premium iadesi" -> şikayet kutusu -> sahip onayı ----
IADE_DOSYA = "veri_iadetalep.json"
try:
    with open(IADE_DOSYA, encoding="utf-8") as _f:
        iade_talep = json.load(_f)                 # kullanıcı id -> talep nedeni
except FileNotFoundError:
    iade_talep = {}


def _iade_yaz():
    with open(IADE_DOSYA, "w", encoding="utf-8") as f:
        json.dump(iade_talep, f)


def _iade_kayit(uid):
    v62 = sys.modules.get("v62")
    return v62.veri["ab"].get(str(uid)) if v62 else None


async def _iade_bildir(uid, yazi):
    try:
        await (await bot.fetch_user(uid)).send(yazi)
    except discord.HTTPException:
        pass


def _iade_yap(uid, miktar):
    """Parayı verir, aboneliği kapatır. Kayıt yoksa False (iki kez iade olmaz)."""
    u, a = str(uid), _iade_kayit(uid)
    if not a:
        return False
    v62, v20 = sys.modules["v62"], sys.modules["v20"]
    v62.veri["ab"].pop(u)
    v62.kaydet()
    if miktar:
        sys.modules["v15"].eko_ekle(0, uid, miktar)
    if a.get("onceki") is None:
        v20.veri["genel"].pop(u, None)
        v20.veri["gk"].pop(u, None)
    else:
        v20.veri["genel"][u] = a["onceki"]
        if a.get("onceki_k") is not None:
            v20.veri["gk"][u] = a["onceki_k"]
    v20.isaretle20()
    return True


class IadeMiktar(discord.ui.Modal, title="İadeyi onayla"):
    def __init__(self, uid, odenen):
        super().__init__()
        self.uid = uid
        self.miktar = discord.ui.TextInput(label="Geri verilecek coin", default=str(odenen), max_length=9)
        self.add_item(self.miktar)

    async def on_submit(self, interaction):
        n = str(self.miktar).strip()
        if not n.isdecimal():
            return await interaction.response.send_message("Sadece sayı yaz.", ephemeral=True)
        if str(self.uid) not in iade_talep or not _iade_yap(self.uid, int(n)):
            return await interaction.response.send_message("Bu talep kapanmış ya da abonelik yok.", ephemeral=True)
        iade_talep.pop(str(self.uid))
        _iade_yaz()
        await interaction.response.edit_message(content=f"✅ <@{self.uid}> onaylandı, {n} 🪙 iade edildi.", view=None)
        await _iade_bildir(self.uid, f"✅ Premium iaden onaylandı: **{n} 🪙** cüzdanına yatırıldı, premium kapatıldı.")


class IadeKarar(discord.ui.DynamicItem[discord.ui.Button], template=r"iade:(?P<karar>onay|red):(?P<uid>\d+)"):
    def __init__(self, karar, uid):
        self.karar, self.uid = karar, uid
        super().__init__(discord.ui.Button(
            label="Onayla" if karar == "onay" else "Reddet", custom_id=f"iade:{karar}:{uid}",
            style=discord.ButtonStyle.success if karar == "onay" else discord.ButtonStyle.danger))

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["karar"], int(match["uid"]))

    async def callback(self, interaction):
        if not await bot.is_owner(interaction.user) or str(self.uid) not in iade_talep:
            return await interaction.response.send_message("Bu talep kapanmış.", ephemeral=True)
        if self.karar == "onay":
            a = _iade_kayit(self.uid) or {}
            return await interaction.response.send_modal(IadeMiktar(self.uid, a.get("odenen", 0)))
        iade_talep.pop(str(self.uid))
        _iade_yaz()
        await interaction.response.edit_message(content=f"❌ <@{self.uid}> talebi reddedildi.", view=None)
        await _iade_bildir(self.uid, "❌ Premium iade talebin reddedildi.")


class SikayetModal(discord.ui.Modal, title="Şikayet kutusu"):
    neden = discord.ui.TextInput(label="Neden iade istiyorsun?", style=discord.TextStyle.paragraph, max_length=800)

    async def on_submit(self, interaction):
        uid, a = interaction.user.id, _iade_kayit(interaction.user.id)
        if not a or str(uid) in iade_talep:
            return await interaction.response.send_message("Aktif aboneliğin yok ya da talebin zaten bekliyor.")
        await interaction.response.defer()
        sahip = (await bot.application_info()).owner
        view = discord.ui.View(timeout=None)
        view.add_item(IadeKarar("onay", uid))
        view.add_item(IadeKarar("red", uid))
        iade_talep[str(uid)] = str(self.neden)
        _iade_yaz()
        await sahip.send(f"📮 **Premium iade talebi**: <@{uid}> (`{uid}`)\nSon ödeme: **{a.get('odenen', 0)} 🪙** "
                         f"(0 ise X Coin ya da otomatik yenileme), tarih <t:{int(a.get('alim', 0))}:f>\n> {str(self.neden)}",
                         view=view, allowed_mentions=discord.AllowedMentions.none())
        await interaction.followup.send("📨 Talebin iletildi. **24 saat** içinde dönüş yapılacak.")


class SikayetView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Şikayet kutusu", emoji="📮", custom_id="iade:sikayet", style=discord.ButtonStyle.primary)
    async def ac(self, interaction, button):
        await interaction.response.send_modal(SikayetModal())


@bot.listen("on_message")
async def _iade_dm(mesaj):
    if mesaj.guild is None and not mesaj.author.bot and re.match(r"\s*premium\s*i(̇)?ades?i?\b", mesaj.content.lower()):
        await mesaj.channel.send("Premium iadesi için şikayet kutusuna bas.", view=SikayetView())


@bot.listen("on_ready")
async def _iade_butonlari():
    bot.add_view(SikayetView())
    bot.add_dynamic_items(IadeKarar)


# ---- ⚙️ 30 otomasyon (moduller/oto.py) ----
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "moduller", "oto.py"), encoding="utf-8") as _f:
    exec(compile(_f.read(), "moduller/oto.py", "exec"), globals())
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "moduller", "sikayet.py"), encoding="utf-8") as _f:   # DM şikayet kutusu
    exec(compile(_f.read(), "moduller/sikayet.py", "exec"), globals())
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "moduller", "premium_ek.py"), encoding="utf-8") as _f:   # ek premium avantajları
    exec(compile(_f.read(), "moduller/premium_ek.py", "exec"), globals())


# ---- AI komut yardımı ----
import math
import os

def ai_komut_listesi(soru, sinir=40):
    """Soruyla en çok eşleşen komutları döner (hepsini göndermek çok uzun olur)."""
    kelimeler = [k for k in re.findall(r"\w+", soru.lower()) if len(k) > 2]
    puanli = []
    for k in bot.commands:
        if k.hidden:
            continue
        adlar = " ".join([k.name, *k.aliases]).lower()
        aciklama = (k.help or k.description or "").split("\n")[0][:100]
        puan = sum(3 * (x[:4] in adlar) + (x[:4] in aciklama.lower()) for x in kelimeler)
        puanli.append((-puan, k.name, f"td!{k.name} {k.usage or k.signature} - {aciklama}"))
    return "\n".join(satir for _, _, satir in sorted(puanli)[:sinir])


AI_CALISTIRILABILIR = {"gunluk", "haftalik", "calis", "dukkan", "bakiye", "yilbasi", "etkinlikler",
                       "premium", "haklarim", "takvim", "gorevler", "kartlarim", "market"}
ai_yardim_gecmis = {}   # kullanıcı -> son mesajlar


class AiCalistirView(discord.ui.View):
    def __init__(self, uid, komut):
        super().__init__(timeout=120)
        self.uid, self.komut = uid, komut
        self.calistir.label = f"td!{komut} çalıştır"

    @discord.ui.button(emoji="▶️", style=discord.ButtonStyle.primary)
    async def calistir(self, interaction, button):
        if interaction.user.id != self.uid:
            return await interaction.response.send_message("Bu buton sana ait değil.", ephemeral=True)
        await interaction.response.defer()
        self.stop()
        mesaj = copy.copy(interaction.message)
        mesaj.author, mesaj.content = interaction.user, f"td!{self.komut}"
        await bot.invoke(await bot.get_context(mesaj))   # yetki ve bekleme süreleri normal uygulanır


def ai_ekler(uid, cevap):
    """Cevaptaki 'KOMUT: ad' satırını butona çevirir."""
    ekler = {"allowed_mentions": discord.AllowedMentions.none()}
    bul = re.search(r"^KOMUT:\s*(?:td!)?(\w+)\s*$", cevap, re.M)
    if bul:
        cevap = cevap.replace(bul.group(0), "").strip()
        k = bot.get_command(bul.group(1))
        if k and k.name in AI_CALISTIRILABILIR:
            ekler["view"] = AiCalistirView(uid, k.name)
    return cevap or "👇", ekler


async def ai_komut_yardimi(kullanici, soru):
    simdi = time.time()
    if simdi - ai_son_soru.get(kullanici.id, 0) < AI_BEKLEME:
        return "⏳ Biraz yavaş, birkaç saniye sonra tekrar dene."
    ai_son_soru[kullanici.id] = simdi
    sistem = ("Sen THEDLAX-BOT'un komut yardımcısısın. Kısa ve Türkçe cevap ver. "
              "Sadece aşağıdaki listedeki komutları öner, komut uydurma; uygun komut yoksa td!help yazmasını söyle. "
              "Örnek kullanım göster. Tek bir parametresiz komut yeterliyse en sona ayrı satırda 'KOMUT: ad' yaz.\n\nKOMUTLAR:\n" + ai_komut_listesi(soru))
    gecmis = ai_yardim_gecmis.get(kullanici.id, [])
    mesajlar = gecmis + [{"role": "user", "parts": [{"text": soru[:500]}]}]
    cevap, hata = await asyncio.to_thread(gemini_istek, mesajlar, sistem)
    if cevap:
        ai_yardim_gecmis[kullanici.id] = (mesajlar + [{"role": "model", "parts": [{"text": cevap}]}])[-6:]
    return f"🤖 {cevap[:1850]}\n-# DlaxBot hata yapabilir." if cevap else f"😵 AI şu an cevap veremiyor. ({hata})"


class AiSoruModal(discord.ui.Modal, title="AI Yardım"):
    soru = discord.ui.TextInput(label="Ne yapmak istiyorsun?", max_length=300,
                                placeholder="Örn: sunucuda çekiliş nasıl yaparım?")

    async def on_submit(self, interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        cevap = await ai_komut_yardimi(interaction.user, str(self.soru))
        cevap, ekler = ai_ekler(interaction.user.id, cevap)
        await interaction.followup.send(cevap, ephemeral=True, **ekler)


class AiYardimView(discord.ui.View):
    """Komut yanlış kullanılınca çıkan 'AI yardım' butonu."""
    def __init__(self, komut):
        super().__init__(timeout=120)
        self.komut = komut

    @discord.ui.button(emoji="🤖", label="AI yardım", style=discord.ButtonStyle.success)
    async def yardim(self, interaction, button):
        await interaction.response.defer(ephemeral=True, thinking=True)
        cevap = await ai_komut_yardimi(interaction.user, f"{self.komut} komutu nasıl kullanılır?")
        cevap, ekler = ai_ekler(interaction.user.id, cevap)
        await interaction.followup.send(cevap, ephemeral=True, **ekler)


@bot.hybrid_command(name="help", aliases=["yardim", "yardım", "komutlar"])
async def help_komutu(ctx, *, soru: str = None):
    """Tüm komutları göster; soru yazarsan AI yardım eder"""
    if soru:
        async with ctx.typing():
            cevap = await ai_komut_yardimi(ctx.author, soru)
        cevap, ekler = ai_ekler(ctx.author.id, cevap)
        await ctx.send(cevap, **ekler)
        return
    sayfalar = yardim_sayfalari()
    banner = await yardim_banner_al()
    view = YardimView(ctx.author.id, sayfalar, bot.user, banner=bool(banner))
    if banner:
        view.mesaj = await ctx.send(populer_yazi(), embed=view.embed_yap(), view=view,
                                    file=discord.File(io.BytesIO(banner), filename="yardim.gif"))
    else:
        view.mesaj = await ctx.send(populer_yazi(), embed=view.embed_yap(), view=view)


# ----------------------------------------------------------------------
# Mesaj dinleyici: AFK + AI (etiket / yanıt)
# ----------------------------------------------------------------------
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    # Güvenlik filtresi (küfür, spam, davet, link) - mesaj silindiyse devam etme
    if message.guild is not None and OTOMOD is not None:
        try:
            if await OTOMOD(message):
                return
        except Exception as e:
            print(f"Otomod hatası: {e!r}")

    # Seviye sistemi (komut olmayan normal mesajlara XP verir)
    if message.guild is not None and SEVIYE_HOOK is not None and not message.content.startswith(PREFIXLER):
        try:
            await SEVIYE_HOOK(message)
        except Exception as e:
            print(f"Seviye hatası: {e!r}")

    icerik = message.content.lower()
    afk_komutu = icerik.startswith(("td!afk", "td/afk"))

    # Cevap verilen mesajı bul (varsa)
    ref = None
    if message.reference and message.reference.message_id:
        ref = message.reference.resolved
        if not isinstance(ref, discord.Message):
            try:
                ref = await message.channel.fetch_message(message.reference.message_id)
            except Exception:
                ref = None

    # 1) Yazan kişi AFK ise modu kapat
    if message.author.id in afk_users and not afk_komutu:
        kayit = afk_users.pop(message.author.id)
        veri_kaydet()
        metin = f"👋 Hoş geldin {message.author.mention}, **{sure_yaz(time.time() - kayit['zaman'])}** AFK'ydın."
        etiketler = kayit.get("etiketler", [])
        if etiketler:
            linkler = ", ".join(f"<@{yid}> [git]({url})" for yid, url in etiketler[:5])
            metin += f"\n📬 Sen yokken **{len(etiketler)}** kez etiketlendin: {linkler}"
        await message.channel.send(metin[:1900], allowed_mentions=NO_PING, delete_after=30)

    # 2) Etiketlenen ya da yanıtlanan kişi AFK mı?
    hedefler = {u.id: u for u in message.mentions}
    if ref is not None:
        hedefler[ref.author.id] = ref.author
    for uid, user in hedefler.items():
        if uid in afk_users and uid != message.author.id:
            kayit = afk_users[uid]
            if len(kayit.setdefault("etiketler", [])) < 10:
                kayit["etiketler"].append([message.author.id, message.jump_url])
                veri_kaydet()
            await message.reply(
                f"💤 **{user.display_name}** şu an AFK: {kayit['sebep']} (<t:{kayit['zaman']}:R>)",
                mention_author=False,
                allowed_mentions=NO_PING,
            )

    # 3) Komutlar
    if message.content.startswith(PREFIXLER):
        await bot.process_commands(message)
        return

    # 4) Bot etiketlendi ya da botun mesajına yanıt verildi -> AI cevap versin
    etiketlendi = bot.user in message.mentions
    yanit = ref is not None and ref.author.id == bot.user.id

    if etiketlendi or yanit:
        if OZELLIK_ACIK is not None and message.guild is not None and not OZELLIK_ACIK(message.guild.id):
            return   # panelden yapay zeka kapatılmış
        soru = (
            message.content
            .replace(f"<@{bot.user.id}>", "")
            .replace(f"<@!{bot.user.id}>", "")
            .strip()
        )
        ctx = await bot.get_context(message)
        await ctx.invoke(ai, soru=soru or None)
        return

    await bot.process_commands(message)


# ek.py: yeni komutlar hep oraya eklenir (main.py'ye bir daha dokunmana gerek yok)
try:
    import ek
    ek.ekle(bot, globals())
except Exception as e:
    print(f"ek.py yüklenemedi: {e!r}")


# ======================================================================
# GÖMÜLÜ MODÜLLER
# ======================================================================

# ---------------------------------------------------------------------- v15
# Modüller moduller/ klasöründe; sıra önemli.
import os as _os
for _ad in ("v15", "v15b", "v15c", "v151", "v18", "v20", "v20_ai", "v22", "v23", "v24", "v32", "v33", "v34", "v35", "v36", "v37", "v21_slash", "v25", "v26", "v28", "v29", "v30", "v31", "v38", "v39", "v40", "v41", "v42", "v43", "v44", "v45", "v46", "kopru", "v47", "v48", "v49", "v50", "v51", "v52", "v53", "v54", "v55", "v56", "v57", "v58", "v59", "v60", "v62", "v63"):
    with open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "moduller", _ad + ".py"), encoding="utf-8", newline="") as _f:
        MODUL_KAYNAK[_ad] = _f.read()

# ---------------------------------------------------------------------- v15b

# ---------------------------------------------------------------------- v15c

# ---------------------------------------------------------------------- v151

# ---------------------------------------------------------------------- v18

# ---------------------------------------------------------------------- v20

# ---------------------------------------------------------------------- v20_ai

# ---------------------------------------------------------------------- v22

# ---------------------------------------------------------------------- v23

# ---------------------------------------------------------------------- v24

# ---------------------------------------------------------------------- v32


# ---------------------------------------------------------------------- v33


# ---------------------------------------------------------------------- v34


# ---------------------------------------------------------------------- v35


# ---------------------------------------------------------------------- v36


# ---------------------------------------------------------------------- v37


# ---------------------------------------------------------------------- v21_slash


# ---------------------------------------------------------------------- v25


# ---------------------------------------------------------------------- v26





# ---------------------------------------------------------------------- v28





















































# 🩺 Kendini onarma: modüller yüklenmeden ÖNCE bozuk veriyi onar ve döngü bekçisini devreye al
try:
    import v44
    v44.erken_baslat()
except Exception as _e:
    print(f"v44 erken başlatma hatası: {_e!r}")


# Botu başlat
token = os.getenv("DISCORD_TOKEN")
if token:
    bot.run(token)
else:
    print("HATA: DISCORD_TOKEN bulunamadı!")
