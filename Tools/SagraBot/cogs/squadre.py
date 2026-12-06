"""/cercosquadra: annuncio con il codice della partita e i posti; chi preme Unisciti entra in lista.
Quando si riempie (o scade dopo 2 ore) si chiude da solo."""
import json
import time

import discord
from discord import app_commands
from discord.ext import commands, tasks

from core import stile
from core.util import canale


class Squadre(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def cog_load(self):
        self.scadenze.start()

    async def cog_unload(self):
        self.scadenze.cancel()

    def _embed(self, row) -> discord.Embed:
        membri = json.loads(row["membri"])
        pieno = len(membri) >= row["posti"]
        chiusa = row["chiusa"] or pieno
        lista = "\n".join(f"🍲 <@{m}>" + (" 👑" if m == row["host_id"] else "") for m in membri)
        liberi = "\n".join("⬜ *posto libero*" for _ in range(max(0, row["posti"] - len(membri))))
        e = stile.embed("🔍 CERCO SQUADRA" + (" — CHIUSA" if chiusa else ""),
                        (row["nota"] + "\n\n" if row["nota"] else "") + f"**Codice partita:** `{row['codice'] or 'in DM'}`",
                        stile.GRIGIO if chiusa else stile.ROSSO)
        e.add_field(name=f"Cuochi ({len(membri)}/{row['posti']})", value=(lista + ("\n" + liberi if liberi else ""))[:1024])
        if not chiusa:
            e.set_footer(text="Premi Unisciti, poi apri SAGRA > Entra con codice")
        return e

    def _view(self, mid: int, chiusa=False) -> discord.ui.View:
        v = discord.ui.View(timeout=None)
        v.add_item(discord.ui.Button(label="Unisciti", emoji="🍲", style=discord.ButtonStyle.success, custom_id=f"sagra:lfg:entra:{mid}", disabled=chiusa))
        v.add_item(discord.ui.Button(label="Esci", style=discord.ButtonStyle.secondary, custom_id=f"sagra:lfg:esci:{mid}", disabled=chiusa))
        v.add_item(discord.ui.Button(label="Chiudi", emoji="🔒", style=discord.ButtonStyle.danger, custom_id=f"sagra:lfg:chiudi:{mid}", disabled=chiusa))
        return v

    @app_commands.command(name="cercosquadra", description="Cerca compagni per una partita di SAGRA")
    @app_commands.guild_only()
    @app_commands.describe(codice="Il codice della partita (dal menu del gioco)", posti="Quanti giocatori in tutto (2-4)", nota="Es. 'serata tranquilla' o 'si urla'")
    async def cercosquadra(self, inter: discord.Interaction, codice: str = None, posti: app_commands.Range[int, 2, 4] = 4, nota: str = None):
        ch = await canale(self.bot, inter.guild, "squadre") or inter.channel
        await inter.response.send_message(embed=stile.ok(f"Annuncio pubblicato in {ch.mention}"), ephemeral=True)
        ping = discord.utils.get(inter.guild.roles, name="🎮 Cerco squadra")
        msg = await ch.send(content=ping.mention if ping else None, embed=stile.embed("..."), allowed_mentions=discord.AllowedMentions(roles=True))
        await self.bot.db.esegui("INSERT INTO squadre (message_id, guild_id, channel_id, host_id, codice, posti, membri, nota, fine) VALUES (?,?,?,?,?,?,?,?,?)",
                                 msg.id, inter.guild_id, ch.id, inter.user.id, (codice or "").upper()[:12], posti, json.dumps([inter.user.id]),
                                 (nota or "")[:300], time.time() + 7200)
        row = await self.bot.db.una("SELECT * FROM squadre WHERE message_id=?", msg.id)
        await msg.edit(embed=self._embed(row), view=self._view(msg.id))

    @commands.Cog.listener()
    async def on_interaction(self, inter: discord.Interaction):
        cid = (inter.data or {}).get("custom_id", "") if inter.type == discord.InteractionType.component else ""
        if not cid.startswith("sagra:lfg:"):
            return
        _, _, azione, mid = cid.split(":")
        row = await self.bot.db.una("SELECT * FROM squadre WHERE message_id=?", int(mid))
        if row is None or row["chiusa"]:
            return await inter.response.send_message(embed=stile.errore("Questa squadra e' chiusa."), ephemeral=True)
        membri = json.loads(row["membri"])
        uid = inter.user.id
        if azione == "entra":
            if uid in membri:
                return await inter.response.send_message(embed=stile.info("Sei gia' in squadra!"), ephemeral=True)
            if len(membri) >= row["posti"]:
                return await inter.response.send_message(embed=stile.errore("Squadra piena."), ephemeral=True)
            membri.append(uid)
        elif azione == "esci":
            if uid == row["host_id"]:
                return await inter.response.send_message(embed=stile.errore("Sei il capo: usa Chiudi."), ephemeral=True)
            if uid in membri: membri.remove(uid)
        elif azione == "chiudi":
            if uid != row["host_id"] and not inter.user.guild_permissions.manage_messages:
                return await inter.response.send_message(embed=stile.errore("Solo chi l'ha creata."), ephemeral=True)
            await self.bot.db.esegui("UPDATE squadre SET chiusa=1 WHERE message_id=?", row["message_id"])
        await self.bot.db.esegui("UPDATE squadre SET membri=? WHERE message_id=?", json.dumps(membri), row["message_id"])
        row = await self.bot.db.una("SELECT * FROM squadre WHERE message_id=?", row["message_id"])
        chiusa = bool(row["chiusa"]) or len(membri) >= row["posti"]
        await inter.response.edit_message(embed=self._embed(row), view=self._view(row["message_id"], chiusa))
        if azione == "entra":
            host = inter.guild.get_member(row["host_id"])
            if host and not row["codice"]:
                try:
                    await host.send(f"🍲 {inter.user} si e' unito alla tua squadra di SAGRA: mandagli il codice della partita!")
                except discord.HTTPException:
                    pass
            if len(membri) >= row["posti"]:
                await inter.followup.send(" ".join(f"<@{m}>" for m in membri) + " — squadra al completo! Tutti in cucina 🔥")

    @tasks.loop(minutes=5)
    async def scadenze(self):
        for r in await self.bot.db.tutte("SELECT * FROM squadre WHERE chiusa=0 AND fine<=?", time.time()):
            await self.bot.db.esegui("UPDATE squadre SET chiusa=1 WHERE message_id=?", r["message_id"])
            ch = self.bot.get_channel(r["channel_id"])
            if ch:
                try:
                    m = await ch.fetch_message(r["message_id"])
                    r2 = await self.bot.db.una("SELECT * FROM squadre WHERE message_id=?", r["message_id"])
                    await m.edit(embed=self._embed(r2), view=self._view(r["message_id"], True))
                except discord.HTTPException:
                    pass

    @scadenze.before_loop
    async def prima(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(Squadre(bot))
