# 30 otomasyon. main.py içinde exec ile yüklenir (bot, discord, asyncio, json, os, time, sys, datetime hazır).
# Hepsi kapalı gelir. td!oto -> liste, td!oto <no> -> aç/kapat (yalnızca bot sahibi).
import glob
import shutil
import zipfile
import tempfile
import builtins

OTO_DOSYA = "veri_oto.json"
try:
    with open(OTO_DOSYA, encoding="utf-8") as _f:
        oto_veri = json.load(_f)
except FileNotFoundError:
    oto_veri = {"ayar": {}, "son": {}}

OTO_AD = {
    1: "Günlük rapor (DM)", 2: "Disk %85 uyarısı (DM)", 3: "Günlük veri yedeği (DM)", 4: "Bekleyen iade hatırlatma (DM)",
    5: "Yeni sunucuya eklenince haber (DM)", 6: "Sunucudan atılınca haber (DM)", 7: "Yüksek gecikme uyarısı (DM)",
    8: "Haftalık popüler komutlar (DM)", 9: "Dolaşımdaki coin raporu (DM)", 10: "Premium bitiş raporu (DM)",
    11: "Kumbara %50 ve %90 haberi (DM)", 12: "Bozuk veri dosyası uyarısı (DM)",
    13: "Karşılama mesajı", 14: "Ayrılma mesajı", 15: "Yeni üyeye DM rehber", 16: "Her 100 üyede kutlama",
    17: "Davet linki silme", 18: "Büyük harf uyarısı", 19: "Toplu etiket silme", 20: "Tekrar spam silme",
    21: "sa → as cevabı", 22: "Resimlere 👍👎", 23: "Boost teşekkürü", 24: "Yeni alt başlığa katıl",
    25: "Yeni kanal bildirimi", 26: "Silinen kanal bildirimi", 27: "Ban bildirimi",
    28: "Günaydın (09:00)", 29: "İyi geceler (00:00)", 30: "Cuma indirimi duyurusu (12:00)",
}
_TR = datetime.timezone(datetime.timedelta(hours=3))
_son_mesaj = {}


def _oto_yaz():
    with open(OTO_DOSYA + ".tmp", "w", encoding="utf-8") as f:
        json.dump(oto_veri, f)
    os.replace(OTO_DOSYA + ".tmp", OTO_DOSYA)


def _kanal_id(no, guild_id=0):
    return oto_veri["ayar"].get(str(guild_id), {}).get(str(no))


async def _gonder(no, guild, yazi):
    """Sunucu otomasyonu açıksa ayarlanan kanala yazar."""
    k = guild and _kanal_id(no, guild.id)
    kanal = k and guild.get_channel_or_thread(k)
    if kanal:
        try:
            await kanal.send(yazi, allowed_mentions=discord.AllowedMentions(everyone=False, roles=False))
        except discord.HTTPException:
            pass


async def _sahibe(yazi, **k):
    sahip = (await bot.application_info()).owner
    await sahip.send(yazi[:1900], allowed_mentions=discord.AllowedMentions.none(), **k)


def _veri_dosyalari():
    return sorted(set(glob.glob("*veri*.json")))


async def _oto_is(no, an):
    """Zamanlı sahip otomasyonları. (anahtar, mesaj) mantığıyla her dönemde bir kez çalışır."""
    gun, saat = an.strftime("%Y-%m-%d"), an.strftime("%Y-%m-%d %H")
    anahtar = {1: gun, 2: gun, 3: gun, 4: gun + str(an.hour // 12), 7: saat, 8: an.strftime("%G-%V"), 9: gun, 10: gun, 11: saat, 12: gun}[no]
    if oto_veri["son"].get(str(no)) == anahtar:
        return
    v15, v20 = sys.modules.get("v15"), sys.modules.get("v20")
    yazi = None
    if no == 1:
        yazi = f"📋 {len(bot.guilds)} sunucu, {sum(g.member_count or 0 for g in bot.guilds)} üye, {len(bot.commands)} komut."
    elif no == 2:
        t = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(".") for f in fs if not os.path.islink(os.path.join(d, f)))
        if t > 0.85 * 512 * 1024 * 1024:
            yazi = f"💾 Disk dolmak üzere: {t // 1048576} / 512 MB"
    elif no == 3:
        with tempfile.TemporaryDirectory() as dizin:
            yol = os.path.join(dizin, f"yedek_{gun}.zip")
            with zipfile.ZipFile(yol, "w", zipfile.ZIP_DEFLATED) as z:
                for d in _veri_dosyalari():
                    z.write(d)
            await _sahibe("💾 Günlük veri yedeği", file=discord.File(yol))
    elif no == 4 and globals().get("iade_talep"):
        yazi = f"📮 Bekleyen {len(iade_talep)} premium iade talebi var."
    elif no == 7 and bot.latency > 1.5:
        yazi = f"🐢 Gecikme yüksek: {bot.latency * 1000:.0f} ms"
    elif no == 8:
        en = sorted(komut_sayac.items(), key=lambda x: -x[1])[:10]
        yazi = "📊 Popüler komutlar: " + ", ".join(f"{a} ({n})" for a, n in en)
    elif no == 9 and v15:
        yazi = f"🪙 Cüzdanlardaki toplam coin: {sum(v['bakiye'] for v in v15.eko_tum().values())}"
    elif no == 10 and v20:
        z = time.time()
        aktif = [b for b in v20.veri["genel"].values() if b == 0 or b > z]
        yazi = f"💎 {len(aktif)} premium üye, {sum(1 for b in aktif if b and b - z < 86400)} tanesi 24 saat içinde bitiyor."
    elif no == 11:
        oran = kumbara.get("miktar", 0) / KUMBARA_HEDEF
        esik = 90 if oran >= 0.9 else 50 if oran >= 0.5 else 0
        isaret = f"{kumbara.get('ay')}-{esik}"
        if esik and oto_veri["son"].get("kumbara") != isaret:
            oto_veri["son"]["kumbara"] = isaret
            yazi = f"🐷 Kumbara %{esik} doldu!"
    elif no == 12:
        bozuk = []
        for d in _veri_dosyalari():
            try:
                with open(d, encoding="utf-8") as f:
                    json.load(f)
            except ValueError:
                bozuk.append(d)
        if bozuk:
            yazi = "⚠️ Bozuk veri dosyası: " + ", ".join(bozuk)
    if yazi:
        await _sahibe(yazi)
    oto_veri["son"][str(no)] = anahtar
    _oto_yaz()


async def _oto_saatli(no, an):
    saat, metin = {28: (9, "☀️ Günaydın! Günlük ödülünü unutma: `td!gunluk`"), 29: (0, "🌙 İyi geceler!"),
                   30: (12, "📉 Bugün Cuma: mağazada indirim var! `td!dukkan`")}[no]
    if an.hour != saat or (no == 30 and an.weekday() != 4):
        return
    for g in bot.guilds:
        anahtar, gun = f"{no}:{g.id}", an.strftime("%Y-%m-%d")
        if _kanal_id(no, g.id) and oto_veri["son"].get(anahtar) != gun:
            oto_veri["son"][anahtar] = gun
            _oto_yaz()
            await _gonder(no, g, metin)


async def _oto_dongusu():
    while not bot.is_closed():
        an = datetime.datetime.now(_TR)
        for no in (1, 2, 3, 4, 7, 8, 9, 10, 11, 12):
            if _kanal_id(no):
                try:
                    await _oto_is(no, an)
                except Exception as e:
                    print(f"oto {no} hatası: {e!r}")
        for no in (28, 29, 30):
            try:
                await _oto_saatli(no, an)
            except Exception as e:
                print(f"oto {no} hatası: {e!r}")
        await asyncio.sleep(60)


_oto_gorevi = None


@bot.listen("on_ready")
async def _oto_baslat():
    global _oto_gorevi
    if _oto_gorevi is None or _oto_gorevi.done():
        _oto_gorevi = asyncio.create_task(_oto_dongusu())


@bot.listen("on_guild_join")
async def _oto5(g):
    if _kanal_id(5):
        await _sahibe(f"➕ Yeni sunucu: {g.name} ({g.member_count} üye)")


@bot.listen("on_guild_remove")
async def _oto6(g):
    if _kanal_id(6):
        await _sahibe(f"➖ Sunucudan çıkarıldım: {g.name}")


@bot.listen("on_member_join")
async def _oto_katildi(u):
    g = u.guild
    await _gonder(13, g, f"👋 Hoş geldin {u.mention}!")
    if _kanal_id(15, g.id) and not u.bot:
        try:
            await u.send(f"👋 **{g.name}** sunucusuna hoş geldin! Başlamak için: `td!rehber`")
        except discord.HTTPException:
            pass
    if g.member_count and g.member_count % 100 == 0:
        await _gonder(16, g, f"🎉 **{g.member_count}** üye olduk!")


@bot.listen("on_member_remove")
async def _oto14(u):
    await _gonder(14, u.guild, f"🚪 **{discord.utils.escape_markdown(u.display_name)}** ayrıldı.")


@bot.listen("on_message")
async def _oto_mesaj(m):
    g = m.guild
    if g is None or m.author.bot or not oto_veri["ayar"].get(str(g.id)):
        return
    acik = lambda no: _kanal_id(no, g.id) is not None
    yetkili = getattr(m.author, "guild_permissions", None) and m.author.guild_permissions.manage_messages
    y = m.content.strip()
    neden = None
    if not yetkili:
        if acik(17) and ("discord.gg/" in y.lower() or "discord.com/invite/" in y.lower()):
            neden = "davet linki yasak"
        elif acik(19) and len(m.mentions) >= 5:
            neden = "toplu etiket yasak"
        elif acik(20) and y:
            anahtar = (g.id, m.author.id)
            onceki, n = _son_mesaj.get(anahtar, ("", 0))
            _son_mesaj[anahtar] = (y, n + 1 if y == onceki else 1)
            if y == onceki and n + 1 >= 3:
                neden = "aynı mesajı tekrarlama"
    try:
        if neden:
            await m.delete()
            await m.channel.send(f"⚠️ {m.author.mention}, {neden}.", delete_after=6)
            return
        harf = [c for c in y if c.isalpha()]
        if acik(18) and not yetkili and len(harf) >= 12 and sum(c.isupper() for c in harf) > 0.8 * len(harf):
            await m.channel.send(f"🔠 {m.author.mention}, bağırmadan yazalım 🙂", delete_after=6)
        if acik(21) and y.lower() in ("sa", "s.a", "selamün aleyküm"):
            await m.reply("as 👋", mention_author=False)
        if acik(22) and any((a.content_type or "").startswith("image/") for a in m.attachments):
            await m.add_reaction("👍")
            await m.add_reaction("👎")
    except discord.HTTPException:
        pass


@bot.listen("on_member_update")
async def _oto23(once, sonra):
    if once.premium_since is None and sonra.premium_since is not None:
        await _gonder(23, sonra.guild, f"💜 {sonra.mention} sunucuyu boostladı, teşekkürler!")


@bot.listen("on_thread_create")
async def _oto24(t):
    if _kanal_id(24, t.guild.id):
        try:
            await t.join()
        except discord.HTTPException:
            pass


@bot.listen("on_guild_channel_create")
async def _oto25(k):
    await _gonder(25, k.guild, f"🆕 Yeni kanal: **{k.name}**")


@bot.listen("on_guild_channel_delete")
async def _oto26(k):
    await _gonder(26, k.guild, f"🗑️ Kanal silindi: **{k.name}**")


@bot.listen("on_member_ban")
async def _oto27(g, u):
    await _gonder(27, g, f"🔨 **{discord.utils.escape_markdown(str(u))}** yasaklandı.")


@bot.command(name="oto", hidden=True)
@commands.guild_only()
@commands.is_owner()
async def oto(ctx, no: int = 0):
    """⚙️ (Bot sahibi) 30 otomasyonu listele, aç, kapat"""
    if no not in OTO_AD:
        satir = [f"{'🟢' if _kanal_id(n, 0 if n <= 12 else ctx.guild.id) is not None else '⚪'} `{n}` {ad}" for n, ad in OTO_AD.items()]
        return await ctx.send("⚙️ **Otomasyonlar** — aç/kapat: `td!oto <no>` (13+ bu kanala ve sunucuya ayarlanır)\n" + "\n".join(satir))
    anahtar = "0" if no <= 12 else str(ctx.guild.id)
    ayar = oto_veri["ayar"].setdefault(anahtar, {})
    if str(no) in ayar:
        ayar.pop(str(no))
        durum = "kapatıldı"
    else:
        ayar[str(no)] = ctx.channel.id
        durum = "açıldı"
    _oto_yaz()
    await ctx.send(f"⚙️ **{OTO_AD[no]}** {durum}.")
