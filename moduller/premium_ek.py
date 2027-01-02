# Ek premium avantajları. main.py içinde exec ile yüklenir.
# kasa bonusu, sadakat ödülü, transfer indirimi, klan kapasitesi. Kademe: 0 yok, 1 Pro, 2 Max, 3 Ultra.
SADAKAT_DOSYA = "veri_sadakat.json"
try:
    with open(SADAKAT_DOSYA, encoding="utf-8") as _f:
        sadakat_veri = json.load(_f)
except FileNotFoundError:
    sadakat_veri = {}

PREMIUM_KASA = {1: {"coin": 500, "ai": 3}, 2: {"coin": 1200, "ai": 6, "ses": 3}, 3: {"coin": 2500, "ai": 10, "ses": 5, "paket": 1}}
TRANSFER_ORAN = {0: 0.05, 1: 0.04, 2: 0.02, 3: 0.0}
KLAN_EK_UYE = {0: 0, 1: 5, 2: 10, 3: 20}
AY_SN = 30 * 86400


def premium_kasa(uid):
    """td!kasa açan premium üyeye ek ödül verir; mesaj ya da None döner."""
    k = _bilet_kademe(uid)
    if not k:
        return None
    _bilet_ver(uid, PREMIUM_KASA[k])
    return f"💎 **Premium kasa bonusu:** {bilet_yazi(PREMIUM_KASA[k])}"


def transfer_orani(uid):
    return TRANSFER_ORAN[_bilet_kademe(uid)]


builtins.premium_kasa = premium_kasa
builtins.transfer_orani = transfer_orani
builtins.premium_kademe = _bilet_kademe
builtins.KLAN_EK_UYE = KLAN_EK_UYE


def _sadakat_yaz():
    with open(SADAKAT_DOSYA + ".tmp", "w", encoding="utf-8") as f:
        json.dump(sadakat_veri, f)
    os.replace(SADAKAT_DOSYA + ".tmp", SADAKAT_DOSYA)


def _sadakat_guncelle():
    """Premium kesintisiz sürdükçe başlangıç korunur; 3 günden uzun ara sıfırlar."""
    v20 = sys.modules.get("v20")
    if v20 is None:
        return
    z = time.time()
    for u, bitis in list(v20.veri["genel"].items()):
        if bitis != 0 and bitis <= z:
            continue
        k = sadakat_veri.get(u)
        if not k or z - k["gorulen"] > 3 * 86400:
            sadakat_veri[u] = {"bas": z, "gorulen": z, "alinan": 0}
        else:
            k["gorulen"] = z
    _sadakat_yaz()


async def _sadakat_dongusu():
    while not bot.is_closed():
        try:
            _sadakat_guncelle()
        except Exception as e:
            print(f"sadakat hatası: {e!r}")
        await asyncio.sleep(3600)


_sadakat_gorevi = None


@bot.listen("on_ready")
async def _sadakat_baslat():
    global _sadakat_gorevi
    if _sadakat_gorevi is None or _sadakat_gorevi.done():
        _sadakat_gorevi = asyncio.create_task(_sadakat_dongusu())


@bot.command(name="sadakat")
async def sadakat(ctx):
    """🔥 Kesintisiz premium için aylık sadakat ödülü"""
    uid = ctx.author.id
    if not _bilet_kademe(uid):
        return await ctx.send("🔥 Sadakat ödülü premium üyelere özel: `td!premiumsatinal`")
    _sadakat_guncelle()
    k = sadakat_veri.get(str(uid))
    if not k:
        return await ctx.send("Sayım yeni başladı, biraz sonra tekrar dene.")
    ay = int((time.time() - k["bas"]) // AY_SN)
    if ay <= k["alinan"]:
        kalan = int(k["bas"] + (k["alinan"] + 1) * AY_SN)
        return await ctx.send(f"🔥 Kesintisiz **{ay} ay**. Sıradaki ödül: <t:{kalan}:R>")
    k["alinan"] += 1
    _sadakat_yaz()                     # önce kaydet: iki kez alınmasın
    n = min(k["alinan"], 6)
    odul = {"coin": 3000 * n, "ai": 10 * n, "paket": n}
    _bilet_ver(uid, odul)
    await ctx.send(f"🔥 **{k['alinan']}. ay sadakat ödülün:** {bilet_yazi(odul)}")
