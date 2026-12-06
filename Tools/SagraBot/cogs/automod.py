"""AUTOMOD: spam, link, inviti, parolacce, menzioni di massa, maiuscole. Lo staff e' esente.
Si configura con /automod (ogni filtro on/off, parole vietate, siti permessi)."""
import re
import time
from collections import defaultdict, deque
from datetime import timedelta

import discord
from discord import app_commands
from discord.ext import commands

from core import stile
from core.util import e_staff, log

FILTRI = {
    "spam": "Troppi messaggi in pochi secondi",
    "link": "Link (tranne i siti permessi)",
    "inviti": "Inviti ad altri server Discord",
    "parolacce": "Parole vietate",
    "menzioni": "Troppe menzioni in un messaggio",
    "maiuscole": "MESSAGGI TUTTI IN MAIUSCOLO",
}
DEFAULT_ON = {"spam": True, "link": False, "inviti": True, "parolacce": True, "menzioni": True, "maiuscole": False}
SITI_OK = ["youtube.com", "youtu.be", "store.steampowered.com", "steamcommunity.com", "twitch.tv", "tenor.com",
           "giphy.com", "github.com", "mtdevstudio.it", "imgur.com", "x.com", "twitter.com", "tiktok.com", "instagram.com"]
RE_LINK = re.compile(r"https?://([^\s/]+)", re.I)
RE_INVITO = re.compile(r"(discord\.gg|discord(app)?\.com/invite)/\S+", re.I)


class Automod(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.storico = defaultdict(lambda: deque(maxlen=10))   # (guild,user) -> tempi dei messaggi

    async def attivo(self, gid: int, filtro: str) -> bool:
        return await self.bot.db.get(gid, f"automod_{filtro}", DEFAULT_ON[filtro])

    @commands.Cog.listener()
    async def on_message(self, msg: discord.Message):
        if msg.author.bot or msg.guild is None or not isinstance(msg.author, discord.Member):
            return
        if await e_staff(self.bot, msg.author):
            return
        gid = msg.guild.id
        testo = msg.content or ""
        motivo = None

        if await self.attivo(gid, "spam"):
            q = self.storico[(gid, msg.author.id)]
            q.append(time.time())
            limite = await self.bot.db.get(gid, "automod_spam_messaggi", 6)
            if len(q) >= limite and q[-1] - q[-limite] < 6:
                q.clear()
                try:
                    await msg.author.timeout(timedelta(minutes=2), reason="Automod: spam")
                except discord.HTTPException:
                    pass
                await self._avvisa(msg, "spam (2 minuti di silenzio)")
                try:
                    await msg.channel.purge(limit=15, check=lambda m: m.author.id == msg.author.id, reason="Automod spam")
                except discord.HTTPException:
                    pass
                return

        if motivo is None and await self.attivo(gid, "inviti") and RE_INVITO.search(testo):
            motivo = "inviti ad altri server"
        if motivo is None and await self.attivo(gid, "link"):
            ok = await self.bot.db.get(gid, "automod_siti_ok", SITI_OK)
            for host in RE_LINK.findall(testo):
                host = host.lower().split(":")[0]
                if not any(host == s or host.endswith("." + s) for s in ok):
                    motivo = f"link non permesso ({host})"
                    break
        if motivo is None and await self.attivo(gid, "parolacce"):
            parole = await self.bot.db.get(gid, "automod_parole", [])
            basso = testo.lower()
            for p in parole:
                if re.search(rf"\b{re.escape(p)}\b", basso):
                    motivo = "parola vietata"
                    break
        if motivo is None and await self.attivo(gid, "menzioni"):
            if len(set(msg.raw_mentions)) + len(msg.raw_role_mentions) >= await self.bot.db.get(gid, "automod_max_menzioni", 5):
                motivo = "troppe menzioni"
        if motivo is None and await self.attivo(gid, "maiuscole"):
            lettere = [c for c in testo if c.isalpha()]
            if len(lettere) >= 15 and sum(c.isupper() for c in lettere) / len(lettere) > 0.8:
                motivo = "troppe maiuscole"

        if motivo:
            try:
                await msg.delete()
            except discord.HTTPException:
                pass
            await self._avvisa(msg, motivo)
            if await self.bot.db.get(gid, "automod_warn", True) and motivo not in ("troppe maiuscole",):
                mod = self.bot.get_cog("Moderazione")
                if mod:
                    await mod.aggiungi_warn(msg.guild, msg.author, self.bot.user, f"Automod: {motivo}")

    async def _avvisa(self, msg: discord.Message, motivo: str):
        try:
            await msg.channel.send(embed=stile.embed(None, f"🛡️ {msg.author.mention}, messaggio tolto: **{motivo}**.", stile.ARANCIO),
                                   delete_after=6)
        except discord.HTTPException:
            pass
        e = stile.embed("🛡️ Automod", colore=stile.ARANCIO)
        e.add_field(name="Utente", value=f"{msg.author.mention} (`{msg.author.id}`)")
        e.add_field(name="Canale", value=msg.channel.mention)
        e.add_field(name="Motivo", value=motivo, inline=False)
        if msg.content:
            e.add_field(name="Messaggio", value=msg.content[:1000], inline=False)
        e.timestamp = stile.adesso()
        await log(self.bot, msg.guild, e)

    # ---------------------------------------------------------------- configurazione
    gruppo = app_commands.Group(name="automod", description="Filtri automatici (staff)",
                                default_permissions=discord.Permissions(manage_guild=True), guild_only=True)

    @gruppo.command(name="filtro", description="Accendi o spegni un filtro")
    @app_commands.choices(filtro=[app_commands.Choice(name=f"{k} - {v}", value=k) for k, v in FILTRI.items()])
    async def filtro(self, inter: discord.Interaction, filtro: app_commands.Choice[str], acceso: bool):
        await self.bot.db.set(inter.guild_id, f"automod_{filtro.value}", acceso)
        await inter.response.send_message(embed=stile.ok(f"Filtro **{filtro.value}**: {'ACCESO' if acceso else 'spento'}"), ephemeral=True)

    @gruppo.command(name="parola", description="Aggiungi o togli una parola vietata")
    async def parola(self, inter: discord.Interaction, parola: str):
        parole = await self.bot.db.get(inter.guild_id, "automod_parole", [])
        p = parola.lower().strip()
        if p in parole:
            parole.remove(p); fatto = "tolta"
        else:
            parole.append(p); fatto = "aggiunta"
        await self.bot.db.set(inter.guild_id, "automod_parole", parole)
        await inter.response.send_message(embed=stile.ok(f"Parola ||{p}|| {fatto}. Totale: {len(parole)}"), ephemeral=True)

    @gruppo.command(name="sito", description="Aggiungi o togli un sito permesso nei link")
    async def sito(self, inter: discord.Interaction, dominio: str):
        siti = await self.bot.db.get(inter.guild_id, "automod_siti_ok", list(SITI_OK))
        d = dominio.lower().replace("https://", "").replace("http://", "").strip("/ ")
        if d in siti:
            siti.remove(d); fatto = "tolto"
        else:
            siti.append(d); fatto = "aggiunto"
        await self.bot.db.set(inter.guild_id, "automod_siti_ok", siti)
        await inter.response.send_message(embed=stile.ok(f"Sito `{d}` {fatto}."), ephemeral=True)

    @gruppo.command(name="stato", description="Vedi i filtri attivi")
    async def stato(self, inter: discord.Interaction):
        righe = []
        for k, v in FILTRI.items():
            on = await self.attivo(inter.guild_id, k)
            righe.append(f"{'🟢' if on else '⚫'} **{k}** — {v}")
        parole = await self.bot.db.get(inter.guild_id, "automod_parole", [])
        siti = await self.bot.db.get(inter.guild_id, "automod_siti_ok", SITI_OK)
        e = stile.embed("🛡️ Automod", "\n".join(righe))
        e.add_field(name="Parole vietate", value=str(len(parole)))
        e.add_field(name="Siti permessi", value=", ".join(siti)[:1024] or "—", inline=False)
        await inter.response.send_message(embed=e, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Automod(bot))
