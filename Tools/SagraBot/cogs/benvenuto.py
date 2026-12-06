"""Benvenuto con card illustrata, addio, ruolo automatico e verifica col bottone (anti-raid)."""
import discord
from discord import app_commands
from discord.ext import commands

from core import stile, immagini
from core.util import canale, ruolo, log

MSG_DEFAULT = "Ehi {utente}, benvenuto alla **SAGRA**! 🎪 Leggi le regole, verificati e scegli le notifiche. Buon appetito!"
ADDIO_DEFAULT = "**{nome}** ha lasciato la sagra... chi pulisce la sua bancarella? 🥲"


def riempi(testo: str, m: discord.Member) -> str:
    return (testo.replace("{utente}", m.mention).replace("{nome}", m.display_name)
            .replace("{server}", m.guild.name).replace("{numero}", str(m.guild.member_count)))


class Benvenuto(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def card(self, m: discord.Member) -> discord.File:
        try:
            dati = await m.display_avatar.replace(size=256, format="png").read()
        except discord.HTTPException:
            dati = b""
        buf = immagini.card_benvenuto(dati, m.display_name, m.guild.member_count)
        return discord.File(buf, filename="benvenuto.png")

    @commands.Cog.listener()
    async def on_member_join(self, m: discord.Member):
        if m.bot:
            return
        r = await ruolo(self.bot, m.guild, "autorole")
        if r:
            try:
                await m.add_roles(r, reason="Ruolo automatico")
            except discord.HTTPException:
                pass
        ch = await canale(self.bot, m.guild, "benvenuto")
        if ch is None or not await self.bot.db.get(m.guild.id, "benvenuto_attivo", True):
            return
        testo = riempi(await self.bot.db.get(m.guild.id, "benvenuto_messaggio", MSG_DEFAULT), m)
        try:
            await ch.send(content=testo, file=await self.card(m))
        except discord.HTTPException:
            pass

    @commands.Cog.listener()
    async def on_member_remove(self, m: discord.Member):
        if m.bot:
            return
        ch = await canale(self.bot, m.guild, "benvenuto")
        if ch is None or not await self.bot.db.get(m.guild.id, "addio_attivo", True):
            return
        try:
            await ch.send(embed=stile.embed(None, riempi(await self.bot.db.get(m.guild.id, "addio_messaggio", ADDIO_DEFAULT), m), stile.GRIGIO))
        except discord.HTTPException:
            pass

    # ---------------------------------------------------------------- verifica
    async def pubblica_verifica(self, ch: discord.TextChannel):
        v = discord.ui.View(timeout=None)
        v.add_item(discord.ui.Button(label="Entra in piazza!", emoji="✅", style=discord.ButtonStyle.success, custom_id="sagra:verifica"))
        e = stile.embed("✅ Verifica", "Premi il bottone per confermare che hai letto le regole ed entrare nella sagra.\n"
                        "*(serve a tenere lontani i bot e gli spammer)*")
        await ch.send(embed=e, view=v)

    @commands.Cog.listener()
    async def on_interaction(self, inter: discord.Interaction):
        if inter.type != discord.InteractionType.component or (inter.data or {}).get("custom_id") != "sagra:verifica":
            return
        r = await ruolo(self.bot, inter.guild, "verificato")
        if r is None:
            return await inter.response.send_message(embed=stile.errore("Lo staff non ha ancora scelto il ruolo dei verificati (/config ruolo)."), ephemeral=True)
        if r in inter.user.roles:
            return await inter.response.send_message(embed=stile.info("Sei gia' dentro la sagra! 🍲"), ephemeral=True)
        try:
            await inter.user.add_roles(r, reason="Verifica")
        except discord.Forbidden:
            return await inter.response.send_message(embed=stile.errore("Non riesco a darti il ruolo: avvisa lo staff."), ephemeral=True)
        await inter.response.send_message(embed=stile.ok("Benvenuto in piazza! Ora vedi tutti i canali 🎪"), ephemeral=True)
        await log(self.bot, inter.guild, stile.embed("✅ Verificato", inter.user.mention, stile.VERDE))

    # ---------------------------------------------------------------- comandi
    gruppo = app_commands.Group(name="benvenuto", description="Messaggi di benvenuto e addio (staff)",
                                default_permissions=discord.Permissions(manage_guild=True), guild_only=True)

    @gruppo.command(name="messaggio", description="Testo di benvenuto. Usa {utente} {nome} {server} {numero}")
    async def messaggio(self, inter: discord.Interaction, testo: str):
        await self.bot.db.set(inter.guild_id, "benvenuto_messaggio", testo)
        await inter.response.send_message(embed=stile.ok("Messaggio di benvenuto salvato.\nAnteprima: " + riempi(testo, inter.user)), ephemeral=True)

    @gruppo.command(name="addio", description="Testo di addio. Usa {nome} {server}")
    async def addio(self, inter: discord.Interaction, testo: str):
        await self.bot.db.set(inter.guild_id, "addio_messaggio", testo)
        await inter.response.send_message(embed=stile.ok("Messaggio di addio salvato."), ephemeral=True)

    @gruppo.command(name="attiva", description="Accendi o spegni benvenuto e addio")
    async def attiva(self, inter: discord.Interaction, benvenuto: bool, addio: bool):
        await self.bot.db.set(inter.guild_id, "benvenuto_attivo", benvenuto)
        await self.bot.db.set(inter.guild_id, "addio_attivo", addio)
        await inter.response.send_message(embed=stile.ok(f"Benvenuto: {'on' if benvenuto else 'off'} · Addio: {'on' if addio else 'off'}"), ephemeral=True)

    @gruppo.command(name="prova", description="Guarda come appare il benvenuto")
    async def prova(self, inter: discord.Interaction):
        await inter.response.defer(ephemeral=True)
        testo = riempi(await self.bot.db.get(inter.guild_id, "benvenuto_messaggio", MSG_DEFAULT), inter.user)
        await inter.followup.send(content=testo, file=await self.card(inter.user), ephemeral=True)

    @gruppo.command(name="verifica", description="Pubblica il pannello di verifica in questo canale")
    async def verifica(self, inter: discord.Interaction):
        await self.pubblica_verifica(inter.channel)
        await inter.response.send_message(embed=stile.ok("Pannello di verifica pubblicato."), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Benvenuto(bot))
