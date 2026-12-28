# -*- coding: utf-8 -*-
"""THEDLAX BOT - td!rehber: ekonomi ve XP nasil kasilir (sayfali, menulu)."""
import discord
from discord.ext import commands

RENK = 0xFFCC00
SAYFALAR = {
    "ana": ("📖 Rehber — Nereden başlamalı?",
            "Aşağıdaki menüden bir konu seç.\n\n"
            "**Hızlı başlangıç (ilk 10 dakika):**\n"
            "1️⃣ `td!gunluk` — her gün bedava coin\n"
            "2️⃣ `td!meslekal` ile meslek seç, sonra `td!calis`\n"
            "3️⃣ `td!balik` ve `td!maden` ile ek gelir\n"
            "4️⃣ Paranı `td!yatir` ile bankada tut (soygundan korur)\n"
            "5️⃣ Sohbet et, seslide takıl: XP kendiliğinden gelir"),
    "ekonomi": ("🪙 Dlax Coin nasıl kasılır?",
                "**Her gün:** `td!gunluk`, `td!haftalik`, premiumsan `td!premiumgunluk`\n"
                "**İş:** `td!meslekal` → `td!calis` ve `td!mesai`\n"
                "**Doğa:** `td!balik`, `td!maden` — `td!gelistir` ile olta/kazmayı geliştir, kazancın artar\n"
                "**Görev/başarım:** `td!gorev`, `td!gorevler`, `td!basarim`\n"
                "**Etkinlik:** `td!boss`, `td!kesif`, `td!lig`, `td!sezon`\n"
                "**Davet:** `td!referans` ile arkadaşını getir, ikiniz de kazanın\n"
                "**Kart paketi:** `td!kartpaketi` — 1500 coin, içinden coin ve kart çıkar"),
    "yatirim": ("📈 Parayı büyütmek",
                "**Banka:** `td!yatir`, `td!bankacek` — bankadaki para güvende\n"
                "**Borsa:** `td!borsa` — ucuzken al, pahalıyken sat\n"
                "**Çiftlik:** `td!ciftlik` — pasif gelir\n"
                "**Emlak & Şirket:** `td!emlak`, `td!sirket` — düzenli kazanç\n"
                "**Kredi:** `td!kredi` — başlangıç sermayesi, geri ödemeyi unutma\n"
                "**Klan:** `td!klan` — birlikte kazanın\n"
                "**Pazar:** `td!mezat`, `td!craft`, `td!dukkan`, `td!market`"),
    "risk": ("🎲 Riskli yollar",
             "`td!kumar`, `td!slot`, `td!loto`, `td!duello`, `td!soygun`\n\n"
             "⚠️ Kaybedebilirsin! Önce parayı bankaya koy, sadece kaybetmeyi göze aldığını oyna.\n"
             "💡 Düzenli kazancın varken riskli oyunlara küçük miktarla gir."),
    "xp": ("⭐ XP ve seviye nasıl kasılır?",
           "**Mesaj:** her mesaja 15–25 XP, ama aynı kişiden 45 saniyede bir sayılır — spam işe yaramaz\n"
           "**Sesli kanal:** dakikada 4 XP (bir oturumda en çok 180 dakika)\n"
           "**Seviye global:** hangi sunucuda kazanırsan kazan tek seviye\n"
           "**Takip:** `td!seviye`, `td!rank`, `td!siralama`, `td!top`, `td!liderlik`\n"
           "**İpucu:** günlük görevler (`td!gorev`) ve premium günlük bonus ek XP verir."),
    "premium": ("💎 Premium",
                "`td!premium` ile avantajları gör. Kademeler: Pro, Max, Ultra.\n"
                "Günlük bonus: `td!premiumgunluk` • Resim çizme: `td!ciz <tarif>`"),
}
SECENEKLER = [("ana", "🏠 Başlangıç"), ("ekonomi", "🪙 Coin kasma"), ("yatirim", "📈 Yatırım"),
              ("risk", "🎲 Riskli yollar"), ("xp", "⭐ XP / Seviye"), ("premium", "💎 Premium")]


def embed_yap(anahtar):
    b, m = SAYFALAR[anahtar]
    e = discord.Embed(title=b, description=m, color=RENK)
    e.set_footer(text="Tüm komutlar için td!yardim")
    return e


class RehberSecim(discord.ui.Select):
    def __init__(self):
        super().__init__(placeholder="Konu seç...", options=[discord.SelectOption(label=ad, value=k) for k, ad in SECENEKLER])

    async def callback(self, it):
        await it.response.edit_message(embed=embed_yap(self.values[0]), view=self.view)


class RehberView(discord.ui.View):
    def __init__(self, sahip):
        super().__init__(timeout=300)
        self.sahip = sahip
        self.add_item(RehberSecim())

    async def interaction_check(self, it):
        if it.user.id != self.sahip:
            await it.response.send_message("Bu rehberi sen açmadın, `td!rehber` yaz.", ephemeral=True)
            return False
        return True


class RehberCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="rehber", aliases=["rehberim", "nasilkasilir"])
    async def rehber(self, ctx):
        """Ekonomi ve XP nasıl kasılır rehberi"""
        await ctx.send("•DAHADA MI ÇOK İSTİYORSUN🤑🤑 `td!rehber`", embed=embed_yap("ana"), view=RehberView(ctx.author.id))


async def kur(bot, g):
    await bot.add_cog(RehberCog(bot))
    ek = g.get("EK_KATEGORILER")
    if ek is not None:
        ek["📖 Rehber"] = ["`rehber` ekonomi ve XP nasıl kasılır, adım adım anlatır"]
