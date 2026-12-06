"""
SAGRA BOT - il bot del server Discord di SAGRA (MTDEVSTUDIO)

Avvio:  python bot.py      (legge il token da .env o dalle variabili d'ambiente)
Guida completa (creazione bot, permessi, hosting gratis): README.md
"""
import asyncio
import logging
import os
import sys
import time
import traceback

import discord
from discord import app_commands
from discord.ext import commands

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from core.db import Database
from core import stile

MODULI = [
    "cogs.config",
    "cogs.setup_server",
    "cogs.moderazione",
    "cogs.automod",
    "cogs.log_eventi",
    "cogs.benvenuto",
    "cogs.ruoli",
    "cogs.ticket",
    "cogs.suggerimenti",
    "cogs.giveaway",
    "cogs.sondaggi",
    "cogs.playtest",
    "cogs.squadre",
    "cogs.starboard",
    "cogs.livelli",
    "cogs.economia",
    "cogs.cucina",
    "cogs.annunci",
    "cogs.utilita",
    "cogs.divertimento",
    "cogs.tag",
    "cogs.statistiche",
    "cogs.github_feed",
    "cogs.steam",
    "cogs.aiuto",
]

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("sagra")


class SagraBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True            # benvenuto, contatore, ruoli  (da attivare nel Developer Portal)
        intents.message_content = True    # automod, livelli, tag        (da attivare nel Developer Portal)
        intents.voice_states = True
        super().__init__(command_prefix=commands.when_mentioned_or("!sagra "), intents=intents,
                         help_command=None, allowed_mentions=discord.AllowedMentions(everyone=False, roles=True, users=True))
        self.db = Database(os.environ.get("DB_PATH", "data/sagra.db"))
        self.avvio = time.time()
        self.guild_dev = int(os.environ["GUILD_ID"]) if os.environ.get("GUILD_ID", "").strip().isdigit() else None

    async def setup_hook(self):
        await self.db.apri()
        for m in MODULI:
            try:
                await self.load_extension(m)
            except Exception:
                log.error("Modulo %s non caricato:\n%s", m, traceback.format_exc())
        self.tree.on_error = self.errore_comando
        # sincronizza i comandi: sul server SAGRA subito, altrimenti globali (Discord ci mette fino a 1 ora)
        if self.guild_dev:
            g = discord.Object(id=self.guild_dev)
            self.tree.copy_global_to(guild=g)
            n = await self.tree.sync(guild=g)
            log.info("Comandi sincronizzati sul server %s: %d", self.guild_dev, len(n))
        else:
            n = await self.tree.sync()
            log.info("Comandi globali sincronizzati: %d", len(n))
        await avvia_keepalive()

    async def on_ready(self):
        log.info("Online come %s (%s) su %d server", self.user, self.user.id, len(self.guilds))
        await self.change_presence(activity=discord.Game("alla SAGRA 🍲 /aiuto"))

    async def errore_comando(self, inter: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.CommandOnCooldown):
            msg = f"Calma! Riprova tra **{stile.formatta_durata(int(error.retry_after) + 1)}**."
        elif isinstance(error, app_commands.MissingPermissions):
            msg = "Non hai i permessi per questo comando."
        elif isinstance(error, app_commands.BotMissingPermissions):
            msg = "Mi mancano dei permessi per farlo: " + ", ".join(error.missing_permissions)
        elif isinstance(error, app_commands.CheckFailure):
            msg = str(error) or "Non puoi usare questo comando."
        else:
            orig = getattr(error, "original", error)
            if isinstance(orig, discord.Forbidden):
                msg = "Discord non mi lascia farlo: controlla che il mio ruolo sia sopra gli altri e che abbia i permessi."
            else:
                log.error("Errore nel comando %s:\n%s", inter.command.qualified_name if inter.command else "?",
                          "".join(traceback.format_exception(type(orig), orig, orig.__traceback__)))
                msg = "Qualcosa e' andato storto (il calderone ha preso fuoco). Riprova o avvisa lo staff."
        try:
            if inter.response.is_done():
                await inter.followup.send(embed=stile.errore(msg), ephemeral=True)
            else:
                await inter.response.send_message(embed=stile.errore(msg), ephemeral=True)
        except discord.HTTPException:
            pass

    async def close(self):
        await self.db.chiudi()
        await super().close()


async def avvia_keepalive():
    """Alcuni hosting gratuiti vogliono una porta web aperta: se c'e' PORT, rispondo 'ok'."""
    porta = os.environ.get("PORT", "").strip()
    if not porta.isdigit():
        return
    from aiohttp import web

    async def ok(_):
        return web.Response(text="SAGRA bot: ok")
    app = web.Application()
    app.router.add_get("/", ok)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(porta)).start()
    log.info("Keepalive web sulla porta %s", porta)


def main():
    token = os.environ.get("DISCORD_TOKEN", "").strip()
    if not token:
        print("Manca DISCORD_TOKEN: copia .env.example in .env e incolla il token (vedi README.md).")
        sys.exit(1)
    bot = SagraBot()
    bot.run(token, log_handler=None)


if __name__ == "__main__":
    main()
