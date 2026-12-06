"""Utilita': ping, info bot/server/utente, avatar, promemoria, AFK."""
import platform
import time

import discord
from discord import app_commands
from discord.ext import commands, tasks

from core import stile


class Utilita(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.afk: dict[int, tuple[str, float]] = {}

    async def cog_load(self):
        self.promemoria_loop.start()

    async def cog_unload(self):
        self.promemoria_loop.cancel()

    @app_commands.command(name="ping", description="Quanto e' veloce il bot")
    async def ping(self, inter: discord.Interaction):
        t = time.perf_counter()
        await inter.response.send_message(embed=stile.info("🏓 ..."), ephemeral=True)
        api = (time.perf_counter() - t) * 1000
        await inter.edit_original_response(embed=stile.info(f"🏓 Pong! Gateway **{self.bot.latency * 1000:.0f} ms** · API **{api:.0f} ms**"))

    @app_commands.command(name="info", description="Informazioni sul bot di SAGRA")
    async def info(self, inter: discord.Interaction):
        up = int(time.time() - self.bot.avvio)
        e = stile.embed("🍲 SAGRA BOT", "Il bot ufficiale della community di **SAGRA**, il gioco co-op caotico di MTDEVSTUDIO.")
        e.add_field(name="Online da", value=stile.formatta_durata(up))
        e.add_field(name="Server", value=str(len(self.bot.guilds)))
        e.add_field(name="Comandi", value=str(len(self.bot.tree.get_commands())))
        e.add_field(name="Versione", value=f"discord.py {discord.__version__} · Python {platform.python_version()}")
        e.set_thumbnail(url=self.bot.user.display_avatar.url)
        await inter.response.send_message(embed=e)

    @app_commands.command(name="server", description="Informazioni su questo server")
    @app_commands.guild_only()
    async def server(self, inter: discord.Interaction):
        g = inter.guild
        umani = sum(1 for m in g.members if not m.bot)
        e = stile.embed(f"🎪 {g.name}")
        if g.icon: e.set_thumbnail(url=g.icon.url)
        e.add_field(name="Membri", value=f"{umani} paesani · {g.member_count - umani} bot")
        e.add_field(name="Canali", value=f"{len(g.text_channels)} testo · {len(g.voice_channels)} voce")
        e.add_field(name="Ruoli", value=str(len(g.roles)))
        e.add_field(name="Creato", value=stile.ts(g.created_at, "D"))
        e.add_field(name="Proprietario", value=f"<@{g.owner_id}>")
        e.add_field(name="Boost", value=f"livello {g.premium_tier} ({g.premium_subscription_count})")
        await inter.response.send_message(embed=e)

    @app_commands.command(name="utente", description="Informazioni su un utente")
    @app_commands.guild_only()
    async def utente(self, inter: discord.Interaction, utente: discord.Member = None):
        u = utente or inter.user
        e = stile.embed(f"👤 {u.display_name}", f"{u.mention} · `{u.id}`", u.colour.value or stile.ORO)
        e.set_thumbnail(url=u.display_avatar.url)
        e.add_field(name="Account creato", value=stile.ts(u.created_at, "D"))
        e.add_field(name="Entrato nel server", value=stile.ts(u.joined_at, "D") if u.joined_at else "—")
        ruoli = [r.mention for r in reversed(u.roles[1:])]
        e.add_field(name=f"Ruoli ({len(ruoli)})", value=" ".join(ruoli)[:1024] or "—", inline=False)
        await inter.response.send_message(embed=e)

    @app_commands.command(name="avatar", description="L'avatar di qualcuno, bello grande")
    async def avatar(self, inter: discord.Interaction, utente: discord.User = None):
        u = utente or inter.user
        e = stile.embed(f"🖼️ Avatar di {u.display_name}")
        e.set_image(url=u.display_avatar.replace(size=1024).url)
        await inter.response.send_message(embed=e)

    # ---------------------------------------------------------------- promemoria
    @app_commands.command(name="promemoria", description="Ti ricordo qualcosa tra un po' (es. 30m, 2h, 1g)")
    async def promemoria(self, inter: discord.Interaction, tra: str, cosa: str):
        sec = stile.durata(tra)
        if not sec or sec > 365 * 86400:
            return await inter.response.send_message(embed=stile.errore("Tempo non valido. Esempi: 10m, 2h, 1g, 1set"), ephemeral=True)
        quando = time.time() + sec
        await self.bot.db.esegui("INSERT INTO promemoria (user_id, channel_id, guild_id, testo, quando) VALUES (?,?,?,?,?)",
                                 inter.user.id, inter.channel_id, inter.guild_id, cosa[:500], quando)
        await inter.response.send_message(embed=stile.ok(f"Ok! Te lo ricordo {stile.ts(quando)} ⏰"), ephemeral=True)

    @app_commands.command(name="miei-promemoria", description="I tuoi promemoria in attesa")
    async def miei(self, inter: discord.Interaction):
        rows = await self.bot.db.tutte("SELECT * FROM promemoria WHERE user_id=? ORDER BY quando LIMIT 15", inter.user.id)
        testo = "\n".join(f"`#{r['id']}` {stile.ts(r['quando'])} — {r['testo'][:80]}" for r in rows) or "Nessun promemoria."
        await inter.response.send_message(embed=stile.embed("⏰ I tuoi promemoria", testo), ephemeral=True)

    @tasks.loop(seconds=20)
    async def promemoria_loop(self):
        for r in await self.bot.db.tutte("SELECT * FROM promemoria WHERE quando<=?", time.time()):
            await self.bot.db.esegui("DELETE FROM promemoria WHERE id=?", r["id"])
            e = stile.embed("⏰ Promemoria!", r["testo"], stile.ARANCIO)
            ch = self.bot.get_channel(r["channel_id"])
            try:
                if ch:
                    await ch.send(content=f"<@{r['user_id']}>", embed=e)
                else:
                    u = await self.bot.fetch_user(r["user_id"])
                    await u.send(embed=e)
            except discord.HTTPException:
                pass

    @promemoria_loop.before_loop
    async def prima(self):
        await self.bot.wait_until_ready()

    # ---------------------------------------------------------------- AFK
    @app_commands.command(name="afk", description="Sono via: chi mi tagga riceve un avviso")
    async def afk_cmd(self, inter: discord.Interaction, motivo: str = "a girare il calderone"):
        self.afk[inter.user.id] = (motivo[:100], time.time())
        await inter.response.send_message(embed=stile.ok(f"Sei AFK: *{motivo}*. Torni appena scrivi qualcosa."), ephemeral=True)

    @commands.Cog.listener()
    async def on_message(self, msg: discord.Message):
        if msg.author.bot or msg.guild is None:
            return
        if msg.author.id in self.afk:
            self.afk.pop(msg.author.id)
            try:
                await msg.channel.send(embed=stile.info(f"Bentornato {msg.author.mention}! Non sei piu' AFK."), delete_after=5)
            except discord.HTTPException:
                pass
        for u in msg.mentions:
            if u.id in self.afk:
                motivo, da = self.afk[u.id]
                try:
                    await msg.channel.send(embed=stile.info(f"💤 **{u.display_name}** e' AFK {stile.ts(da)}: *{motivo}*"), delete_after=8)
                except discord.HTTPException:
                    pass


async def setup(bot):
    await bot.add_cog(Utilita(bot))
