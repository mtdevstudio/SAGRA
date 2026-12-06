"""/config: si sceglie quale canale fa cosa e quali ruoli servono. Tutto salvato per server."""
import discord
from discord import app_commands
from discord.ext import commands

from core import stile
from core.util import CANALI, RUOLI, solo_staff


class Config(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    gruppo = app_commands.Group(name="config", description="Impostazioni del bot per questo server (staff)",
                                default_permissions=discord.Permissions(manage_guild=True), guild_only=True)

    @gruppo.command(name="canale", description="Scegli il canale per una funzione (vuoto = togli)")
    @app_commands.describe(funzione="A cosa serve", canale="Il canale (lascia vuoto per togliere)")
    @app_commands.choices(funzione=[app_commands.Choice(name=f"{k} - {v}"[:100], value=k) for k, v in CANALI.items()])
    @solo_staff()
    async def canale(self, inter: discord.Interaction, funzione: app_commands.Choice[str],
                     canale: discord.abc.GuildChannel = None):
        if canale is None:
            await self.bot.db.togli(inter.guild_id, f"canale_{funzione.value}")
            return await inter.response.send_message(embed=stile.ok(f"Canale **{funzione.value}** tolto."), ephemeral=True)
        await self.bot.db.set(inter.guild_id, f"canale_{funzione.value}", canale.id)
        await inter.response.send_message(embed=stile.ok(f"**{funzione.value}** → {canale.mention}"), ephemeral=True)

    @gruppo.command(name="ruolo", description="Scegli il ruolo per una funzione (vuoto = togli)")
    @app_commands.choices(funzione=[app_commands.Choice(name=f"{k} - {v}"[:100], value=k) for k, v in RUOLI.items()])
    @solo_staff()
    async def ruolo(self, inter: discord.Interaction, funzione: app_commands.Choice[str], ruolo: discord.Role = None):
        if ruolo is None:
            await self.bot.db.togli(inter.guild_id, f"ruolo_{funzione.value}")
            return await inter.response.send_message(embed=stile.ok(f"Ruolo **{funzione.value}** tolto."), ephemeral=True)
        await self.bot.db.set(inter.guild_id, f"ruolo_{funzione.value}", ruolo.id)
        await inter.response.send_message(embed=stile.ok(f"**{funzione.value}** → {ruolo.mention}"), ephemeral=True)

    @gruppo.command(name="mostra", description="Mostra tutte le impostazioni del server")
    @solo_staff()
    async def mostra(self, inter: discord.Interaction):
        cfg = await self.bot.db.tutta_config(inter.guild_id)
        g = inter.guild
        righe_c = []
        for k in CANALI:
            v = cfg.get(f"canale_{k}")
            ch = g.get_channel(int(v)) if v else None
            righe_c.append(f"`{k}` → {ch.mention if ch else '—'}")
        righe_r = []
        for k in RUOLI:
            v = cfg.get(f"ruolo_{k}")
            r = g.get_role(int(v)) if v else None
            righe_r.append(f"`{k}` → {r.mention if r else '—'}")
        altro = [f"`{k}` = `{str(v)[:60]}`" for k, v in cfg.items() if not k.startswith(("canale_", "ruolo_"))]
        e = stile.embed("⚙️ Impostazioni di SAGRA BOT")
        e.add_field(name="Canali", value="\n".join(righe_c)[:1024], inline=False)
        e.add_field(name="Ruoli", value="\n".join(righe_r)[:1024], inline=False)
        if altro:
            e.add_field(name="Altro", value="\n".join(altro)[:1024], inline=False)
        await inter.response.send_message(embed=e, ephemeral=True)

    @gruppo.command(name="imposta", description="Imposta un valore avanzato (es. xp_moltiplicatore 2)")
    @solo_staff()
    async def imposta(self, inter: discord.Interaction, chiave: str, valore: str):
        v = valore
        if valore.lower() in ("si", "sì", "on", "true", "vero"):
            v = True
        elif valore.lower() in ("no", "off", "false", "falso"):
            v = False
        else:
            try:
                v = float(valore) if "." in valore else int(valore)
            except ValueError:
                pass
        await self.bot.db.set(inter.guild_id, chiave, v)
        await inter.response.send_message(embed=stile.ok(f"`{chiave}` = `{v}`"), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Config(bot))
