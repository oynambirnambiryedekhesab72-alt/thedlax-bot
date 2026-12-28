# -*- coding: utf-8 -*-
"""
THEDLAX BOT v4.8 - 🤖 Dlax yapay zeka modelleri + her yanıtın altında 👍 👎 🔄 🔊 butonları ve model seçme menüsü

• Her planın kendi modelleri vardır, model yükseldikçe yapay zeka güçlenir (daha güçlü arka plan modeli,
  daha uzun düşünme, daha uzun cevap, web araması).
• td!model : modelleri ve güçlerini gösterir, oradan seçilir.  td!model <ad> : doğrudan seçer.
• Her yapay zeka cevabının altında: 👍 👎 🔄 (yeniden dene) 🔊 (sesli söyle) + model seç menüsü.

Ayarlanabilir yer: MODELLER (güç, düşünme, uzunluk, plan). Veri: veri_v46.json
"""
import os
import io
import re
import sys
import json
import time
import asyncio

import discord
from discord.ext import commands

DOSYA = "veri_v46.json"
DURUM = {"kirli": False}
G = {}
veri = {"secim": {}, "oy": {}, "kul": {}, "yanit": {}}

PLAN_AD = {0: "Ücretsiz", 1: "Pro", 2: "Max", 3: "Ultra"}
PLAN_EMOJI = {0: "🆓", 1: "💠", 2: "💎", 3: "👑"}
VARSAYILAN = {0: "dlax-1.0-turbo-lite", 1: "dlax-1.1-turbo", 2: "dlax-1.0-max", 3: "dlax-1.0-omega-max"}

# ad, plan (en az bu plan), güç 1-10, hız 1-10, arka plan ("hafif"/"guclu"), düşünme, en fazla cevap uzunluğu, web araması, ek sistem yönergesi, açıklama
M = [
    ("dlax-1.0-turbo-lite", 0, 2, 10, "hafif", "minimal", 1500, False, "Kısa ve hızlı cevap ver.", "Ücretsiz • çok hızlı, kısa cevaplar"),
    ("dlax-1.0-fast", 1, 3, 9, "hafif", "minimal", 2000, True, "Hızlı ve net cevap ver.", "Hızlı sohbet, web aramalı"),
    ("dlax-1.0-spark", 1, 4, 8, "hafif", "low", 3000, True, "Yaratıcı ve eğlenceli ol.", "Yaratıcı yazı ve fikirler"),
    ("dlax-1.1-turbo", 1, 4, 8, "guclu", "minimal", 2500, True, "", "Pro'nun dengeli modeli"),
    ("dlax-1.0-pydrogen-lite", 1, 5, 7, "guclu", "low", 3000, True, "Soruyu kısaca düşünüp doğru cevap ver.", "Biraz düşünür, daha isabetli"),
    ("dlax-1.0-max", 2, 6, 6, "guclu", "low", 4000, True, "Ayrıntılı ve doğru cevap ver.", "Max'in ana modeli, ayrıntılı"),
    ("dlax-1.0-omni", 2, 7, 6, "guclu", "medium", 4000, True, "Görselleri ve metni dikkatle birlikte yorumla.", "Görsel ve metni birlikte iyi yorumlar"),
    ("dlax-1.0-sec", 2, 7, 5, "guclu", "medium", 4000, True, "Bilgiyi dikkatle doğrula, emin olmadığın yerde belirt.", "Dikkatli ve doğrulayıcı"),
    ("dlax-1.1-nebula", 2, 7, 5, "guclu", "medium", 4500, True, "Derin ama anlaşılır açıkla.", "Derin ve anlaşılır açıklamalar"),
    ("dlax-1.0-pydrogen", 2, 8, 4, "guclu", "high", 5000, True, "Adım adım düşünerek en doğru cevabı ver.", "Uzun düşünür, güçlü akıl yürütme"),
    ("dlax-1.0-titan", 3, 9, 4, "guclu", "high", 6000, True, "Çok ayrıntılı, kapsamlı ve yapılandırılmış cevap ver.", "Çok kapsamlı, uzun cevaplar"),
    ("dlax-1.2-quantum", 3, 9, 3, "guclu", "high", 6000, True, "Zor problemlerde derin ve titiz düşün.", "Zor problem ve kod için"),
    ("dlax-1.0-omega-max", 3, 10, 3, "guclu", "high", 8000, True, "En üst düzeyde derin, doğru ve kapsamlı düşün; gerekirse uzun yaz.", "En güçlü model"),
]
MODELLER = {x[0]: dict(ad=x[0], plan=x[1], guc=x[2], hiz=x[3], gem=x[4], dusun=x[5], token=x[6], arama=x[7], ek=x[8], aciklama=x[9]) for x in M}
GORSEL = {0: "🟢", 1: "🔵", 2: "🟣", 3: "🟠"}


class AiMetin(str):
    """Yapay zeka cevabı: normal yazı gibi davranır, ayrıca cevabın başarılı olup olmadığını ve modelini taşır."""
    ok = False
    model = ""


def isaretle():
    DURUM["kirli"] = True


def yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            v = json.load(f)
        for k in veri:
            if isinstance(v.get(k), dict):
                veri[k] = v[k]
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        print(f"v46 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v46 verisi kaydedilemedi: {e!r}")


async def kaydet_dongusu():
    while True:
        await asyncio.sleep(60)
        if DURUM["kirli"]:
            kaydet()


def bar(n):
    return "▰" * n + "▱" * (10 - n)


async def plan_al(bot, gid, uid):
    """0 ücretsiz, 1 Pro, 2 Max, 3 Ultra. Bot sahibi her modeli kullanır."""
    try:
        if await bot.is_owner(discord.Object(id=uid)):
            return 3
    except Exception:
        pass
    try:
        v20 = sys.modules["v20"]
        if v20.vip_mi(gid, uid):
            return int(v20.kademe_al(gid, uid))
    except Exception:
        pass
    return 0


def izinli(plan):
    return [x for x in MODELLER.values() if x["plan"] <= plan]


def secili(uid, plan):
    ad = veri["secim"].get(str(uid))
    x = MODELLER.get(ad)
    if x and x["plan"] <= plan:
        return x
    return MODELLER[VARSAYILAN[plan]]


# ======================================================================= v20_ai'ya bağlantı
def sar():
    """v20_ai.HizliAI.ai_cevapla'yı sarar: kişinin modelini seçer ve cevabı AiMetin olarak döndürür."""
    v = sys.modules.get("v20_ai")
    if v is None or not hasattr(v, "MODEL_PROFIL"):
        print("v46: v20_ai bulunamadı, model sistemi bağlanamadı")
        return
    orj = v.HizliAI.ai_cevapla

    async def ai_cevapla(self, kullanici, kanal_id, soru, *a, **kw):
        zorla = kw.pop("model_adi", None)
        gid = getattr(getattr(kullanici, "guild", None), "id", 0)
        plan = await plan_al(self.bot, gid, kullanici.id)
        mp = MODELLER.get(zorla) if zorla and MODELLER.get(zorla, {}).get("plan", 9) <= plan else secili(kullanici.id, plan)
        sonuc = {}
        t1, t2 = v.MODEL_PROFIL.set(mp), v.AI_SONUC.set(sonuc)
        try:
            cevap = await orj(self, kullanici, kanal_id, soru, *a, **kw)
        finally:
            v.MODEL_PROFIL.reset(t1)
            v.AI_SONUC.reset(t2)
        if not cevap:
            return cevap
        c = AiMetin(cevap)
        c.ok = bool(sonuc.get("ok"))
        c.model = mp["ad"]
        if c.ok:
            veri["kul"][mp["ad"]] = veri["kul"].get(mp["ad"], 0) + 1
            isaretle()
            try:
                sys.modules["v45"].kazan(kullanici.id, "ai")
                sys.modules["v48"].say(kullanici.id, "ai") if "v48" in sys.modules else None      # yapay zeka kullanana küçük altın
            except Exception:
                pass
        return c

    v.HizliAI.ai_cevapla = ai_cevapla


async def yanit_view(cog, kullanici, guild, soru, resimler, cevap, tek_parca):
    """v20_ai'nın yanıt gönderen yerleri burayı çağırır. Cevap başarılı değilse buton konmaz."""
    if not getattr(cevap, "ok", False) or guild is None or not soru:
        return None
    try:
        return await YanitView(cog, kullanici, guild, soru, resimler or [], cevap, tek_parca).hazirla()
    except Exception as e:
        print(f"v46 buton hatası: {e!r}")
        return None


# ======================================================================= Butonlar
def tts_metni(cevap, sinir):
    m = str(cevap).split("\n\n🔎 Webde aradım:")[0]
    m = re.sub(r"<[@#:][^>]+>|https?://\S+|\[([^\]]*)\]\([^)]*\)", lambda x: x.group(1) or "", m)
    m = re.sub(r"[*_~`#>|]", "", m)
    m = re.sub(r"[\U00010000-\U0010ffff☀-➿]", "", m)
    return re.sub(r"\s+", " ", m).strip()[:sinir]


async def tts_uret(metin):
    try:
        import edge_tts
        tampon = bytearray()
        async for p in edge_tts.Communicate(metin, "tr-TR-EmelNeural").stream():
            if p["type"] == "audio":
                tampon += p["data"]
        return bytes(tampon), None
    except ImportError:
        pass
    except Exception as e:
        print(f"v46 edge-tts hatası: {e!r}")
        return None, "seslendirme hatası"
    try:
        from gtts import gTTS

        def uret():
            fp = io.BytesIO()
            gTTS(text=metin, lang="tr").write_to_fp(fp)
            return fp.getvalue()
        return await asyncio.to_thread(uret), None
    except ImportError:
        return None, "TTS kütüphanesi kurulu değil (edge-tts)"
    except Exception as e:
        print(f"v46 gTTS hatası: {e!r}")
        return None, "seslendirme hatası"


# ======================================================================= Kalıcı buton kaydı
RESIM_KLASOR = "veri_v46_resim"
KALICI_MAX = 400           # en son bu kadar cevabın butonu bot yeniden başlasa da çalışır
KALICI_GUN = 14            # bundan eski kayıtlar açılışta silinir
RESIM_SINIR = 3_000_000    # bundan büyük görseller diske yazılmaz (yeniden dene görselsiz çalışır)
CANLI = {}                 # {mesaj_id(str): YanitView} ekleme sırası = eskilik sırası
SES_ONBELLEK = {}          # {anahtar: mp3 baytları}, en fazla 20


def resim_yaz(mid, resimler):
    yollar = []
    if not resimler or sum(len(b) for _, b in resimler) > RESIM_SINIR:
        return yollar
    os.makedirs(RESIM_KLASOR, exist_ok=True)
    for i, (ad, bayt) in enumerate(resimler):
        yol = os.path.join(RESIM_KLASOR, f"{mid}_{i}.bin")
        with open(yol, "wb") as f:
            f.write(bayt)
        yollar.append([ad, yol])
    return yollar


def resim_oku(mid):
    sonuc = []
    for ad, yol in veri["yanit"].get(str(mid), {}).get("res", []):
        try:
            with open(yol, "rb") as f:
                sonuc.append((ad, f.read()))
        except OSError:
            pass
    return sonuc


def yanit_sil(mid):
    """Kaydı, dosyalarını ve canlı görünümü kaldırır."""
    mid = str(mid)
    kayit = veri["yanit"].pop(mid, None)
    v = CANLI.pop(mid, None)
    if v is not None:
        v.stop()
    if kayit:
        for _, yol in kayit.get("res", []):
            try:
                os.remove(yol)
            except OSError:
                pass
        isaretle()


class ModelSecim(discord.ui.Select):
    def __init__(self, view_, plan, mevcut):
        secenek = [discord.SelectOption(label=x["ad"], value=x["ad"], default=(x["ad"] == mevcut),
                                        description=f"Güç {x['guc']}/10 • {x['aciklama']}"[:100], emoji=GORSEL[x["plan"]])
                   for x in izinli(plan)]
        super().__init__(placeholder=f"🤖 {mevcut} • modeli değiştir", options=secenek[:25], row=0, custom_id="dlax_yv_model")
        self.v = view_

    async def callback(self, interaction):
        await self.v.yeniden(interaction, self.values[0], kalici=True)


class YanitView(discord.ui.View):
    def __init__(self, cog, kullanici, guild, soru, resimler, cevap, tek_parca):
        super().__init__(timeout=None)   # kalıcı: butonlar süre dolunca kalkmaz, bot yeniden başlasa da çalışır
        self.cog, self.kullanici, self.guild = cog, kullanici, guild
        self.soru, self.cevap, self.tek_parca = soru, cevap, tek_parca
        self._mesaj = None
        self._mid_sakla = 0
        self._resimler = resimler if sum(len(b) for _, b in resimler) < 12_000_000 else []
        self.model = getattr(cevap, "model", "")
        self.oylar = set()
        self.mesgul = False
        self.plan_ = None
        self.secim = None

    async def hazirla(self):
        """Plan bilgisini alır. Model her cevapta seçilmez, `td!model` komutuyla seçilir."""
        self.plan_ = await plan_al(self.cog.bot, self.guild.id, self.kullanici.id)
        return self

    # ---- kalıcılık
    def _anahtar(self):
        return (self._mesaj.id if self._mesaj is not None else self._mid_sakla) or id(self)

    @property
    def mesaj(self):
        return self._mesaj

    @mesaj.setter
    def mesaj(self, deger):
        self._mesaj = deger
        if deger is not None:
            self._kalici_yaz()

    @property
    def resimler(self):
        return self._resimler if self._resimler is not None else resim_oku(self._anahtar())

    @property
    def ses_bayt(self):
        return SES_ONBELLEK.get(self._anahtar())

    @ses_bayt.setter
    def ses_bayt(self, deger):
        if deger is None:
            SES_ONBELLEK.pop(self._anahtar(), None)
            return
        SES_ONBELLEK[self._anahtar()] = deger
        while len(SES_ONBELLEK) > 20:
            SES_ONBELLEK.pop(next(iter(SES_ONBELLEK)))

    def _kalici_yaz(self):
        """Cevabı diske yazar, bellekteki ağır verileri bırakır; son KALICI_MAX cevap canlı tutulur."""
        if self._mesaj is None:
            return
        try:
            mid = str(self._mesaj.id)
            if self._resimler is not None:
                yollar = resim_yaz(mid, self._resimler)
                self._resimler = None
            else:
                yollar = veri["yanit"].get(mid, {}).get("res", [])
            metin = str(self.cevap)[:3000]
            c = AiMetin(metin)
            c.ok, c.model = getattr(self.cevap, "ok", True), self.model
            self.cevap, self.soru = c, self.soru[:4000]
            veri["yanit"][mid] = {"k": self.kullanici.id, "g": self.guild.id, "soru": self.soru, "cevap": metin,
                                  "model": self.model, "tek": bool(self.tek_parca), "t": int(time.time()),
                                  "oy": list(self.oylar), "res": yollar}
            CANLI.pop(mid, None)
            CANLI[mid] = self
            while len(CANLI) > KALICI_MAX:
                yanit_sil(next(iter(CANLI)))
            isaretle()
        except Exception as e:
            print(f"v46 buton kaydı hatası: {e!r}")

    @classmethod
    def kayittan(cls, cog, guild, mid, kayit):
        """Diskteki kayıttan, bot yeniden başladıktan sonra butonları geri kurar."""
        cevap = AiMetin(kayit["cevap"])
        cevap.ok, cevap.model = True, kayit["model"]
        v = cls(cog, discord.Object(id=kayit["k"]), guild, kayit["soru"], [], cevap, kayit["tek"])
        v._resimler = None
        v._mid_sakla = int(mid)
        v.oylar = set(kayit.get("oy", []))
        return v

    async def on_timeout(self):
        if self.mesaj is not None:
            try:
                await self.mesaj.edit(view=None)
            except discord.HTTPException:
                pass

    def sahibi_mi(self, interaction):
        return interaction.user.id == self.kullanici.id

    async def oy(self, interaction, yon):
        if interaction.user.id in self.oylar:
            return await interaction.response.send_message("Zaten oy verdin.", ephemeral=True)
        self.oylar.add(interaction.user.id)
        self._kalici_yaz()
        o = veri["oy"].setdefault(self.model, [0, 0])
        o[yon] += 1
        isaretle()
        if yon == 0:
            await interaction.response.send_message("👍 Teşekkürler!", ephemeral=True)
        else:
            await interaction.response.send_message("Modelimi değiştirebilirim👍🤑 Menüden başka model seç ya da 🔄 ile tekrar dene.", ephemeral=True)

    @discord.ui.button(emoji="👍", style=discord.ButtonStyle.secondary, row=1, custom_id="dlax_yv_up")
    async def begen(self, interaction, button):
        await self.oy(interaction, 0)

    @discord.ui.button(emoji="👎", style=discord.ButtonStyle.secondary, row=1, custom_id="dlax_yv_down")
    async def begenme(self, interaction, button):
        await self.oy(interaction, 1)

    @discord.ui.button(label="Yeniden dene", emoji="🔄", style=discord.ButtonStyle.primary, row=1, custom_id="dlax_yv_tekrar")
    async def tekrar(self, interaction, button):
        await self.yeniden(interaction, None, kalici=False)

    @discord.ui.button(label="Sesli söyle", emoji="🔊", style=discord.ButtonStyle.success, row=1, custom_id="dlax_yv_ses")
    async def sesli(self, interaction, button):
        uid = interaction.user.id
        v20 = sys.modules["v20"]
        if self.ses_bayt is None:
            prem = False
            try:
                prem = bool(v20.vip_mi(self.guild.id, uid))
            except Exception:
                pass
            metin = tts_metni(self.cevap, 1500 if prem else 500)
            if len(metin) < 2:
                return await interaction.response.send_message("❌ Seslendirilecek yazı yok.", ephemeral=True)
            try:
                tl = sys.modules["v37"].TTS_LIMIT_PREMIUM if prem else sys.modules["v37"].TTS_LIMIT
                if not tl.dene(uid):
                    return await interaction.response.send_message("⏳ Çok sık seslendirme yapıyorsun, biraz bekle.", ephemeral=True)
            except Exception:
                pass
            if not v20.hak_harca(self.guild.id, uid, "ses"):
                return await interaction.response.send_message(v20.hak_mesaj("ses", self.guild.id, uid), ephemeral=True)
            await interaction.response.defer()
            bayt, hata = await tts_uret(metin)
            if not bayt:
                v20.hak_iade(self.guild.id, uid, "ses")
                return await interaction.followup.send(f"❌ {hata or 'Ses üretilemedi.'}", ephemeral=True)
            if len(bayt) > self.guild.filesize_limit:
                v20.hak_iade(self.guild.id, uid, "ses")
                return await interaction.followup.send("❌ Ses dosyası sunucunun dosya sınırını aşıyor.", ephemeral=True)
            self.ses_bayt = bayt
            await interaction.followup.send("🗣️ Hazır!", file=discord.File(io.BytesIO(bayt), filename="dlax-ses.mp3"))
        else:                                                # aynı cevap tekrar seslendirilmez, hak yakmadan ver
            await interaction.response.send_message("🗣️ Hazır!", file=discord.File(io.BytesIO(self.ses_bayt), filename="dlax-ses.mp3"))

    async def yeniden(self, interaction, model_adi, kalici):
        """Aynı soruyu (istenirse başka modelle) yeniden cevaplar."""
        if not self.sahibi_mi(interaction):
            return await interaction.response.send_message("❌ Bunu sadece soruyu soran kişi yapabilir. Sen de kendi sorunu `td!ai` ile sorabilirsin.", ephemeral=True)
        if self.mesgul:
            return await interaction.response.send_message("⏳ Cevap hazırlanıyor.", ephemeral=True)
        self.mesgul = True
        try:
            await interaction.response.defer()
            if model_adi and kalici:
                veri["secim"][str(interaction.user.id)] = model_adi
                isaretle()
            cevap = await self.cog.ai_cevapla(interaction.user, interaction.channel_id, self.soru, self.resimler,
                                              yeniden=True, model_adi=model_adi)
            if not cevap:
                return await interaction.followup.send("😵 Cevap alınamadı.", ephemeral=True)
            if not getattr(cevap, "ok", False):
                return await interaction.followup.send(str(cevap)[:1900], ephemeral=True)
            self.cevap, self.model, self.ses_bayt, self.oylar = cevap, cevap.model, None, set()
            yeni = await YanitView(self.cog, interaction.user, self.guild, self.soru, self.resimler, cevap, self.tek_parca).hazirla()
            parca = _parcala(cevap)
            if self.tek_parca and len(parca) == 1:
                await interaction.edit_original_response(content=parca[0], view=yeni)
                yeni.mesaj = interaction.message
                self.stop()
            else:
                for i, p in enumerate(parca):
                    s = await interaction.followup.send(p, view=yeni if i == len(parca) - 1 else discord.utils.MISSING, wait=True)
                    if i == len(parca) - 1:
                        yeni.mesaj = s
                yeni.tek_parca = False
                yeni._kalici_yaz()
                try:
                    await interaction.message.edit(view=None)
                except discord.HTTPException:
                    pass
                yanit_sil(interaction.message.id)
                self.stop()
        finally:
            self.mesgul = False


def _parcala(cevap):
    v = sys.modules["v20_ai"]
    return v.parcala(str(cevap))


# ======================================================================= td!model
def model_embed(uid, plan):
    mevcut = secili(uid, plan)
    e = discord.Embed(title="🤖 Dlax yapay zeka modelleri", color=0xFFCC00,
                      description=f"Planın: {PLAN_EMOJI[plan]} **{PLAN_AD[plan]}** • Seçili model: **{mevcut['ad']}**\n"
                                  "Model yükseldikçe yapay zeka daha **güçlü**, daha **uzun düşünen** ve daha **ayrıntılı** olur.\n"
                                  "Seçmek için aşağıdaki menüyü kullan ya da `td!model <ad>` yaz.")
    for p in (0, 1, 2, 3):
        satir = []
        for x in (y for y in MODELLER.values() if y["plan"] == p):
            kilit = "" if x["plan"] <= plan else "🔒 "
            oy = veri["oy"].get(x["ad"])
            oy_yazi = f" • 👍{oy[0]} 👎{oy[1]}" if oy and (oy[0] or oy[1]) else ""
            isaret = "✅ " if x["ad"] == mevcut["ad"] else ""
            satir.append(f"{kilit}{isaret}`{x['ad']}`\n　Güç `{bar(x['guc'])}` **{x['guc']}/10** • ⚡ Hız **{x['hiz']}/10**{oy_yazi}\n　_{x['aciklama']}_")
        e.add_field(name=f"{PLAN_EMOJI[p]} {PLAN_AD[p]} planı{' (hepsi + öncekiler)' if p else ''}", value="\n".join(satir), inline=False)
    e.set_footer(text="🔒 = daha yüksek plan gerekir • td!premium ile planlara bak")
    return e


class ModelView(discord.ui.View):
    def __init__(self, uid, plan):
        super().__init__(timeout=180)
        self.uid, self.plan = uid, plan
        s = discord.ui.Select(placeholder="Modelini seç...", options=[
            discord.SelectOption(label=x["ad"], value=x["ad"], default=(x["ad"] == secili(uid, plan)["ad"]),
                                 description=f"Güç {x['guc']}/10 • {x['aciklama']}"[:100], emoji=GORSEL[x["plan"]])
            for x in izinli(plan)][:25])
        s.callback = self.sec
        self.add_item(s)

    async def interaction_check(self, interaction):
        if interaction.user.id != self.uid:
            await interaction.response.send_message("❌ Bu menü sana ait, `td!model` yaz.", ephemeral=True)
            return False
        return True

    async def sec(self, interaction):
        ad = interaction.data["values"][0]
        veri["secim"][str(self.uid)] = ad
        isaretle()
        await interaction.response.edit_message(embed=model_embed(self.uid, self.plan), view=ModelView(self.uid, self.plan))
        await interaction.followup.send(f"✅ Model **{ad}** olarak seçildi. Artık yapay zeka bununla cevap verecek.", ephemeral=True)


class V46Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self._geri = None

    async def cog_load(self):
        self._geri = asyncio.create_task(self.geri_yukle())

    async def cog_unload(self):
        if self._geri:
            self._geri.cancel()

    async def geri_yukle(self):
        """Bot yeniden başlayınca son cevapların butonlarını yeniden bağlar."""
        try:
            await self.bot.wait_until_ready()
            await asyncio.sleep(5)                       # HizliAI (yapay zeka) yüklensin
            cog = self.bot.get_cog("HizliAI")
            if cog is None:
                print("v46: HizliAI bulunamadı, kalıcı butonlar geri yüklenemedi")
                return
            simdi = time.time()
            sayi = 0
            for mid, k in sorted(veri["yanit"].items(), key=lambda x: x[1].get("t", 0)):
                if simdi - k.get("t", 0) > KALICI_GUN * 86400:
                    yanit_sil(mid)
                    continue
                g = self.bot.get_guild(k["g"])
                if g is None:
                    continue
                try:
                    v = YanitView.kayittan(cog, g, mid, k)
                    self.bot.add_view(v, message_id=int(mid))
                    CANLI[mid] = v
                    sayi += 1
                except Exception as e:
                    print(f"v46 buton geri yükleme hatası ({mid}): {e!r}")
            while len(CANLI) > KALICI_MAX:
                yanit_sil(next(iter(CANLI)))
            print(f"v46: {sayi} yapay zeka cevap butonu geri yüklendi")
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"v46 geri yükleme hatası: {e!r}")

    @commands.Cog.listener()
    async def on_raw_message_delete(self, payload):
        if str(payload.message_id) in veri["yanit"]:
            yanit_sil(payload.message_id)

    @commands.hybrid_command(name="model", aliases=["modeller", "aimodel", "modelsec"], usage="[model adı]")
    async def model(self, ctx, *, ad: str = ""):
        """🤖 Dlax yapay zeka modelleri: güçlerine bak ve seç"""
        plan = await plan_al(self.bot, ctx.guild.id if ctx.guild else 0, ctx.author.id)
        ad = ad.strip().lower().replace(" ", "")
        if ad:
            adaylar = [x for x in MODELLER if x == ad or x.replace("dlax-", "") == ad or x.endswith(ad)]
            if len(adaylar) != 1:
                return await ctx.send("❌ Böyle bir model yok. Liste için `td!model`.")
            x = MODELLER[adaylar[0]]
            if x["plan"] > plan:
                return await ctx.send(f"🔒 **{x['ad']}** için **{PLAN_AD[x['plan']]}** planı gerekir. `td!premium`")
            veri["secim"][str(ctx.author.id)] = x["ad"]
            isaretle()
            return await ctx.send(f"✅ Model **{x['ad']}** seçildi (güç {x['guc']}/10).")
        await ctx.send(embed=model_embed(ctx.author.id, plan), view=ModelView(ctx.author.id, plan))


async def kur(bot, g):
    yukle()
    G["bot"] = bot
    sar()
    await bot.add_cog(V46Cog(bot))
    bot._v46_kayit = asyncio.create_task(kaydet_dongusu())
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🤖 Dlax Modelleri (v4.8)"] = [
            "`model` Modelleri ve güçlerini gör, seç  •  `model <ad>` doğrudan seç (plana göre: Ücretsiz 1, Pro 5, Max 10, Ultra 13 model)",
            "Her yapay zeka cevabının altında: 👍 👎 🔄 yeniden dene • 🔊 sesli söyle • model seç menüsü",
        ]
