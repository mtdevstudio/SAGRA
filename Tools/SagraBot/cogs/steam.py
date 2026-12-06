"""STEAM: /steam gioco <nome o id> (prezzo, recensioni, link) e news automatiche del vostro gioco
quando avrete la pagina (STEAM_APP_ID nel .env o /config imposta steam_app_id <id>). API pubbliche, niente chiavi."""
import os
import re

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands, tasks

from core import stile
from core.util import canale

STEAM_BLU = 0x1B2838
RE_TAG = re.compile(r"<[^>]+>|\[[^\]]+\]")   # toglie html e [bbcode] dalle news


class Steam(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.app_env = os.environ.get("STEAM_APP_ID", "").strip()

    async def cog_load(self):
        self.news.start()

    async def cog_unload(self):
        self.news.cancel()

    async def get(self, url: str, **params):
        async with aiohttp.ClientSession() as s:
            async with s.get(url, params=params, headers={"User-Agent": "sagra-bot"}, timeout=aiohttp.ClientTimeout(total=20)) as r:
                if r.status != 200:
                    return None
                return await r.json(content_type=None)

    async def cerca_id(self, testo: str) -> str | None:
        if testo.isdigit():
            return testo
        m = re.search(r"/app/(\d+)", testo)
        if m:
            return m.group(1)
        dati = await self.get("https://store.steampowered.com/api/storesearch/", term=testo, l="italian", cc="IT")
        if dati and dati.get("items"):
            return str(dati["items"][0]["id"])
        return None

    gruppo = app_commands.Group(name="steam", description="Giochi e news da Steam")

    @gruppo.command(name="gioco", description="Info su un gioco Steam (nome, ID o link)")
    async def gioco(self, inter: discord.Interaction, cerca: str):
        await inter.response.defer()
        app = await self.cerca_id(cerca)
        if not app:
            return await inter.followup.send(embed=stile.errore("Gioco non trovato."))
        dati = await self.get("https://store.steampowered.com/api/appdetails", appids=app, l="italian", cc="IT")
        info = (dati or {}).get(app, {})
        if not info.get("success"):
            return await inter.followup.send(embed=stile.errore("Steam non mi da' informazioni su questo gioco."))
        d = info["data"]
        rec = await self.get(f"https://store.steampowered.com/appreviews/{app}", json=1, language="all", purchase_type="all")
        e = discord.Embed(title=d["name"], url=f"https://store.steampowered.com/app/{app}", description=re.sub("<[^>]+>", "", d.get("short_description", ""))[:400], colour=STEAM_BLU)
        if d.get("header_image"): e.set_image(url=d["header_image"])
        prezzo = "Gratis" if d.get("is_free") else (d.get("price_overview") or {}).get("final_formatted", "—")
        sconto = (d.get("price_overview") or {}).get("discount_percent", 0)
        e.add_field(name="Prezzo", value=prezzo + (f" (-{sconto}%)" if sconto else ""))
        e.add_field(name="Uscita", value=(d.get("release_date") or {}).get("date", "—"))
        if rec and rec.get("query_summary"):
            q = rec["query_summary"]
            e.add_field(name="Recensioni", value=f"{q.get('review_score_desc', '—')} ({q.get('total_reviews', 0)})")
        e.add_field(name="Sviluppatore", value=", ".join(d.get("developers", []))[:100] or "—")
        await inter.followup.send(embed=e)

    @gruppo.command(name="news", description="Ultime news di un gioco Steam (vuoto = il nostro)")
    async def news_cmd(self, inter: discord.Interaction, cerca: str = None):
        await inter.response.defer()
        app = await self.cerca_id(cerca) if cerca else (str(await self.bot.db.get(inter.guild_id, "steam_app_id", "")) if inter.guild_id else "") or self.app_env
        if not app:
            return await inter.followup.send(embed=stile.errore("Nessun gioco: scrivi un nome, o imposta l'ID del vostro con /config imposta steam_app_id"))
        dati = await self.get("https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/", appid=app, count=3, maxlength=300)
        items = ((dati or {}).get("appnews") or {}).get("newsitems") or []
        if not items:
            return await inter.followup.send(embed=stile.info("Nessuna news."))
        e = stile.embed("📰 News da Steam", colore=STEAM_BLU)
        for n in items:
            pulito = RE_TAG.sub("", n.get("contents", ""))[:250]
            e.add_field(name=n["title"][:250], value=f"{pulito}\n[Leggi]({n['url']})", inline=False)
        await inter.followup.send(embed=e)

    @tasks.loop(minutes=30)
    async def news(self):
        for g in self.bot.guilds:
            app = str(await self.bot.db.get(g.id, "steam_app_id", "") or self.app_env)
            ch = await canale(self.bot, g, "steam")
            if not app or ch is None:
                continue
            dati = await self.get("https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/", appid=app, count=1, maxlength=600)
            items = ((dati or {}).get("appnews") or {}).get("newsitems") or []
            if not items:
                continue
            n = items[0]
            chiave = f"steam_{g.id}_{app}"
            prima = await self.bot.db.stato(chiave)
            if prima == n["gid"]:
                continue
            await self.bot.db.set_stato(chiave, n["gid"])
            if prima is None:
                continue
            e = discord.Embed(title=n["title"][:250], url=n["url"], description=RE_TAG.sub("", n.get("contents", ""))[:600], colour=STEAM_BLU)
            e.set_author(name="Steam · nuova news")
            try:
                await ch.send(embed=e)
            except discord.HTTPException:
                pass

    @news.before_loop
    async def prima(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(Steam(bot))
