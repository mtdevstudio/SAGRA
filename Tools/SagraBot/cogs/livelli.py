"""LIVELLI: XP scrivendo (1 volta al minuto) e stando in vocale, card del livello, classifica, ruoli premio."""
import random
import time

import discord
from discord import app_commands
from discord.ext import commands, tasks

from core import stile, immagini
from core.util import canale

TITOLI = ["Lavapiatti", "Pelapatate", "Garzone", "Aiuto cuoco", "Cuoco di bancarella", "Mastro del mestolo",
          "Re dello spiedo", "Leggenda della sagra", "Divinita' del calderone"]


def xp_per(livello: int) -> int:
    """XP totale necessaria per arrivare a quel livello."""
    return int(5 * livello ** 2 + 50 * livello + 100 * livello * 0.5) if livello > 0 else 0


def livello_da_xp(xp: int) -> int:
    l = 0
    while xp >= xp_per(l + 1):
        l += 1
    return l


def titolo(livello: int) -> str:
    return TITOLI[min(len(TITOLI) - 1, livello // 5)]


class Livelli(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def cog_load(self):
        self.vocale.start()

    async def cog_unload(self):
        self.vocale.cancel()

    async def dai_xp(self, member: discord.Member, quanto: int, canale_msg=None):
        gid, uid = member.guild.id, member.id
        molt = await self.bot.db.get(gid, "xp_moltiplicatore", 1)
        quanto = int(quanto * molt)
        row = await self.bot.db.una("SELECT * FROM livelli WHERE guild_id=? AND user_id=?", gid, uid)
        xp = (row["xp"] if row else 0) + quanto
        vecchio = row["livello"] if row else 0
        nuovo = livello_da_xp(xp)
        await self.bot.db.esegui(
            "INSERT INTO livelli (guild_id, user_id, xp, livello, ultimo, messaggi) VALUES (?,?,?,?,?,1) "
            "ON CONFLICT(guild_id, user_id) DO UPDATE SET xp=?, livello=?, ultimo=?, messaggi=messaggi+1",
            gid, uid, xp, nuovo, time.time(), xp, nuovo, time.time())
        if nuovo > vecchio:
            await self.level_up(member, nuovo, canale_msg)

    async def level_up(self, m: discord.Member, liv: int, canale_msg=None):
        premio = 25 * liv
        await self.bot.db.esegui("INSERT INTO economia (guild_id, user_id, monete) VALUES (?,?,?) "
                                 "ON CONFLICT(guild_id, user_id) DO UPDATE SET monete=monete+?", m.guild.id, m.id, premio, premio)
        testo = f"🎉 {m.mention} sale al **livello {liv}**! Ora sei **{titolo(liv)}** (+{premio} 🪙)"
        rr = await self.bot.db.tutte("SELECT * FROM ruoli_livello WHERE guild_id=? AND livello<=? ORDER BY livello", m.guild.id, liv)
        for r in rr:
            ruolo = m.guild.get_role(r["ruolo_id"])
            if ruolo and ruolo not in m.roles:
                try:
                    await m.add_roles(ruolo, reason=f"Livello {liv}")
                    if r["livello"] == liv:
                        testo += f"\nNuovo ruolo: {ruolo.mention}"
                except discord.HTTPException:
                    pass
        if not await self.bot.db.get(m.guild.id, "livelli_annuncia", True):
            return
        ch = await canale(self.bot, m.guild, "livelli") or canale_msg
        if ch:
            try:
                await ch.send(embed=stile.embed(None, testo, stile.ORO))
            except discord.HTTPException:
                pass

    @commands.Cog.listener()
    async def on_message(self, msg: discord.Message):
        if msg.author.bot or msg.guild is None or not isinstance(msg.author, discord.Member):
            return
        if len(msg.content) < 3:
            return
        row = await self.bot.db.una("SELECT ultimo FROM livelli WHERE guild_id=? AND user_id=?", msg.guild.id, msg.author.id)
        if row and time.time() - row["ultimo"] < 60:
            return
        await self.dai_xp(msg.author, random.randint(15, 25), msg.channel)

    @tasks.loop(minutes=1)
    async def vocale(self):
        for g in self.bot.guilds:
            for vc in g.voice_channels:
                umani = [m for m in vc.members if not m.bot]
                if len(umani) < 2:
                    continue   # da soli non vale
                for m in umani:
                    if m.voice and not (m.voice.self_mute or m.voice.self_deaf or m.voice.afk):
                        await self.dai_xp(m, 8)

    @vocale.before_loop
    async def prima(self):
        await self.bot.wait_until_ready()

    async def posizione(self, gid, uid) -> int:
        r = await self.bot.db.una("SELECT COUNT(*)+1 AS p FROM livelli WHERE guild_id=? AND xp > (SELECT COALESCE((SELECT xp FROM livelli WHERE guild_id=? AND user_id=?),0))", gid, gid, uid)
        return r["p"]

    @app_commands.command(name="livello", description="La tua card del livello (o di qualcun altro)")
    @app_commands.guild_only()
    async def livello(self, inter: discord.Interaction, utente: discord.Member = None):
        u = utente or inter.user
        await inter.response.defer()
        row = await self.bot.db.una("SELECT * FROM livelli WHERE guild_id=? AND user_id=?", inter.guild_id, u.id)
        xp = row["xp"] if row else 0
        liv = livello_da_xp(xp)
        eco = await self.bot.db.una("SELECT monete FROM economia WHERE guild_id=? AND user_id=?", inter.guild_id, u.id)
        try:
            av = await u.display_avatar.replace(size=256, format="png").read()
        except discord.HTTPException:
            av = b""
        buf = immagini.card_livello(av, u.display_name, liv, xp, xp_per(liv), xp_per(liv + 1),
                                    await self.posizione(inter.guild_id, u.id), eco["monete"] if eco else 0)
        await inter.followup.send(content=f"**{titolo(liv)}**", file=discord.File(buf, "livello.png"))

    @app_commands.command(name="classifica", description="Classifica della sagra (livelli o monete)")
    @app_commands.guild_only()
    @app_commands.choices(tipo=[app_commands.Choice(name="⭐ Livelli", value="xp"), app_commands.Choice(name="🪙 Monete", value="monete")])
    async def classifica(self, inter: discord.Interaction, tipo: app_commands.Choice[str] = None):
        t = tipo.value if tipo else "xp"
        if t == "xp":
            rows = await self.bot.db.tutte("SELECT user_id, xp FROM livelli WHERE guild_id=? ORDER BY xp DESC LIMIT 10", inter.guild_id)
            fmt = lambda r: f"liv. **{livello_da_xp(r['xp'])}** · {r['xp']} XP"
        else:
            rows = await self.bot.db.tutte("SELECT user_id, monete FROM economia WHERE guild_id=? ORDER BY monete DESC LIMIT 10", inter.guild_id)
            fmt = lambda r: f"**{r['monete']}** 🪙"
        medaglie = ["🥇", "🥈", "🥉"] + ["🍲"] * 7
        righe = [f"{medaglie[i]} <@{r['user_id']}> — {fmt(r)}" for i, r in enumerate(rows)]
        await inter.response.send_message(embed=stile.embed("🏆 Classifica " + ("livelli" if t == "xp" else "monete"),
                                                            "\n".join(righe) or "Ancora nessuno: scrivete in chat!"))

    gruppo = app_commands.Group(name="livelli", description="Gestione livelli (staff)", guild_only=True,
                                default_permissions=discord.Permissions(manage_guild=True))

    @gruppo.command(name="ruolo", description="Ruolo premio a un certo livello (vuoto = togli)")
    async def ruolo_premio(self, inter: discord.Interaction, livello: app_commands.Range[int, 1, 200], ruolo: discord.Role = None):
        if ruolo is None:
            await self.bot.db.esegui("DELETE FROM ruoli_livello WHERE guild_id=? AND livello=?", inter.guild_id, livello)
            return await inter.response.send_message(embed=stile.ok(f"Premio del livello {livello} tolto."), ephemeral=True)
        await self.bot.db.esegui("INSERT OR REPLACE INTO ruoli_livello (guild_id, livello, ruolo_id) VALUES (?,?,?)", inter.guild_id, livello, ruolo.id)
        await inter.response.send_message(embed=stile.ok(f"Al livello **{livello}** si riceve {ruolo.mention}"), ephemeral=True)

    @gruppo.command(name="premi", description="Lista dei ruoli premio")
    async def premi(self, inter: discord.Interaction):
        rows = await self.bot.db.tutte("SELECT * FROM ruoli_livello WHERE guild_id=? ORDER BY livello", inter.guild_id)
        testo = "\n".join(f"Livello **{r['livello']}** → <@&{r['ruolo_id']}>" for r in rows) or "Nessun premio impostato."
        await inter.response.send_message(embed=stile.embed("🎖️ Premi dei livelli", testo), ephemeral=True)

    @gruppo.command(name="dai-xp", description="Dai (o togli, con numero negativo) XP a qualcuno")
    async def dai(self, inter: discord.Interaction, utente: discord.Member, xp: int):
        row = await self.bot.db.una("SELECT xp FROM livelli WHERE guild_id=? AND user_id=?", inter.guild_id, utente.id)
        nuovo = max(0, (row["xp"] if row else 0) + xp)
        await self.bot.db.esegui("INSERT INTO livelli (guild_id, user_id, xp, livello) VALUES (?,?,?,?) ON CONFLICT(guild_id,user_id) DO UPDATE SET xp=?, livello=?",
                                 inter.guild_id, utente.id, nuovo, livello_da_xp(nuovo), nuovo, livello_da_xp(nuovo))
        await inter.response.send_message(embed=stile.ok(f"{utente.mention} ora ha {nuovo} XP (livello {livello_da_xp(nuovo)})."), ephemeral=True)

    @gruppo.command(name="annunci", description="Accendi/spegni i messaggi di level-up")
    async def annunci(self, inter: discord.Interaction, attivi: bool):
        await self.bot.db.set(inter.guild_id, "livelli_annuncia", attivi)
        await inter.response.send_message(embed=stile.ok(f"Messaggi di level-up: {'on' if attivi else 'off'}"), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Livelli(bot))
