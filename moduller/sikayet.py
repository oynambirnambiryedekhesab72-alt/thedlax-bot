# DM menüsü: "Şikayet kutusu" + "Normal sohbet". Şikayet sahibe gider, sahip "Cevapla" ile yanıtlar.
# main.py içinde exec ile yüklenir.
_menu_son = {}
_sikayet_son = {}


class SahipCevapModal(discord.ui.Modal, title="Cevap yaz"):
    cevap = discord.ui.TextInput(label="Mesajın", style=discord.TextStyle.paragraph, max_length=1500)

    def __init__(self, uid):
        super().__init__()
        self.uid = uid

    async def on_submit(self, interaction):
        await interaction.response.defer()
        try:
            kisi = await bot.fetch_user(self.uid)
            await kisi.send(f"📬 **Şikayetine cevap:**\n{self.cevap}", view=DmMenu(),
                            allowed_mentions=discord.AllowedMentions.none())
        except discord.HTTPException:
            return await interaction.followup.send("❌ Gönderilemedi: kişinin DM'i kapalı olabilir.")
        await interaction.followup.send(f"✅ <@{self.uid}> kişisine gönderildi:\n> {self.cevap}",
                                        allowed_mentions=discord.AllowedMentions.none())


class CevaplaButonu(discord.ui.DynamicItem[discord.ui.Button], template=r"sikayet:cevap:(?P<uid>\d+)"):
    def __init__(self, uid):
        self.uid = uid
        super().__init__(discord.ui.Button(label="Cevapla", emoji="✉️", custom_id=f"sikayet:cevap:{uid}",
                                           style=discord.ButtonStyle.primary))

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(int(match["uid"]))

    async def callback(self, interaction):
        if not await bot.is_owner(interaction.user):
            return await interaction.response.send_message("Bu buton sana ait değil.", ephemeral=True)
        await interaction.response.send_modal(SahipCevapModal(self.uid))


class GenelSikayetModal(discord.ui.Modal, title="Şikayet kutusu"):
    yazi = discord.ui.TextInput(label="Şikayetin ya da sorunun", style=discord.TextStyle.paragraph, max_length=1500,
                                placeholder="Örn: td!gunluk komutu çalışmıyor")

    async def on_submit(self, interaction):
        kisi = interaction.user
        if time.time() - _sikayet_son.get(kisi.id, 0) < 60:
            return await interaction.response.send_message("⏳ Bir dakika sonra tekrar gönderebilirsin.")
        _sikayet_son[kisi.id] = time.time()
        await interaction.response.defer()
        view = discord.ui.View(timeout=None)
        view.add_item(CevaplaButonu(kisi.id))
        sahip = (await bot.application_info()).owner
        await sahip.send(f"{'⭐ **ÖNCELİKLİ** ' if _bilet_kademe(kisi.id) else ''}📮 **Yeni şikayet** — {discord.utils.escape_markdown(str(kisi))} (<@{kisi.id}>)\n{self.yazi}",
                         view=view, allowed_mentions=discord.AllowedMentions.none())
        await interaction.followup.send("📨 Şikayetin iletildi. Cevap gelince buradan yazacağım.")


class DmMenu(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Şikayet kutusu", emoji="📮", custom_id="dm:sikayet", style=discord.ButtonStyle.primary)
    async def sikayet(self, interaction, button):
        await interaction.response.send_modal(GenelSikayetModal())

    @discord.ui.button(label="Normal sohbet", emoji="💬", custom_id="dm:sohbet", style=discord.ButtonStyle.secondary)
    async def sohbet(self, interaction, button):
        _menu_son[interaction.user.id] = time.time()
        await interaction.response.send_message("💬 Tamam, yazabilirsin.")


@bot.listen("on_message")
async def _dm_menu(mesaj):
    if mesaj.guild is not None or mesaj.author.bot or await bot.is_owner(mesaj.author):
        return
    y = mesaj.content.lower().strip()
    if y.startswith("td!") or re.match(r"premium\s*i", y):      # komutlar ve premium iadesi kendi akışında
        return
    if time.time() - _menu_son.get(mesaj.author.id, 0) > 3600:  # menü saatte bir kez
        _menu_son[mesaj.author.id] = time.time()
        await mesaj.channel.send("Nasıl yardımcı olayım?", view=DmMenu())


@bot.listen("on_ready")
async def _dm_menu_butonlari():
    bot.add_view(DmMenu())
    bot.add_dynamic_items(CevaplaButonu)
