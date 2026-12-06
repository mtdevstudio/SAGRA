"""Contatore dei membri nel nome di un canale vocale (si aggiorna ogni 10 minuti: limite di Discord)."""
import discord
from discord.ext import commands, tasks

from core.util import canale


class Statistiche(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def cog_load(self):
        self.aggiorna.start()

    async def cog_unload(self):
        self.aggiorna.cancel()

    @tasks.loop(minutes=10)
    async def aggiorna(self):
        for g in self.bot.guilds:
            ch = await canale(self.bot, g, "contatore")
            if ch is None:
                continue
            umani = sum(1 for m in g.members if not m.bot)
            formato = await self.bot.db.get(g.id, "contatore_formato", "👥 Paesani: {n}")
            nome = formato.replace("{n}", str(umani))
            if ch.name != nome:
                try:
                    await ch.edit(name=nome, reason="Contatore membri")
                except discord.HTTPException:
                    pass

    @aggiorna.before_loop
    async def prima(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(Statistiche(bot))
