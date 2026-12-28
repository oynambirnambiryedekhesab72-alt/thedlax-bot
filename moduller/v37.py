# -*- coding: utf-8 -*-
"""
THEDLAX BOT v4.3.98 - Konuşma (TTS/STT) + Kod uzmanı & Canvas + Bot profili

  🗣️ td!konus <metin>        : yazıyı sese çevirir (TTS, mp3)       🎙️ td!yaziyacevir : ses kaydını yazıya çevirir (STT)
  💻 td!kod <istek>          : yapay zekayla kod yazdırır (bot kodu dahil) -> butonlu CANVAS paneli:
                               ◀ ▶ sayfa, ✏️ düzenle (yazı kutusu), 🔁 yapay zekayla değiştir, ▶️ çalıştır (güvenli sandbox), 🧪 kontrol, 📎 dosya
  🤖 td!botprofil            : PREMIUM + Sunucuyu Yönet: botun BU SUNUCUDAKİ adı / avatarı / banner'ı / hakkında yazısı

Kod çalıştırma: güvenlik için sadece izole ortamda: PISTON_URL (önerilen, kendi Piston sunucun) ya da Linux'ta KOD_YEREL=1 + bubblewrap (bwrap).
Hiçbiri yoksa çalıştırma KAPALI kalır, sadece yazma/düzenleme/sözdizimi kontrolü çalışır.
Veri: veri_v37.json
"""
import io
import os
import re
import sys
import ast
import json
import time
import base64
import shutil
import asyncio
import tempfile
import traceback
import urllib.request
import urllib.error

import discord
from discord import app_commands
from discord.ext import commands

from v35 import KilitliView, gizle, Sinirlayici

DOSYA = "veri_v37.json"
NO_PING = discord.AllowedMentions.none()
G = {}
YETENEKLER = {                                  # ad: (görünen ad, PC bedeli, süre sn)
    "duyuru": ("📢 Duyuru gönder", 20, 1800),
    "yavaslat": ("🐢 Yavaş mod ayarla", 15, 1800),
    "konu": ("📝 Kanal konusu değiştir", 10, 1800),
    "sabitle": ("📌 Mesaj sabitle", 10, 1800),
}
DILLER = {"python": ("Python", "python", "py"), "javascript": ("JavaScript", "javascript", "js"), "c": ("C", "c", "c"),
          "cpp": ("C++", "c++", "cpp"), "java": ("Java", "java", "java"), "go": ("Go", "go", "go"), "rust": ("Rust", "rust", "rs")}
SAYFA_KARAKTER = 1500
YASAK_KOD = re.compile(r"keylogger|ransomware|fidye\s*yaz|token\s*(grab|çal|steal)|stealer|ddos|botnet|reverse\s*shell|şifre\s*çal|hesap\s*çal|cookie\s*(çal|steal)", re.I)
TOKEN_RE = re.compile(r"[A-Za-z0-9_\-]{24}\.[A-Za-z0-9_\-]{6}\.[A-Za-z0-9_\-]{27,}")
SESLER = {"kadin": "tr-TR-EmelNeural", "erkek": "tr-TR-AhmetNeural"}
KOD_SISTEM = ("Sen uzman bir yazılım mühendisisin. İsteğe göre ÇALIŞIR, temiz, yorumlu kod yaz. "
              "Cevap biçimi: önce 1-2 cümle Türkçe açıklama, sonra TEK bir kod bloğu (```dil ... ```). "
              "Discord botu istenirse discord.py 2.x kullan, token'ı ASLA koda yazma, os.getenv('DISCORD_TOKEN') ile oku. "
              "Zararlı yazılım, token/şifre/hesap çalma, DDoS, izinsiz erişim, kötüye kullanım kodu YAZMA; kibarca reddet.")

veri = {"kod_hak": {}, "stt_hak": {}}
TTS_LIMIT, TTS_LIMIT_PREMIUM = Sinirlayici(3, 120), Sinirlayici(8, 60)
STT_LIMIT = Sinirlayici(1, 15)
KOD_URET_LIMIT = Sinirlayici(1, 20)
KOD_CALISTIR_LIMIT = Sinirlayici(1, 10)
PROFIL_LIMIT = Sinirlayici(2, 300)
UCRETSIZ_KOD_GUNLUK = 5
UCRETSIZ_STT_GUNLUK = 10


def yukle():
    if os.path.exists(DOSYA):
        try:
            with open(DOSYA, encoding="utf-8") as f:
                veri.update(json.load(f))
        except (OSError, ValueError) as e:
            print(f"v37 verisi okunamadı: {gizle(repr(e))}")
    for k in ("kod_hak", "stt_hak"):
        veri.setdefault(k, {})


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
    except OSError as e:
        print(f"v37 verisi kaydedilemedi: {gizle(repr(e))}")


def m15():
    return sys.modules["v15"]


def m20():
    return sys.modules["v20"]


def premium(gid, uid):
    return bool(m20().vip_mi(gid, uid))


def log_yaz(guild, baslik, yazi):
    v26 = sys.modules.get("v26")
    if v26 is None:
        return None
    try:
        return v26.log26(guild, "mod", baslik, yazi, 0x5865F2)
    except Exception:
        return None


# ======================================================================
# Yapay zeka (Gemini) yardımcıları
# ======================================================================
def anahtar_sec(prem):
    return (G.get("GEMINI_PREMIUM_KEY") if prem else None) or G.get("GEMINI_KEY") or ""


AI_GUNLUK_TAVAN = 400
_AI_SAYAC = {"gun": "", "n": 0, "bekle": 0}


def gemini_metin(istem, sistem, anahtar, parcalar=None):
    """Gemini generateContent (bloklayıcı, thread'de çalışır). (metin, hata) döner."""
    if not anahtar:
        return None, "anahtar yok"
    govde = {"system_instruction": {"parts": [{"text": sistem}]},
             "contents": [{"role": "user", "parts": [{"text": istem}] + (parcalar or [])}],
             "generationConfig": {"temperature": 0.3, "maxOutputTokens": 4096}}
    z = time.time()
    gun = time.strftime("%Y-%m-%d", time.gmtime(z + 10800))
    if _AI_SAYAC["gun"] != gun:
        _AI_SAYAC["gun"], _AI_SAYAC["n"] = gun, 0
    if z < _AI_SAYAC["bekle"]:
        return None, "kota doldu (birkaç dakika sonra dene)"
    if _AI_SAYAC["n"] >= AI_GUNLUK_TAVAN:
        return None, "günlük yapay zeka sınırı doldu"
    _AI_SAYAC["n"] += 1
    modeller = list(G.get("AI_MODELLER") or ["gemini-2.5-flash"])[:3]
    son = "hata"
    for model in modeller:
        r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                   data=json.dumps(govde).encode("utf-8"),
                                   headers={"Content-Type": "application/json; charset=utf-8", "x-goog-api-key": anahtar})
        try:
            with urllib.request.urlopen(r, timeout=70) as c:
                d = json.loads(c.read())
            metin = "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])
            if metin.strip():
                return metin, None
            son = "boş cevap"
        except urllib.error.HTTPError as e:
            son = f"http{e.code}"
            if e.code == 429:
                _AI_SAYAC["bekle"] = time.time() + 300      # kota bitti: 5 dk boyunca boşuna deneme yapma
            if e.code not in (429, 500, 503):
                break
        except Exception:
            son = "hata"
    return None, son


DIL_TAKMA = {"py": "python", "js": "javascript", "node": "javascript", "c++": "cpp", "golang": "go"}


def dil_coz(d):
    d = (d or "python").lower()
    return DIL_TAKMA.get(d, d)


def kod_ayikla(metin):
    """Cevaptan (dil, kod, açıklama) çıkarır."""
    m = re.search(r"```([\w+#-]*)\n(.*?)```", metin, re.S)
    if not m:
        return "python", metin.strip(), ""
    dil = dil_coz(m.group(1))
    dil = dil if dil in DILLER else "python"
    return dil, m.group(2).rstrip(), metin[:m.start()].strip()[:600]


# ======================================================================
# Güvenli kod çalıştırma (sadece izole ortamda)
# ======================================================================
def piston(url, dil, kod):
    govde = {"language": DILLER[dil][1], "version": "*", "files": [{"content": kod}], "run_timeout": 5000, "compile_timeout": 10000}
    r = urllib.request.Request(url, data=json.dumps(govde).encode("utf-8"), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=30) as c:
        d = json.loads(c.read())
    derle = (d.get("compile") or {}).get("output", "") if (d.get("compile") or {}).get("code") not in (0, None) else ""
    run = d.get("run") or {}
    cikti = derle + (run.get("output") or (run.get("stdout", "") + run.get("stderr", "")))
    return (cikti.strip()[:3000] or "(çıktı yok)") + (f"\n[çıkış kodu: {run.get('code')}]" if run.get("code") not in (0, None) else "")


def _limitler():
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_AS, (1024 * 2 ** 20, 1024 * 2 ** 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 ** 20, 2 ** 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))


async def yerel_python(kod):
    """bubblewrap ile ağsız, salt-okunur, geçici dizinli sandbox'ta Python çalıştırır."""
    with tempfile.TemporaryDirectory() as dizin:
        with open(os.path.join(dizin, "main.py"), "w", encoding="utf-8") as f:
            f.write(kod)
        arg = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
        for d in ("/usr", "/bin", "/lib", "/lib64", "/sbin", "/etc/alternatives"):
            if os.path.islink(d):
                arg += ["--symlink", os.readlink(d), d]
            elif os.path.exists(d):
                arg += ["--ro-bind", d, d]
        arg += ["--ro-bind", dizin, "/work", "--chdir", "/work", "--clearenv", "--setenv", "PATH", "/usr/bin:/bin",
                "--setenv", "HOME", "/tmp", "/usr/bin/python3", "-I", "main.py"]
        proc = await asyncio.create_subprocess_exec(*arg, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
                                                    stderr=asyncio.subprocess.STDOUT, preexec_fn=_limitler)
        zaman = False
        try:
            cikti = await asyncio.wait_for(proc.stdout.read(4000), 8)
        except asyncio.TimeoutError:
            cikti, zaman = b"", True
        finally:
            if proc.returncode is None:
                proc.kill()
            await proc.wait()
        yazi = cikti.decode("utf-8", "replace").strip()
        return (yazi or ("(8 saniye içinde bitmedi)" if zaman else "(çıktı yok)"))[:3000]


async def calistir(dil, kod):
    kod = kod[:20000]                                   # çok büyük kodlar sandbox'a gitmez
    url = os.getenv("PISTON_URL", "").strip()
    if url:
        if not url.startswith(("http://", "https://")):
            return "⛔ PISTON_URL geçersiz (http/https olmalı)."
        return await asyncio.to_thread(piston, url, dil, kod)
    if dil == "python" and os.getenv("KOD_YEREL", "").strip().lower() in ("1", "true", "evet") and shutil.which("bwrap"):
        return await yerel_python(kod)
    return ("⛔ Kod çalıştırma kapalı: güvenlik için sadece izole ortamda çalışır. Bot sahibi `PISTON_URL` (önerilen) ya da "
            "Linux'ta `KOD_YEREL=1` + bubblewrap (bwrap) ayarlamalı. Sözdizimi kontrolü için 🧪 butonunu kullan.")


# ======================================================================
# 💻 Kod Canvas paneli
# ======================================================================
def kod_sayfalari(kod):
    sayfalar, parca = [], ""
    for satir in kod.split("\n"):
        if len(parca) + len(satir) + 1 > SAYFA_KARAKTER and parca:
            sayfalar.append(parca)
            parca = ""
        parca += satir[:300] + "\n"
    sayfalar.append(parca)
    return sayfalar


class KodDuzenleModal(discord.ui.Modal):
    def __init__(self, panel):
        super().__init__(title="✏️ Kodu düzenle", timeout=600)
        self.panel = panel
        self.kutu = discord.ui.TextInput(label="Kod", style=discord.TextStyle.paragraph, default=panel.kod[:4000], max_length=4000, required=True)
        self.add_item(self.kutu)

    async def on_submit(self, interaction):
        self.panel.kod, self.panel.sayfa = self.kutu.value, 0
        await interaction.response.edit_message(embed=self.panel.embed(), view=self.panel)

    async def on_error(self, interaction, error):
        print(f"v37 modal hatası: {gizle(repr(error))}")


class KodDegistirModal(discord.ui.Modal):
    def __init__(self, panel):
        super().__init__(title="🔁 Yapay zekayla değiştir", timeout=300)
        self.panel = panel
        self.kutu = discord.ui.TextInput(label="Ne değişsin / ne eklensin?", style=discord.TextStyle.paragraph, max_length=400, required=True)
        self.add_item(self.kutu)

    async def on_submit(self, interaction):
        p = self.panel
        if YASAK_KOD.search(self.kutu.value):
            return await interaction.response.send_message("⛔ Bu tür kodlar yazılmaz.", ephemeral=True)
        if not KOD_URET_LIMIT.dene(interaction.user.id):
            return await interaction.response.send_message("⏳ Birkaç saniye bekle.", ephemeral=True)
        await interaction.response.defer()
        istem = f"Mevcut kod ({p.dil}):\n```{p.dil}\n{p.kod[:6000]}\n```\nİstek: {self.kutu.value}\nKodun TAMAMINI güncellenmiş haliyle ver."
        metin, hata = await asyncio.to_thread(gemini_metin, istem, KOD_SISTEM, anahtar_sec(premium(p.gid, interaction.user.id)))
        if not metin:
            return await interaction.followup.send(f"❌ Yapay zeka şu an cevap veremedi ({hata}).", ephemeral=True)
        p.dil, p.kod, p.aciklama = kod_ayikla(metin)[0], kod_ayikla(metin)[1], kod_ayikla(metin)[2]
        p.sayfa, p.cikti = 0, ""
        p.dil_guncelle()
        await interaction.edit_original_response(embed=p.embed(), view=p)

    async def on_error(self, interaction, error):
        print(f"v37 modal hatası: {gizle(repr(error))}")


class KodCanvas(KilitliView):
    """Kod yaz / düzenle / çalıştır paneli. Sadece açan kişi kullanır; çalıştırma PREMIUM + izole ortam gerektirir."""

    def __init__(self, yazar, gid, dil, kod, aciklama=""):
        super().__init__(yazar.id, 900)
        self.gid, self.dil, self.kod, self.aciklama = gid, dil, kod, aciklama
        self.sayfa, self.cikti = 0, ""
        self.secim = discord.ui.Select(placeholder="🌐 Dil", row=1, options=[
            discord.SelectOption(label=v[0], value=k, default=(k == dil)) for k, v in DILLER.items()])
        self.secim.callback = self.dil_cb
        self.add_item(self.secim)

    def dil_guncelle(self):
        for o in self.secim.options:
            o.default = o.value == self.dil

    def embed(self):
        sayfalar = kod_sayfalari(self.kod)
        self.sayfa = max(0, min(self.sayfa, len(sayfalar) - 1))
        gorunen = sayfalar[self.sayfa].replace("```", "`\u200b``")
        e = discord.Embed(title=f"💻 Kod Canvas • {DILLER[self.dil][0]}", color=0x5865F2, description=f"```{self.dil}\n{gorunen}```")
        if self.aciklama:
            e.add_field(name="💬 Açıklama", value=self.aciklama[:500], inline=False)
        if self.cikti:
            e.add_field(name="▶️ Çıktı", value="```\n" + self.cikti[:900].replace("```", "`\u200b``") + "\n```", inline=False)
        e.set_footer(text=f"Sayfa {self.sayfa + 1}/{len(sayfalar)} • {len(self.kod)} karakter")
        return e

    async def dil_cb(self, interaction):
        v = self.secim.values[0]
        if v in DILLER:
            self.dil = v
            self.dil_guncelle()
        await interaction.response.edit_message(embed=self.embed(), view=self)

    async def sayfa_degistir(self, interaction, yeni):
        self.sayfa = yeni % len(kod_sayfalari(self.kod))
        await interaction.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(emoji="◀️", style=discord.ButtonStyle.secondary, row=0)
    async def geri(self, interaction, button):
        await self.sayfa_degistir(interaction, self.sayfa - 1)

    @discord.ui.button(emoji="▶️", style=discord.ButtonStyle.secondary, row=0)
    async def ileri(self, interaction, button):
        await self.sayfa_degistir(interaction, self.sayfa + 1)

    @discord.ui.button(label="Düzenle", emoji="✏️", style=discord.ButtonStyle.primary, row=0)
    async def duzenle(self, interaction, button):
        await interaction.response.send_modal(KodDuzenleModal(self))

    @discord.ui.button(label="YZ ile değiştir", emoji="🔁", style=discord.ButtonStyle.primary, row=0)
    async def degistir(self, interaction, button):
        await interaction.response.send_modal(KodDegistirModal(self))

    @discord.ui.button(label="Çalıştır", emoji="▶️", style=discord.ButtonStyle.success, row=2)
    async def calistir_btn(self, interaction, button):
        if not premium(self.gid, interaction.user.id):
            return await interaction.response.send_message("💎 Kod çalıştırma sadece PREMIUM (Beta) üyeler içindir. `td!premiumsatinal`", ephemeral=True)
        if not KOD_CALISTIR_LIMIT.dene(interaction.user.id):
            return await interaction.response.send_message("⏳ Çalıştırmalar arasında 10 saniye bekle.", ephemeral=True)
        await interaction.response.defer()
        try:
            self.cikti = gizle(await asyncio.wait_for(calistir(self.dil, self.kod), 45))     # çıktıda sır varsa maskelenir
        except Exception as e:
            print(f"kod çalıştırma hatası: {gizle(repr(e))}")
            self.cikti = "❌ Çalıştırılamadı (zaman aşımı ya da sandbox hatası)."
        await interaction.edit_original_response(embed=self.embed(), view=self)

    @discord.ui.button(label="Kontrol", emoji="🧪", style=discord.ButtonStyle.secondary, row=2)
    async def kontrol(self, interaction, button):
        uyarilar = []
        if TOKEN_RE.search(self.kod):
            uyarilar.append("⚠️ Kodda **bot token'ı** var gibi görünüyor! Hemen sil, `os.getenv('DISCORD_TOKEN')` kullan.")
        if self.dil == "python":
            try:
                ast.parse(self.kod)
                uyarilar.append("✅ Python sözdizimi doğru.")
            except SyntaxError as e:
                uyarilar.append(f"❌ Sözdizimi hatası: satır {e.lineno}: {e.msg}")
        else:
            uyarilar.append("ℹ️ Sözdizimi kontrolü sadece Python için; diğer diller için ▶️ Çalıştır'ı kullan.")
        await interaction.response.send_message("\n".join(uyarilar), ephemeral=True)

    @discord.ui.button(label="Dosya", emoji="📎", style=discord.ButtonStyle.secondary, row=2)
    async def dosya(self, interaction, button):
        await interaction.response.send_message(file=discord.File(io.BytesIO(self.kod.encode("utf-8")), filename=f"kod.{DILLER[self.dil][2]}"), ephemeral=True)

    @discord.ui.button(label="Kapat", emoji="🗑️", style=discord.ButtonStyle.danger, row=2)
    async def kapat_btn(self, interaction, button):
        self.stop()
        await interaction.response.edit_message(view=None)


# ======================================================================
# 🤖 Bot profili paneli (sunucuya özel)
# ======================================================================
def resim_dogrula(bayt):
    if bayt[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if bayt[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if bayt[:4] == b"GIF8":
        return "image/gif"
    if bayt[:4] == b"RIFF" and bayt[8:12] == b"WEBP":
        return "image/webp"
    return None


def nick_temizle(m, n):
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f<>@`*_~|\\]", "", m or "")).strip()[:n]


class ProfilMetinModal(discord.ui.Modal):
    def __init__(self, panel, alan, baslik, etiket, en_cok, uzun=False):
        super().__init__(title=baslik[:45], timeout=300)
        self.panel, self.alan = panel, alan
        self.kutu = discord.ui.TextInput(label=etiket[:45], max_length=en_cok, required=False,
                                         style=discord.TextStyle.paragraph if uzun else discord.TextStyle.short)
        self.add_item(self.kutu)

    async def on_submit(self, interaction):
        deger = nick_temizle(self.kutu.value, 32 if self.alan == "nick" else 190)
        if re.search(r"discord|clyde|everyone|here", deger, re.I):                    # taklitçilik/aldatma engeli
            return await interaction.response.send_message("❌ Bu ad/yazı kullanılamaz (Discord ya da yetkili taklidi gibi görünüyor).", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        await self.panel.yama(interaction, **{self.alan: deger or None})

    async def on_error(self, interaction, error):
        print(f"v37 modal hatası: {gizle(repr(error))}")


class BotProfilPanel(KilitliView):
    """PREMIUM + Sunucuyu Yönet: botun bu sunucudaki görünümü (Discord'un sunucuya özel bot profili özelliği)."""

    def __init__(self, bot, guild, yazar_id):
        super().__init__(yazar_id, 600)
        self.bot, self.guild = bot, guild

    async def interaction_check(self, interaction):
        if not await super().interaction_check(interaction):
            return False
        if not interaction.user.guild_permissions.manage_guild or not premium(self.guild.id, interaction.user.id):
            await interaction.response.send_message("💎 Bunun için PREMIUM (Beta) üyelik ve **Sunucuyu Yönet** yetkisi gerekir.", ephemeral=True)
            return False
        return True

    def embed(self):
        me = self.guild.me
        e = discord.Embed(title="🤖 Bot profili (bu sunucuda)", color=0xF1C40F,
                          description="Botun **sadece bu sunucudaki** adı, avatarı, banner'ı ve hakkında yazısı değişir; diğer sunucular etkilenmez.")
        e.add_field(name="Ad", value=me.nick or me.name, inline=True)
        e.set_thumbnail(url=(me.guild_avatar or me.display_avatar).url)
        return e

    async def yama(self, interaction, **alanlar):
        if not PROFIL_LIMIT.dene(self.guild.id):
            return await interaction.followup.send("⏳ Profil değişikliği çok sık yapıldı (Discord sınırı), birkaç dakika bekle.", ephemeral=True)
        try:
            await self.bot.http.request(discord.http.Route("PATCH", "/guilds/{guild_id}/members/@me", guild_id=self.guild.id), json=alanlar)
        except discord.HTTPException as e:
            return await interaction.followup.send(f"❌ Discord reddetti: `{str(e)[:150]}`", ephemeral=True)
        asyncio.create_task(self._log(interaction))
        await interaction.followup.send("✅ Bot profili güncellendi!", ephemeral=True)
        try:
            await interaction.message.edit(embed=self.embed(), view=self)
        except discord.HTTPException:
            pass

    async def _log(self, interaction):
        c = log_yaz(self.guild, "🤖 Bot profili değişti", f"{interaction.user.mention} botun sunucudaki profilini güncelledi.")
        if c is not None:
            try:
                await c
            except Exception:
                pass

    async def resim_iste(self, interaction, alan):
        await interaction.response.send_message("📎 **60 saniye içinde** bu kanala bir resim yükle (PNG/JPG/GIF/WEBP, en fazla 4 MB).", ephemeral=True)
        try:
            msg = await self.bot.wait_for("message", timeout=60, check=lambda m: m.author.id == interaction.user.id
                                          and m.channel.id == interaction.channel_id and m.attachments)
        except asyncio.TimeoutError:
            return await interaction.followup.send("⌛ Süre doldu.", ephemeral=True)
        att = msg.attachments[0]
        if att.size > 4_000_000:
            return await interaction.followup.send("❌ Resim 4 MB'tan büyük.", ephemeral=True)
        bayt = await att.read()
        tip = resim_dogrula(bayt)
        if tip is None:
            return await interaction.followup.send("❌ Geçerli bir PNG/JPG/GIF/WEBP resmi değil.", ephemeral=True)
        try:
            await msg.delete()
        except discord.HTTPException:
            pass
        await self.yama(interaction, **{alan: f"data:{tip};base64," + base64.b64encode(bayt).decode()})

    @discord.ui.button(label="İsim", emoji="🏷️", style=discord.ButtonStyle.primary, row=0)
    async def isim(self, interaction, button):
        await interaction.response.send_modal(ProfilMetinModal(self, "nick", "Botun sunucudaki adı", "Yeni ad (boş = sıfırla)", 32))

    @discord.ui.button(label="Avatar", emoji="🖼️", style=discord.ButtonStyle.primary, row=0)
    async def avatar(self, interaction, button):
        await self.resim_iste(interaction, "avatar")

    @discord.ui.button(label="Banner", emoji="🎌", style=discord.ButtonStyle.primary, row=0)
    async def banner(self, interaction, button):
        await self.resim_iste(interaction, "banner")

    @discord.ui.button(label="Hakkında", emoji="📝", style=discord.ButtonStyle.primary, row=0)
    async def hakkinda(self, interaction, button):
        await interaction.response.send_modal(ProfilMetinModal(self, "bio", "Botun hakkında yazısı", "Hakkında (boş = sıfırla)", 190, uzun=True))

    @discord.ui.button(label="Sıfırla", emoji="♻️", style=discord.ButtonStyle.danger, row=1)
    async def sifirla(self, interaction, button):
        await interaction.response.defer(ephemeral=True)
        await self.yama(interaction, nick=None, avatar=None, banner=None, bio=None)

    @discord.ui.button(label="Kapat", emoji="✖️", style=discord.ButtonStyle.secondary, row=1)
    async def kapat_btn(self, interaction, button):
        self.stop()
        await interaction.response.edit_message(view=None)


# ======================================================================
class V37(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # ------------------------------------------------------------------ TTS / STT
    @commands.hybrid_command(name="konus", aliases=["tts", "seslendir"], usage="[kadin|erkek] <metin>")
    @app_commands.describe(metin="Seslendirilecek yazı (başına kadin/erkek yazabilirsin)")
    @commands.guild_only()
    async def konus(self, ctx, *, metin: str):
        """🗣️ Yazıyı sese çevirir (TTS) ve mp3 olarak gönderir"""
        prem = premium(ctx.guild.id, ctx.author.id)
        sinir = TTS_LIMIT_PREMIUM if prem else TTS_LIMIT
        parca = metin.strip().split(None, 1)
        ses = SESLER["kadin"]
        if parca and parca[0].lower() in SESLER:
            ses, metin = SESLER[parca[0].lower()], (parca[1] if len(parca) > 1 else "")
        metin = re.sub(r"<[@#:][^>]+>|https?://\S+", "", metin).strip()               # etiket/emoji/link okunmasın
        en_cok = 1500 if prem else 500
        if len(metin) < 2:
            return await ctx.send("❌ Seslendirilecek bir yazı yaz. Örnek: `td!konus erkek Merhaba millet!`")
        if len(metin) > en_cok:
            return await ctx.send(f"❌ En fazla {en_cok} karakter" + ("" if prem else " (PREMIUM'da 1500)") + ".")
        if not sinir.dene(ctx.author.id):
            return await ctx.send("⏳ Çok sık seslendirme yapıyorsun, biraz bekle." + ("" if prem else " (PREMIUM'da sınır daha geniş)"))
        if not m20().hak_harca(ctx.guild.id, ctx.author.id, "ses"):      # ücretsiz: günde toplam 3 (TTS + STT)
            return await ctx.send(m20().hak_mesaj("ses", ctx.guild.id, ctx.author.id))
        await ctx.defer()
        bayt, hata = None, None
        try:
            import edge_tts
            tampon = bytearray()
            async for p in edge_tts.Communicate(metin, ses).stream():
                if p["type"] == "audio":
                    tampon += p["data"]
            bayt = bytes(tampon)
        except ImportError:
            try:
                from gtts import gTTS

                def gtts_uret():
                    fp = io.BytesIO()
                    gTTS(text=metin, lang="tr").write_to_fp(fp)
                    return fp.getvalue()
                bayt = await asyncio.to_thread(gtts_uret)
            except ImportError:
                hata = "TTS kütüphanesi yok: `pip install edge-tts` (ya da `pip install gTTS`)"
            except Exception as e:
                hata = "seslendirme hatası"
                print(f"gTTS hatası: {gizle(repr(e))}")
        except Exception as e:
            hata = "seslendirme hatası"
            print(f"edge-tts hatası: {gizle(repr(e))}")
        if not bayt:
            m20().hak_iade(ctx.guild.id, ctx.author.id, "ses")
            return await ctx.send(f"❌ {hata or 'Ses üretilemedi.'}")
        if len(bayt) > ctx.guild.filesize_limit:
            m20().hak_iade(ctx.guild.id, ctx.author.id, "ses")
            return await ctx.send("❌ Ses dosyası bu sunucunun dosya sınırını aşıyor, metni kısalt.")
        await ctx.send("🗣️ Hazır!", file=discord.File(io.BytesIO(bayt), filename="konusma.mp3"))

    @commands.command(name="yaziyacevir", aliases=["stt", "transkript", "sesyazi"])
    @commands.guild_only()
    async def yaziyacevir(self, ctx):
        """🎙️ Ses kaydını yazıya çevirir (STT): ses dosyası/sesli mesaj ekle ya da birine yanıt ver"""
        ek = None
        for kaynak in (ctx.message, getattr(ctx.message.reference, "resolved", None)):
            if isinstance(kaynak, discord.Message):
                for a in kaynak.attachments:
                    if (a.content_type or "").startswith(("audio", "video/ogg")) or a.filename.lower().endswith((".ogg", ".mp3", ".wav", ".m4a", ".flac", ".aac", ".opus")):
                        ek = a
                        break
            if ek:
                break
        if ek is None:
            return await ctx.send("🎙️ Bir **ses dosyası / sesli mesaj** ekleyerek bu komutu yaz, ya da ses içeren bir mesaja **yanıt (reply)** vererek yaz.")
        if ek.size > 15_000_000:
            return await ctx.send("❌ Ses dosyası 15 MB'tan büyük.")
        if not STT_LIMIT.dene(ctx.author.id):
            return await ctx.send("⏳ Birkaç saniye bekle.")
        if not m20().hak_harca(ctx.guild.id, ctx.author.id, "ses"):      # ücretsiz: günde toplam 3 (TTS + STT)
            return await ctx.send(m20().hak_mesaj("ses", ctx.guild.id, ctx.author.id))
        durum = await ctx.send("🎙️ Dinliyorum...")
        bayt = await ek.read()
        mime = (ek.content_type or "").split(";")[0] or "audio/ogg"
        if not mime.startswith(("audio", "video/ogg")):
            mime = {"mp3": "audio/mp3", "wav": "audio/wav", "m4a": "audio/mp4", "flac": "audio/flac", "aac": "audio/aac"}.get(ek.filename.rsplit(".", 1)[-1].lower(), "audio/ogg")
        parcalar = [{"inline_data": {"mime_type": "audio/ogg" if mime == "video/ogg" else mime, "data": base64.b64encode(bayt).decode()}}]
        metin, hata = await asyncio.to_thread(
            gemini_metin, "Bu ses kaydını kelimesi kelimesine yazıya dök. Konuşma dili neyse o dilde yaz. Sadece transkripti ver, yorum ekleme.",
            "Sen bir ses-yazı çeviri aracısın. Sadece duyduğunu yaz.", anahtar_sec(premium(ctx.guild.id, ctx.author.id)), parcalar)
        if not metin:
            m20().hak_iade(ctx.guild.id, ctx.author.id, "ses")
            return await durum.edit(content=f"❌ Ses yazıya çevrilemedi ({hata}).")
        e = discord.Embed(title="🎙️ Ses → Yazı", description=discord.utils.escape_mentions(metin.strip())[:4000], color=0x5865F2)
        await durum.edit(content=None, embed=e)

    # ------------------------------------------------------------------ Kod uzmanı + Canvas
    @commands.hybrid_command(name="kod", aliases=["code", "kodyaz"], usage="<ne yazılsın>")
    @app_commands.describe(istek="Ne yazılsın? Örn: ban/kick komutlu discord botu, python hesap makinesi")
    @commands.guild_only()
    async def kod(self, ctx, *, istek: str):
        """💻 Yapay zekayla kod yazdırır (Discord botu dahil) ve butonlu Canvas paneli açar"""
        if len(istek) < 5 or len(istek) > 600:
            return await ctx.send("❌ İsteğin 5-600 karakter olmalı. Örnek: `td!kod selam diyen basit bir discord botu`")
        if YASAK_KOD.search(istek):
            return await ctx.send("⛔ Zararlı yazılım / hesap çalma / kötüye kullanım amaçlı kod yazmam.")
        prem = premium(ctx.guild.id, ctx.author.id)
        bugun = time.strftime("%Y-%m-%d")
        gun, adet = veri["kod_hak"].get(str(ctx.author.id), ["", 0])
        adet = adet if gun == bugun else 0
        if not prem and adet >= UCRETSIZ_KOD_GUNLUK:
            return await ctx.send(f"💎 Günlük {UCRETSIZ_KOD_GUNLUK} ücretsiz kod hakkını kullandın. PREMIUM (Beta) ile sınırsız: `td!premiumsatinal`")
        if not KOD_URET_LIMIT.dene(ctx.author.id):
            return await ctx.send("⏳ Birkaç saniye bekle.")
        await ctx.defer()
        durum = await ctx.send("💻 Kodu yazıyorum...")
        metin, hata = await asyncio.to_thread(gemini_metin, istek, KOD_SISTEM, anahtar_sec(prem))
        if not metin:
            return await durum.edit(content=f"❌ Yapay zeka şu an cevap veremedi ({hata}).")
        dil, kod, aciklama = kod_ayikla(metin)
        if not kod.strip():
            return await durum.edit(content="❌ Kod üretilemedi, isteği daha açık yazıp tekrar dene.")
        veri["kod_hak"][str(ctx.author.id)] = [bugun, adet + 1]
        kaydet()
        v = KodCanvas(ctx.author, ctx.guild.id, dil, kod, aciklama)
        v.mesaj = await durum.edit(content=None, embed=v.embed(), view=v)

    @commands.hybrid_command(name="canvas", aliases=["kodpanel"], usage="[dil]")
    @app_commands.describe(dil="python, javascript, c, cpp, java, go, rust")
    @commands.guild_only()
    async def canvas(self, ctx, dil: str = "python"):
        """🧩 Boş Kod Canvas açar: ✏️ ile kodunu yaz, 🧪 kontrol et, ▶️ çalıştır (PREMIUM)"""
        dil = dil_coz(dil)
        if dil not in DILLER:
            return await ctx.send("❌ Diller: " + ", ".join(DILLER))
        v = KodCanvas(ctx.author, ctx.guild.id, dil, "# Kodunu ✏️ Düzenle ile yaz\n", "")
        v.mesaj = await ctx.send(embed=v.embed(), view=v)

    # ------------------------------------------------------------------ Bot profili
    @commands.hybrid_command(name="botprofil", aliases=["botgorunum"])
    @commands.guild_only()
    async def botprofil(self, ctx):
        """🤖 PREMIUM: botun bu sunucudaki adını/avatarını/banner'ını/hakkında yazısını değiştir (Sunucuyu Yönet)"""
        if not ctx.author.guild_permissions.manage_guild:
            return await ctx.send("❌ Bunun için **Sunucuyu Yönet** yetkisi gerekir.")
        if not premium(ctx.guild.id, ctx.author.id):
            return await ctx.send("💎 Bu özellik PREMIUM (Beta) üyeler içindir. `td!premiumsatinal`")
        if m20().kademe_al(ctx.guild.id, ctx.author.id) < 3:
            return await ctx.send("👑 Bot profili **Ultra** kademesine özeldir. `td!premiumsatinal`")
        v = BotProfilPanel(self.bot, ctx.guild, ctx.author.id)
        v.mesaj = await ctx.send(embed=v.embed(), view=v)



YARDIM = {
    "🧠 Konuşma & Kod (v4.3.98)": [
        "`haklarim` Günlük yapay zeka ve ses (TTS/STT) hakların  •  kademene göre artar",
        "`konus [kadin|erkek] <metin>` Yazıyı sese çevirir (TTS)  •  `yaziyacevir` Ses kaydını yazıya çevirir (ses ekle ya da yanıt ver)",
        "`kod <istek>` Yapay zekayla kod yazdırır (Discord botu dahil) + butonlu Canvas  •  `canvas [dil]` Boş canvas",
        "Canvas: ◀ ▶ sayfa, ✏️ düzenle (yazı kutusu), 🔁 yapay zekayla değiştir, 🧪 kontrol, 📎 dosya, ▶️ çalıştır (PREMIUM, izole ortam gerekir)",
        "`botprofil` (PREMIUM + Sunucuyu Yönet) Botun bu sunucudaki adı/avatarı/banner'ı/hakkında yazısı",
    ],
}


async def kur(bot, g):
    G.update(g)
    yukle()
    await bot.add_cog(V37(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek.update(YARDIM)
