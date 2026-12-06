"""Annunci, devlog, changelog, embed personalizzati e "fai parlare il bot". Moduli compilabili, niente codice."""
import discord
from discord import app_commands
from discord.ext import commands

from core import stile
from core.util import canale, ruolo, e_staff


def colore_da(testo: str, default=stile.ORO) -> int:
    try:
        return int(testo.strip().lstrip("#"), 16)
    except (ValueError, AttributeError):
        return default


class ModuloAnnuncio(discord.ui.Modal, title="📣 Nuovo annuncio"):
    titolo = discord.ui.TextInput(label="Titolo", max_length=200)
    testo = discord.ui.TextInput(label="Testo (markdown ok)", style=discord.TextStyle.paragraph, max_length=4000)
    immagine = discord.ui.TextInput(label="Link immagine (facoltativo)", required=False, max_length=400)
    colore = discord.ui.TextInput(label="Colore esadecimale (facoltativo)", required=False, max_length=7, placeholder="#DCA54C")

    def __init__(self, cog, ch, ping):
        super().__init__()
        self.cog, self.ch, self.ping = cog, ch, ping

    async def on_submit(self, inter: discord.Interaction):
        e = discord.Embed(title=str(self.titolo), description=str(self.testo), colour=colore_da(str(self.colore)))
        if str(self.immagine).startswith("http"):
            e.set_image(url=str(self.immagine))
        e.set_author(name="SAGRA · Annuncio", icon_url=inter.guild.icon.url if inter.guild.icon else None)
        e.set_footer(text=f"Pubblicato da {inter.user.display_name}")
        e.timestamp = stile.adesso()
        msg = await self.ch.send(content=self.ping.mention if self.ping else None, embed=e, allowed_mentions=discord.AllowedMentions(roles=True, everyone=False))
        if isinstance(self.ch, discord.TextChannel) and self.ch.is_news():
            try:
                await msg.publish()
            except discord.HTTPException:
                pass
        await inter.response.send_message(embed=stile.ok(f"Annuncio pubblicato: {msg.jump_url}"), ephemeral=True)


class ModuloDevlog(discord.ui.Modal, title="📔 Devlog di oggi"):
    fatto = discord.ui.TextInput(label="Cosa abbiamo fatto", style=discord.TextStyle.paragraph, max_length=1500,
                                 placeholder="- Tagliere con minigioco\n- Pozzo animato\n- ...")
    prossimo = discord.ui.TextInput(label="Cosa facciamo dopo", style=discord.TextStyle.paragraph, max_length=800, required=False)
    problemi = discord.ui.TextInput(label="Problemi / cose buffe successe", style=discord.TextStyle.paragraph, max_length=800, required=False)
    immagine = discord.ui.TextInput(label="Link screenshot/gif (facoltativo)", required=False, max_length=400)

    def __init__(self, cog, ch, ping, numero):
        super().__init__()
        self.cog, self.ch, self.ping, self.numero = cog, ch, ping, numero

    async def on_submit(self, inter: discord.Interaction):
        e = discord.Embed(title=f"📔 Devlog #{self.numero}", colour=stile.ARANCIO)
        e.add_field(name="✅ Fatto", value=str(self.fatto)[:1024], inline=False)
        if str(self.prossimo): e.add_field(name="🔜 Prossimi passi", value=str(self.prossimo)[:1024], inline=False)
        if str(self.problemi): e.add_field(name="🔥 Dalla cucina", value=str(self.problemi)[:1024], inline=False)
        if str(self.immagine).startswith("http"): e.set_image(url=str(self.immagine))
        e.set_author(name=inter.user.display_name, icon_url=inter.user.display_avatar.url)
        e.timestamp = stile.adesso()
        msg = await self.ch.send(content=self.ping.mention if self.ping else None, embed=e, allowed_mentions=discord.AllowedMentions(roles=True))
        await self.cog.bot.db.set(inter.guild_id, "devlog_numero", self.numero)
        await inter.response.send_message(embed=stile.ok(f"Devlog #{self.numero} pubblicato: {msg.jump_url}"), ephemeral=True)


class ModuloEmbed(discord.ui.Modal, title="🧩 Crea un embed"):
    titolo = discord.ui.TextInput(label="Titolo", required=False, max_length=256)
    testo = discord.ui.TextInput(label="Testo", style=discord.TextStyle.paragraph, max_length=4000)
    colore = discord.ui.TextInput(label="Colore (#esadecimale)", required=False, max_length=7)
    immagine = discord.ui.TextInput(label="Immagine grande (link)", required=False, max_length=400)
    piede = discord.ui.TextInput(label="Testo in fondo", required=False, max_length=200)

    def __init__(self, ch):
        super().__init__()
        self.ch = ch

    async def on_submit(self, inter: discord.Interaction):
        e = discord.Embed(title=str(self.titolo) or None, description=str(self.testo), colour=colore_da(str(self.colore)))
        if str(self.immagine).startswith("http"): e.set_image(url=str(self.immagine))
        if str(self.piede): e.set_footer(text=str(self.piede))
        await self.ch.send(embed=e)
        await inter.response.send_message(embed=stile.ok("Embed pubblicato."), ephemeral=True)


class Annunci(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def _staff(self, inter) -> bool:
        if await e_staff(self.bot, inter.user):
            return True
        await inter.response.send_message(embed=stile.errore("Solo lo staff."), ephemeral=True)
        return False

    @app_commands.command(name="annuncio", description="(staff) Pubblica un annuncio ufficiale")
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.guild_only()
    async def annuncio(self, inter: discord.Interaction, canale_dest: discord.TextChannel = None, tagga: bool = True):
        if not await self._staff(inter): return
        ch = canale_dest or await canale(self.bot, inter.guild, "annunci") or inter.channel
        ping = await ruolo(self.bot, inter.guild, "ping_annunci") if tagga else None
        await inter.response.send_modal(ModuloAnnuncio(self, ch, ping))

    @app_commands.command(name="devlog", description="(staff) Pubblica il diario di sviluppo")
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.guild_only()
    async def devlog(self, inter: discord.Interaction, tagga: bool = True):
        if not await self._staff(inter): return
        ch = await canale(self.bot, inter.guild, "devlog") or inter.channel
        n = (await self.bot.db.get(inter.guild_id, "devlog_numero", 0)) + 1
        ping = await ruolo(self.bot, inter.guild, "ping_devlog") if tagga else None
        await inter.response.send_modal(ModuloDevlog(self, ch, ping, n))

    @app_commands.command(name="changelog", description="(staff) Note di una nuova versione. Usa ; per andare a capo")
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.guild_only()
    async def changelog(self, inter: discord.Interaction, versione: str, aggiunto: str, sistemato: str = None, tolto: str = None):
        if not await self._staff(inter): return
        lista = lambda s: "\n".join(f"• {x.strip()}" for x in s.split(";") if x.strip())
        e = stile.embed(f"🆕 SAGRA {versione}", colore=stile.VERDE)
        e.add_field(name="✨ Novita'", value=lista(aggiunto)[:1024], inline=False)
        if sistemato: e.add_field(name="🔧 Sistemato", value=lista(sistemato)[:1024], inline=False)
        if tolto: e.add_field(name="🗑️ Tolto", value=lista(tolto)[:1024], inline=False)
        e.timestamp = stile.adesso()
        ch = await canale(self.bot, inter.guild, "annunci") or inter.channel
        await ch.send(embed=e)
        await inter.response.send_message(embed=stile.ok(f"Changelog pubblicato in {ch.mention}"), ephemeral=True)

    @app_commands.command(name="embed", description="(staff) Crea un embed personalizzato in questo canale")
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.guild_only()
    async def embed(self, inter: discord.Interaction, canale_dest: discord.TextChannel = None):
        if not await self._staff(inter): return
        await inter.response.send_modal(ModuloEmbed(canale_dest or inter.channel))

    @app_commands.command(name="di", description="(staff) Fai dire qualcosa al bot")
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.guild_only()
    async def di(self, inter: discord.Interaction, testo: str, canale_dest: discord.TextChannel = None, rispondi_a: str = None):
        if not await self._staff(inter): return
        ch = canale_dest or inter.channel
        ref = None
        if rispondi_a and rispondi_a.isdigit():
            try:
                ref = await ch.fetch_message(int(rispondi_a))
            except discord.HTTPException:
                pass
        await ch.send(testo.replace("\\n", "\n"), reference=ref, allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=True))
        await inter.response.send_message(embed=stile.ok("Detto!"), ephemeral=True)

    @app_commands.command(name="modifica", description="(staff) Modifica un messaggio scritto dal bot")
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.guild_only()
    async def modifica(self, inter: discord.Interaction, id_messaggio: str, nuovo_testo: str):
        if not await self._staff(inter): return
        try:
            m = await inter.channel.fetch_message(int(id_messaggio))
        except (ValueError, discord.HTTPException):
            return await inter.response.send_message(embed=stile.errore("Messaggio non trovato in questo canale."), ephemeral=True)
        if m.author.id != self.bot.user.id:
            return await inter.response.send_message(embed=stile.errore("Posso modificare solo i miei messaggi."), ephemeral=True)
        if m.embeds and not m.content:
            e = m.embeds[0]
            e.description = nuovo_testo.replace("\\n", "\n")
            await m.edit(embed=e)
        else:
            await m.edit(content=nuovo_testo.replace("\\n", "\n"))
        await inter.response.send_message(embed=stile.ok("Modificato."), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Annunci(bot))
