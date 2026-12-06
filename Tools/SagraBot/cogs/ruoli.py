"""Pannelli di ruoli coi bottoni: premi e prendi/togli il ruolo. Funzionano anche dopo un riavvio."""
import discord
from discord import app_commands
from discord.ext import commands

from core import stile


class Ruoli(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def pubblica_pannello(self, ch, titolo: str, descrizione: str, ruoli_ids: list[int]):
        v = discord.ui.View(timeout=None)
        for rid in ruoli_ids[:25]:
            r = ch.guild.get_role(rid)
            if r:
                v.add_item(discord.ui.Button(label=r.name[:80], style=discord.ButtonStyle.secondary, custom_id=f"sagra:ruolo:{rid}"))
        await ch.send(embed=stile.embed(titolo, descrizione), view=v)

    @commands.Cog.listener()
    async def on_interaction(self, inter: discord.Interaction):
        cid = (inter.data or {}).get("custom_id", "") if inter.type == discord.InteractionType.component else ""
        if not cid.startswith("sagra:ruolo:"):
            return
        r = inter.guild.get_role(int(cid.split(":")[2]))
        if r is None:
            return await inter.response.send_message(embed=stile.errore("Questo ruolo non esiste piu'."), ephemeral=True)
        try:
            if r in inter.user.roles:
                await inter.user.remove_roles(r, reason="Pannello ruoli")
                await inter.response.send_message(embed=stile.info(f"Tolto {r.mention}"), ephemeral=True)
            else:
                await inter.user.add_roles(r, reason="Pannello ruoli")
                await inter.response.send_message(embed=stile.ok(f"Preso {r.mention}"), ephemeral=True)
        except discord.Forbidden:
            await inter.response.send_message(embed=stile.errore("Non posso gestire quel ruolo (e' sopra il mio)."), ephemeral=True)

    @app_commands.command(name="pannello-ruoli", description="Crea un pannello con fino a 5 ruoli da prendere coi bottoni")
    @app_commands.default_permissions(manage_roles=True)
    @app_commands.guild_only()
    async def pannello(self, inter: discord.Interaction, titolo: str, ruolo1: discord.Role, ruolo2: discord.Role = None,
                       ruolo3: discord.Role = None, ruolo4: discord.Role = None, ruolo5: discord.Role = None,
                       descrizione: str = "Premi un bottone per prendere o togliere il ruolo."):
        ids = [r.id for r in (ruolo1, ruolo2, ruolo3, ruolo4, ruolo5) if r]
        alti = [r for r in (ruolo1, ruolo2, ruolo3, ruolo4, ruolo5) if r and r >= inter.guild.me.top_role]
        if alti:
            return await inter.response.send_message(embed=stile.errore("Questi ruoli sono sopra il mio: " + ", ".join(r.mention for r in alti)), ephemeral=True)
        await self.pubblica_pannello(inter.channel, titolo, descrizione, ids)
        await inter.response.send_message(embed=stile.ok("Pannello pubblicato."), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Ruoli(bot))
