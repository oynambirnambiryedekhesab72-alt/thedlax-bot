# -*- coding: utf-8 -*-
"""
THEDLAX BOT v42 - Global aylık sezon

Her ay başında (TSİ 00:00) TÜM sunucularda ortak olarak herkesin ALTINI (cüzdan + banka) ve SEVİYESİ (global XP) sıfırlanır.
Sezon biterken sonuçlara göre ödüller hesaplanır, yeni sezonun başlangıç altını olarak yatırılır ve herkese DM ile bildirilir:
- Katılım ödülü, seviye başına ödül
- Seviye sıralaması (ilk 3 / 4-10 / 11-50) ve servet sıralaması (ilk 3 / 4-10) ödülleri, ilk 3'e PREMIUM Pro günü
- Sezon içinde kazanılan benzersiz başarımlar (başarım başına altın)
İlk 3'e sezon rozeti verilir. Sıfırlamadan önce tüm bakiye/XP'lerin yedeği `sezon_yedek_<ay>.json` olarak kaydedilir.
Kalıcı kalanlar: PREMIUM, rozetler, başarımlar, eşyalar. Bot sahibi: `td!gsezonayar`.
"""
import os
import sys
import json
import time
import asyncio
import datetime

import discord
from discord.ext import commands

G = {}
DOSYA = "veri_v42.json"
DURUM = {"kirli": False}
TR = datetime.timezone(datetime.timedelta(hours=3))
veri = {"acik": True, "sezon": None, "baslangic": 0, "gecmis": {}, "rozet": {}, "son_sonuc": {}, "bekleyen": []}

# ---- ödül ayarları (istediğin gibi değiştir) ----
KATILIM_MIN_XP = 100              # katılımcı sayılmak için en az XP (ya da 1.000 🪙 servet ya da 1 başarım)
KATILIM_ALTIN = 2_000
SEVIYE_BASINA = 100               # final seviyesi x 100 altın
SEVIYE_MIN_XP = 500               # seviye sıralaması ödülü için en az XP
SEVIYE_ODUL = {1: (100_000, 7), 2: (60_000, 5), 3: (40_000, 3)}       # sıra: (altın, PREMIUM Pro günü)
SEVIYE_4_10, SEVIYE_11_50 = 15_000, 5_000
SERVET_MIN = 10_000               # servet sıralaması ödülü için en az (cüzdan + banka)
SERVET_ODUL = {1: 50_000, 2: 30_000, 3: 20_000}
SERVET_4_10 = 10_000
BASARIM_ALTIN, BASARIM_MAX = 2_000, 20    # sezonda kazanılan her benzersiz başarım için (en fazla 20)
DM_ARA = 2.0                      # DM'ler arası bekleme (Discord hız sınırı)
MADALYA = ["🥇", "🥈", "🥉"]


def yukle():
    try:
        with open(DOSYA, "r", encoding="utf-8") as f:
            v = json.load(f)
        for k in veri:
            if k not in v:
                continue
            sayi = isinstance(v[k], (int, float)) and isinstance(veri[k], (int, float))
            if k == "sezon" or sayi or isinstance(v[k], type(veri[k])):
                veri[k] = v[k]
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        print(f"v42 verisi okunamadı: {e!r}")


def kaydet():
    try:
        gecici = DOSYA + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, DOSYA)
        DURUM["kirli"] = False
    except OSError as e:
        print(f"v42 verisi kaydedilemedi: {e!r}")


async def kaydet_dongusu():
    while True:
        await asyncio.sleep(30)
        if DURUM["kirli"]:
            kaydet()


def modul(ad):
    return sys.modules.get(ad)


def para(n):
    return f"{int(n):,}".replace(",", ".")


def ay_anahtar():
    return datetime.datetime.now(TR).strftime("%Y-%m")


def sonraki_ay():
    s = datetime.datetime.now(TR)
    yil, ay = (s.year + 1, 1) if s.month == 12 else (s.year, s.month + 1)
    return datetime.datetime(yil, ay, 1, tzinfo=TR).timestamp()


def kara_listede(uid):
    m = modul("v29")
    return bool(m and str(uid) in m.veri.get("kara_kullanici", {}))


def servet_tablosu():
    """{uid: cüzdan + banka}"""
    v15, v18 = modul("v15"), modul("v18")
    servet = {}
    for u, e in v15.eko_tum().items():
        servet[u] = servet.get(u, 0) + int(e.get("bakiye", 0))
    if v18 is not None:
        v18.banka_gecis()
        for u, b in v18.veri["banka"].get("global", {}).items():
            servet[u] = servet.get(u, 0) + int(b.get("para", 0))
    return servet


def hesapla():
    """(sonuç, seviye_sira, servet_sira): sezon sonu ödüllerini HESAPLAR, hiçbir şeyi değiştirmez."""
    v15, v25 = modul("v15"), modul("v25")
    xp = v15.xp_tum()
    servet = servet_tablosu()
    bas = {}
    if v25 is not None:
        for kul in v25.veri.get("basarim", {}).values():
            for u, b in kul.items():
                for bid, ts in b.items():
                    if ts >= veri["baslangic"]:
                        bas.setdefault(u, set()).add(bid)
    kat = ({u for u, x in xp.items() if x[0] >= KATILIM_MIN_XP} | {u for u, s in servet.items() if s >= 1000} | set(bas))
    kat = {u for u in kat if not kara_listede(u)}
    seviye_sira = sorted(((u, xp[u][0]) for u in kat if u in xp and xp[u][0] >= SEVIYE_MIN_XP), key=lambda x: -x[1])
    servet_sira = sorted(((u, servet[u]) for u in kat if servet.get(u, 0) >= SERVET_MIN), key=lambda x: -x[1])
    sonuc = {}
    for u in kat:
        x = xp.get(u, [0, 0])[0]
        lvl = v15.seviye_hesapla(x)[0]
        r = {"seviye": lvl, "xp": int(x), "servet": int(servet.get(u, 0)), "v_sira": None, "s_sira": None,
             "basarim": len(bas.get(u, ())), "altin": 0, "gun": 0, "kalem": []}

        def ekle(ad, altin, gun=0):
            r["kalem"].append([ad, altin])
            r["altin"] += altin
            r["gun"] += gun
        ekle("Katılım", KATILIM_ALTIN)
        if lvl:
            ekle(f"Seviye {lvl}", lvl * SEVIYE_BASINA)
        if r["basarim"]:
            ekle(f"{r['basarim']} başarım", min(r["basarim"], BASARIM_MAX) * BASARIM_ALTIN)
        sonuc[u] = r
    for i, (u, _) in enumerate(seviye_sira, 1):
        r = sonuc[u]
        r["v_sira"] = i
        if i in SEVIYE_ODUL:
            altin, gun = SEVIYE_ODUL[i]
            r["kalem"].append([f"Seviye sıralaması #{i}", altin])
            r["altin"] += altin
            if gun:
                r["kalem"].append([f"PREMIUM Pro +{gun} gün", 0])
                r["gun"] += gun
        elif i <= 10:
            r["kalem"].append([f"Seviye sıralaması #{i}", SEVIYE_4_10])
            r["altin"] += SEVIYE_4_10
        elif i <= 50:
            r["kalem"].append([f"Seviye sıralaması #{i}", SEVIYE_11_50])
            r["altin"] += SEVIYE_11_50
    for i, (u, _) in enumerate(servet_sira, 1):
        r = sonuc[u]
        r["s_sira"] = i
        altin = SERVET_ODUL.get(i, SERVET_4_10 if i <= 10 else 0)
        if altin:
            r["kalem"].append([f"Servet sıralaması #{i}", altin])
            r["altin"] += altin
    return sonuc, seviye_sira, servet_sira


def premium_gun_ver(uid, gun):
    """Aktif PREMIUM'u uzatır; yoksa Pro verir. Süresiz üyeliğe dokunmaz. (verildi_mi)"""
    m20 = modul("v20")
    if m20 is None:
        return False
    u, simdi = str(uid), time.time()
    mevcut = m20.veri["genel"].get(u)
    aktif = mevcut is not None and (mevcut == 0 or mevcut > simdi)
    if aktif and mevcut == 0:
        return False
    m20.veri["genel"][u] = (mevcut if aktif else simdi) + gun * 86400
    if not aktif:
        m20.veri["gk"][u] = 1
    m20.isaretle20()
    return True


def yedekle(eski):
    v15 = modul("v15")
    v18 = modul("v18")
    yedek = {"sezon": eski, "zaman": int(time.time()),
             "xp": {u: list(x) for u, x in v15.xp_tum().items()},
             "bakiye": {u: int(e.get("bakiye", 0)) for u, e in v15.eko_tum().items()},
             "banka": ({u: int(b.get("para", 0)) for u, b in v18.veri["banka"].get("global", {}).items()} if v18 else {})}
    dosya = f"sezon_yedek_{eski}.json"
    with open(dosya, "w", encoding="utf-8") as f:
        json.dump(yedek, f, ensure_ascii=False)
    return dosya


def sezon_uygula(yeni_anahtar):
    """Hesapla → yedekle → sonuçları kaydet → SIFIRLA → ödülleri yatır. Hiç await yok: bölünemez. (dosya | None)"""
    v15, v18 = modul("v15"), modul("v18")
    eski = veri["sezon"] or yeni_anahtar
    sonuc, seviye_sira, servet_sira = hesapla()
    try:
        dosya = yedekle(eski)
    except OSError as e:
        print(f"v42 yedek yazılamadı, sezon bitirilmedi: {e!r}")
        return None
    simdi = int(time.time())
    # kalıcı kayıtlar
    for i, (u, _) in enumerate(seviye_sira[:3]):
        veri["rozet"].setdefault(u, []).append(f"{eski} • {MADALYA[i]} Seviye")
    for i, (u, _) in enumerate(servet_sira[:3]):
        veri["rozet"].setdefault(u, []).append(f"{eski} • {MADALYA[i]} Servet")
    veri["gecmis"][eski] = {"seviye": [[u, v15.seviye_hesapla(x)[0], x] for u, x in seviye_sira[:10]],
                            "servet": [[u, s] for u, s in servet_sira[:10]], "katilimci": len(sonuc),
                            "toplam_altin": sum(r["altin"] for r in sonuc.values()), "zaman": simdi}
    for k in sorted(veri["gecmis"])[:-12]:
        veri["gecmis"].pop(k, None)
    # SIFIRLA
    for x in v15.xp_tum().values():
        x[0], x[1] = 0, 0
    for e in v15.eko_tum().values():
        e["bakiye"] = 0
    if v18 is not None:
        for b in v18.veri["banka"].get("global", {}).values():
            b["para"], b["son"] = 0, time.time()
    # ödülleri yatır
    for u, r in sonuc.items():
        v15.eko(0, int(u))["bakiye"] += r["altin"]
        if r["gun"] and not premium_gun_ver(u, r["gun"]):
            r["gun"] = 0
            r["kalem"] = [k for k in r["kalem"] if not k[0].startswith("PREMIUM")]
    veri["son_sonuc"] = sonuc
    veri["bekleyen"] = [{"uid": u, "ay": eski, "r": r} for u, r in sonuc.items()]
    veri["sezon"], veri["baslangic"] = yeni_anahtar, time.time()
    kaydet()
    for modul_adi, f in (("v15", "veri_kaydet"), ("v18", "kaydet"), ("v20", "kaydet")):
        m = modul(modul_adi)
        if m is not None and hasattr(m, f):
            try:
                getattr(m, f)()
            except Exception as e:
                print(f"v42: {modul_adi} kaydedilemedi: {e!r}")
    return dosya


def dm_embed(item):
    r, ay = item["r"], item["ay"]
    e = discord.Embed(title=f"🏆 Sezon {ay} bitti!", color=0xF1C40F)
    satir = [f"📊 Seviye **{r['seviye']}** ({para(r['xp'])} XP)" + (f" • sıran **#{r['v_sira']}**" if r.get("v_sira") else ""),
             f"💰 Servet **{para(r['servet'])} 🪙**" + (f" • sıran **#{r['s_sira']}**" if r.get("s_sira") else ""),
             f"🏅 Bu sezon **{r['basarim']}** başarım kazandın"]
    e.description = "\n".join(satir)
    odul = "\n".join(f"• {ad}: **+{para(a)} 🪙**" if a else f"• {ad}" for ad, a in r["kalem"])
    e.add_field(name="🎁 Ödüllerin", value=odul[:1000] or "—", inline=False)
    e.add_field(name="Toplam", value=f"**{para(r['altin'])} 🪙**" + (f" + 💎 {r['gun']} gün PREMIUM" if r.get("gun") else ""), inline=False)
    e.set_footer(text="Yeni sezon başladı: altının ve seviyen sıfırlandı, ödül altınların cüzdanında. • td!gsezon")
    return e


async def dm_bosalt(bot):
    """Bekleyen sezon DM'lerini yavaş yavaş gönderir (bot yeniden başlarsa kaldığı yerden devam eder)."""
    if G.get("dm_calisiyor"):
        return
    G["dm_calisiyor"] = True
    try:
        kapali = set(getattr(modul("v151"), "veri", {}).get("dm_kapali", [])) if modul("v151") else set()
        while veri["bekleyen"]:
            item = veri["bekleyen"].pop(0)
            DURUM["kirli"] = True
            if int(item["uid"]) in kapali:
                continue
            try:
                if modul("v53") and modul("v53").kapali(int(item["uid"]), dm_embed(item)):      # td!bildirim ile kapatılmış
                    continue
            except Exception:
                pass
            try:
                kisi = bot.get_user(int(item["uid"])) or await bot.fetch_user(int(item["uid"]))
                await kisi.send(embed=dm_embed(item))
            except (discord.Forbidden, discord.NotFound, discord.HTTPException):
                pass
            await asyncio.sleep(DM_ARA)
    finally:
        G["dm_calisiyor"] = False
        kaydet()


async def roller_temizle(bot):
    """Sıfırlanan seviyeye göre sunuculardaki seviye rollerini kaldırır (yavaş, hız sınırına takılmaz)."""
    v15 = modul("v15")
    for g in list(getattr(bot, "guilds", [])):
        try:
            roller = v15.sa(g.id)["seviye"]["roller"]
            if not roller or not g.me.guild_permissions.manage_roles:
                continue
            rol_idler = set(roller.values())
            for uye in list(g.members):
                if not uye.bot and any(r.id in rol_idler for r in uye.roles):
                    await v15.seviye_rolleri(g, uye, v15.seviye_hesapla(v15.xp_kayit(g.id, uye.id)[0])[0])
                    await asyncio.sleep(0.4)
        except Exception as e:
            print(f"v42 rol temizleme hatası ({g.id}): {e!r}")


async def sezon_bitir(bot, anahtar):
    async with G["kilit"]:
        dosya = sezon_uygula(anahtar)
    if dosya is None:
        return False
    asyncio.ensure_future(roller_temizle(bot))
    asyncio.ensure_future(dm_bosalt(bot))
    s = modul("v29")
    if s is not None:
        g = veri["gecmis"].get(sorted(veri["gecmis"])[-1], {})
        await s.sahibe_dm(bot, discord.Embed(
            title="🏆 Sezon bitti, sıfırlama yapıldı", color=0xF1C40F,
            description=f"Katılımcı: **{g.get('katilimci', 0)}** • Dağıtılan ödül: **{para(g.get('toplam_altin', 0))} 🪙**\n"
                        f"Yedek dosyası: `{dosya}`\nDM'ler arka planda gönderiliyor."))
    return True


async def sezon_kontrol(bot):
    anahtar = ay_anahtar()
    if veri["sezon"] is None:
        veri["sezon"], veri["baslangic"] = anahtar, time.time()
        kaydet()
        return
    if veri["acik"] and anahtar != veri["sezon"]:
        await sezon_bitir(bot, anahtar)


async def sezon_dongusu(bot):
    await bot.wait_until_ready()
    asyncio.ensure_future(dm_bosalt(bot))
    while True:
        try:
            await sezon_kontrol(bot)
        except Exception as e:
            print(f"v42 sezon hatası: {e!r}")
        await asyncio.sleep(300)


def isim(bot, uid):
    k = bot.get_user(int(uid))
    return discord.utils.escape_markdown(k.name) if k else f"Kullanıcı {str(uid)[-4:]}"


class V42Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="gsezon", aliases=["globalsezon", "sezonglobal"])
    async def gsezon(self, ctx):
        """🏆 Global sezon: kalan süre, seviye ve servet sıralaması, ödüller, kumbara"""
        v15 = modul("v15")
        bitis = int(sonraki_ay())
        ay = veri["sezon"] or ay_anahtar()
        sira = v15.siralama_global()
        servet = [x for x in sorted(servet_tablosu().items(), key=lambda x: -x[1]) if x[1] > 0]
        uid = str(ctx.author.id)
        xp = v15.xp_kayit(ctx.guild.id if ctx.guild else 0, ctx.author.id)[0]
        para_ben = dict(servet).get(uid, 0)
        x_sira = next((i for i, (u, _) in enumerate(sira, 1) if u == uid), None) if xp else None
        p_sira = next((i for i, (u, _) in enumerate(servet, 1) if u == uid), None)
        gecen = min(1.0, max(0.0, 1 - (bitis - time.time()) / (31 * 86400)))
        cubuk = "🟨" * int(gecen * 12) + "⬛" * (12 - int(gecen * 12))
        sim = (MADALYA + [""] * 10)

        def yeni(baslik, aciklama=None):
            e = discord.Embed(title=baslik, description=aciklama, color=0xF1C40F)
            e.set_footer(text="DlaxBot • td!gsezon • td!sezonlarim")
            return e

        genel = yeni(f"🏆 DlaxBot Global Sezon • {ay}",
                     f"{cubuk}\n⏳ Bitiş: <t:{bitis}:R> (ayın 1'i 00:00 TSİ)")
        genel.add_field(name="⭐ Seviyen", value=f"**{v15.seviye_hesapla(xp)[0]}**\n{para(xp)} XP")
        genel.add_field(name="💰 Servetin", value=f"**{para(para_ben)} 🪙**\ncüzdan + banka")
        genel.add_field(name="🏅 Sıran", value=f"XP: **{'#' + str(x_sira) if x_sira else '-'}**\nServet: **{'#' + str(p_sira) if p_sira else '-'}**")
        genel.add_field(name="ℹ️ Sezon bitince", inline=False,
                        value="Altın (cüzdan+banka) ve seviye **sıfırlanır**. PREMIUM, rozet ve başarımlar kalır.")
        genel.set_thumbnail(url=ctx.author.display_avatar.url)

        sir = yeni("📊 Sezon sıralaması")
        sir.add_field(name="⭐ Seviye", value="\n".join(
            f"{sim[i - 1] or f'**{i}.**'} {isim(self.bot, u)} • Sv. {v15.seviye_hesapla(x[0])[0]}"
            for i, (u, x) in enumerate([y for y in sira if y[1][0] > 0][:10], 1)) or "Henüz kimse yok")
        sir.add_field(name="💰 Servet", value="\n".join(
            f"{sim[i - 1] or f'**{i}.**'} {isim(self.bot, u)} • {para(m)} 🪙"
            for i, (u, m) in enumerate(servet[:10], 1)) or "Henüz kimse yok")

        odul = yeni("🎁 Sezon ödülleri",
                    f"Katılım **{para(KATILIM_ALTIN)} 🪙** • seviye başına **{SEVIYE_BASINA} 🪙** • başarım başına **{para(BASARIM_ALTIN)} 🪙**")
        odul.add_field(name="⭐ Seviye ilk 3", value="\n".join(
            f"{MADALYA[i - 1]} {para(SEVIYE_ODUL[i][0])} 🪙 + {SEVIYE_ODUL[i][1]} gün PREMIUM" for i in (1, 2, 3)))
        odul.add_field(name="💰 Servet ilk 3", value="\n".join(
            f"{MADALYA[i - 1]} {para(SERVET_ODUL[i])} 🪙" for i in (1, 2, 3)))

        v = SezonView(ctx.author.id, {"genel": genel, "siralama": sir, "odul": odul})
        await ctx.send(embed=genel, view=v, allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="sezonlarim", aliases=["rozetlerim"])
    async def sezonlarim(self, ctx):
        """🏅 Son sezon sonucun ve rozetlerin"""
        u = str(ctx.author.id)
        r = veri["son_sonuc"].get(u)
        e = discord.Embed(title="🏅 Sezon geçmişim", color=0xF1C40F)
        if r:
            e.add_field(name="Son sezon", inline=False,
                        value=f"Seviye **{r['seviye']}** • Servet **{para(r['servet'])} 🪙** • Başarım **{r['basarim']}**\n"
                              f"Ödül: **{para(r['altin'])} 🪙**" + (f" + {r['gun']} gün PREMIUM" if r.get("gun") else ""))
        else:
            e.add_field(name="Son sezon", value="Katılımın kayıtlı değil.", inline=False)
        e.add_field(name="🎖️ Rozetler", value="\n".join(veri["rozet"].get(u, [])[-10:]) or "Henüz rozetin yok. İlk 3'e gir!", inline=False)
        await ctx.send(embed=e)

    @commands.command(name="gsezonayar", usage="[ac | kapat | onizleme | bitir evet]")
    @commands.is_owner()
    async def gsezonayar(self, ctx, islem: str = "", onay: str = ""):
        """⚙️ (Bot sahibi) Global sezon: durum, aç/kapat, ödül önizleme, zorla bitir"""
        islem = islem.lower()
        if islem in ("ac", "aç"):
            veri["acik"] = True
            kaydet()
        elif islem == "kapat":
            veri["acik"] = False
            kaydet()
        elif islem in ("onizleme", "önizleme"):
            sonuc, sv, sr = hesapla()
            satir = [f"Katılımcı: **{len(sonuc)}** • Dağıtılacak toplam: **{para(sum(r['altin'] for r in sonuc.values()))} 🪙**"]
            for i, (u, x) in enumerate(sv[:3], 1):
                satir.append(f"{MADALYA[i - 1]} Seviye: **{isim(self.bot, u)}** ({para(x)} XP) → {para(sonuc[u]['altin'])} 🪙" + (f" + {sonuc[u]['gun']} gün PREMIUM" if sonuc[u]["gun"] else ""))
            for i, (u, s) in enumerate(sr[:3], 1):
                satir.append(f"{MADALYA[i - 1]} Servet: **{isim(self.bot, u)}** ({para(s)} 🪙)")
            return await ctx.send("🔎 **Sezon önizleme** (hiçbir şey değişmedi)\n" + "\n".join(satir), allowed_mentions=discord.AllowedMentions.none())
        elif islem == "bitir":
            if onay.lower() != "evet":
                return await ctx.send("⚠️ Bu işlem **herkesin altınını ve seviyesini sıfırlar**. Önizleme: `td!gsezonayar onizleme`\nOnaylıyorsan: `td!gsezonayar bitir evet`")
            await ctx.send("⏳ Sezon bitiriliyor...")
            ok = await sezon_bitir(ctx.bot, ay_anahtar())
            return await ctx.send("✅ Sezon bitti, sıfırlama yapıldı. DM'ler arka planda gidiyor." if ok else "❌ Yedek yazılamadığı için sezon bitirilmedi (konsola bak).")
        await ctx.send(f"⚙️ Global sezon: **{'açık' if veri['acik'] else 'kapalı'}** • Mevcut: **{veri['sezon']}** • Bitiş: <t:{int(sonraki_ay())}:R>\n"
                       f"Bekleyen DM: **{len(veri['bekleyen'])}**\n`ac` • `kapat` • `onizleme` • `bitir evet`")


async def kur(bot, g):
    G["g"] = g
    G["kilit"] = asyncio.Lock()
    yukle()
    await bot.add_cog(V42Cog(bot))
    bot._v42_kayit = asyncio.create_task(kaydet_dongusu())
    bot._v42_sezon = asyncio.create_task(sezon_dongusu(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["🏆 Global Sezon (v4.2)"] = [
            "`gsezon` Global sezon: kalan süre, seviye/servet sıralaması, ödüller (her ay altın ve seviye sıfırlanır)",
            "`sezonlarim` Son sezon sonucun ve rozetlerin  •  ödüller sezon bitince DM ile gelir",
            "`gsezonayar [ac|kapat|onizleme|bitir evet]` Sezonu yönet (bot sahibi)",
        ]
