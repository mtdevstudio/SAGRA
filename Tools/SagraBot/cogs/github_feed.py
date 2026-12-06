"""Commit e release da GitHub nel canale #git-commit (ogni 2 minuti). Serve GITHUB_TOKEN se il repo e' privato.
/github ultimi mostra gli ultimi commit a richiesta."""
import os

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands, tasks

from core import stile
from core.util import canale


class GitHubFeed(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.token = os.environ.get("GITHUB_TOKEN", "").strip()
        self.repo = os.environ.get("GITHUB_REPO", "mtdevstudio/sagra").strip()

    async def cog_load(self):
        if self.repo:
            self.controlla.start()

    async def cog_unload(self):
        self.controlla.cancel()

    async def api(self, percorso: str):
        h = {"Accept": "application/vnd.github+json", "User-Agent": "sagra-bot"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        async with aiohttp.ClientSession() as s:
            async with s.get(f"https://api.github.com/repos/{self.repo}/{percorso}", headers=h, timeout=aiohttp.ClientTimeout(total=20)) as r:
                if r.status != 200:
                    return None
                return await r.json()

    def embed_commit(self, c) -> discord.Embed:
        msg = c["commit"]["message"]
        titolo, _, corpo = msg.partition("\n")
        autore = c["commit"]["author"]["name"]
        e = discord.Embed(title=titolo[:250], url=c["html_url"], description=corpo.strip()[:500] or None, colour=0x2B3137)
        e.set_author(name=f"{autore} · {self.repo}", icon_url=(c.get("author") or {}).get("avatar_url"))
        e.set_footer(text=c["sha"][:7])
        return e

    @tasks.loop(minutes=2)
    async def controlla(self):
        commits = await self.api("commits?per_page=10")
        if not commits:
            return
        ultimo = await self.bot.db.stato("github_ultimo")
        nuovi = []
        for c in commits:
            if c["sha"] == ultimo:
                break
            nuovi.append(c)
        await self.bot.db.set_stato("github_ultimo", commits[0]["sha"])
        if ultimo is None or not nuovi:
            return   # prima volta: non spammo la storia passata
        for g in self.bot.guilds:
            ch = await canale(self.bot, g, "github")
            if ch is None:
                continue
            for c in reversed(nuovi[:8]):
                try:
                    await ch.send(embed=self.embed_commit(c))
                except discord.HTTPException:
                    pass
        # release
        rel = await self.api("releases?per_page=1")
        if rel:
            r = rel[0]
            if await self.bot.db.stato("github_release") != str(r["id"]):
                prima = await self.bot.db.stato("github_release")
                await self.bot.db.set_stato("github_release", str(r["id"]))
                if prima is not None:
                    for g in self.bot.guilds:
                        ch = await canale(self.bot, g, "github")
                        if ch:
                            await ch.send(embed=stile.embed(f"🚀 Release {r['tag_name']}: {r['name'] or ''}", (r.get("body") or "")[:1500], stile.VERDE, url=r["html_url"]))

    @controlla.before_loop
    async def prima(self):
        await self.bot.wait_until_ready()

    @app_commands.command(name="github", description="Ultimi commit del gioco")
    @app_commands.guild_only()
    async def github(self, inter: discord.Interaction, quanti: app_commands.Range[int, 1, 10] = 5):
        await inter.response.defer(ephemeral=True)
        commits = await self.api(f"commits?per_page={quanti}")
        if not commits:
            return await inter.followup.send(embed=stile.errore("Non riesco a leggere GitHub (repo privato? serve GITHUB_TOKEN nel .env)."), ephemeral=True)
        righe = [f"[`{c['sha'][:7]}`]({c['html_url']}) {c['commit']['message'].splitlines()[0][:70]} — *{c['commit']['author']['name']}*" for c in commits]
        await inter.followup.send(embed=stile.embed(f"🔀 Ultimi commit · {self.repo}", "\n".join(righe), 0x2B3137), ephemeral=True)


async def setup(bot):
    await bot.add_cog(GitHubFeed(bot))
