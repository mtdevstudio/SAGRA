"""GIVEAWAY: bottone Partecipa, estrazione automatica alla scadenza, reroll. Sopravvive ai riavvii."""
import json
import random
import time

import discord
from discord import app_commands
from discord.ext import commands, tasks

from core import stile
from core.util import e_staff


class Giveaway(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def cog_load(self):
        self.controlla.start()

    async def cog_unload(self):
        self.controlla.cancel()

    def _embed(self, row, finito=False, vincitori=None) -> discord.Embed:
        n = len(json.loads(row["partecipanti"]))
        if finito:
            v = ", ".join(f"<@{x}>" for x in vincitori) if vincitori else "nessuno (troppi pochi partecipanti 😢)"
            e = stile.embed(f"🎉 GIVEAWAY FINITO: {row['premio']}", f"**Vincitori:** {v}\nPartecipanti: {n}", stile.GRIGIO)
        else:
            e = stile.embed(f"🎁 GIVEAWAY: {row['premio']}",
                            f"Premi **Partecipa** per entrare!\n\nFinisce: {stile.ts(row['fine'])} ({stile.ts(row['fine'], 'f')})\n"
                            f"Vincitori: **{row['vincitori']}** · Partecipanti: **{n}**\nOrganizzato da <@{row['host_id']}>", stile.ARANCIO)
            if row["ruolo_richiesto"]:
                e.add_field(name="Requisito", value=f"Serve il ruolo <@&{row['ruolo_richiesto']}>")
        return e

    gruppo = app_commands.Group(name="giveaway", description="Giveaway (chiavi Steam, ruoli, gadget...)", guild_only=True,
                                default_permissions=discord.Permissions(manage_guild=True))

    @gruppo.command(name="avvia", description="Avvia un giveaway in questo canale")
    @app_commands.describe(durata="Es. 1h, 2g, 30m", premio="Cosa si vince", vincitori="Quanti vincitori")
    async def avvia(self, inter: discord.Interaction, durata: str, premio: str, vincitori: app_commands.Range[int, 1, 20] = 1,
                    ruolo_richiesto: discord.Role = None):
        if not await e_staff(self.bot, inter.user):
            return await inter.response.send_message(embed=stile.errore("Solo lo staff."), ephemeral=True)
        sec = stile.durata(durata)
        if not sec:
            return await inter.response.send_message(embed=stile.errore("Durata non valida. Esempi: 30m, 2h, 3g"), ephemeral=True)
        await inter.response.send_message(embed=stile.ok("Giveaway in partenza!"), ephemeral=True)
        fine = time.time() + sec
        msg = await inter.channel.send(embed=stile.embed("🎁 ...", "preparo il giveaway"))
        await self.bot.db.esegui("INSERT INTO giveaway (message_id, guild_id, channel_id, premio, vincitori, fine, host_id, ruolo_richiesto) VALUES (?,?,?,?,?,?,?,?)",
                                 msg.id, inter.guild_id, inter.channel_id, premio, vincitori, fine, inter.user.id,
                                 ruolo_richiesto.id if ruolo_richiesto else None)
        row = await self.bot.db.una("SELECT * FROM giveaway WHERE message_id=?", msg.id)
        v = discord.ui.View(timeout=None)
        v.add_item(discord.ui.Button(label="Partecipa", emoji="🎉", style=discord.ButtonStyle.success, custom_id=f"sagra:gw:{msg.id}"))
        await msg.edit(embed=self._embed(row), view=v)

    @gruppo.command(name="termina", description="Termina subito un giveaway (ID del messaggio)")
    async def termina(self, inter: discord.Interaction, id_messaggio: str):
        row = await self.bot.db.una("SELECT * FROM giveaway WHERE message_id=? AND finito=0", int(id_messaggio))
        if row is None:
            return await inter.response.send_message(embed=stile.errore("Giveaway non trovato o gia' finito."), ephemeral=True)
        await inter.response.send_message(embed=stile.ok("Estraggo!"), ephemeral=True)
        await self.estrai(row)

    @gruppo.command(name="reroll", description="Estrai nuovi vincitori (ID del messaggio)")
    async def reroll(self, inter: discord.Interaction, id_messaggio: str, quanti: app_commands.Range[int, 1, 20] = 1):
        row = await self.bot.db.una("SELECT * FROM giveaway WHERE message_id=?", int(id_messaggio))
        if row is None:
            return await inter.response.send_message(embed=stile.errore("Giveaway non trovato."), ephemeral=True)
        p = json.loads(row["partecipanti"])
        if not p:
            return await inter.response.send_message(embed=stile.errore("Nessun partecipante."), ephemeral=True)
        nuovi = random.sample(p, min(quanti, len(p)))
        await inter.response.send_message(f"🎲 Nuova estrazione per **{row['premio']}**: " + ", ".join(f"<@{x}>" for x in nuovi) + " 🎉")

    @commands.Cog.listener()
    async def on_interaction(self, inter: discord.Interaction):
        cid = (inter.data or {}).get("custom_id", "") if inter.type == discord.InteractionType.component else ""
        if not cid.startswith("sagra:gw:"):
            return
        row = await self.bot.db.una("SELECT * FROM giveaway WHERE message_id=?", int(cid.split(":")[2]))
        if row is None or row["finito"]:
            return await inter.response.send_message(embed=stile.errore("Questo giveaway e' finito."), ephemeral=True)
        if row["ruolo_richiesto"] and not any(r.id == row["ruolo_richiesto"] for r in inter.user.roles):
            return await inter.response.send_message(embed=stile.errore(f"Serve il ruolo <@&{row['ruolo_richiesto']}>."), ephemeral=True)
        p = json.loads(row["partecipanti"])
        if inter.user.id in p:
            p.remove(inter.user.id); testo = "Sei uscito dal giveaway."
        else:
            p.append(inter.user.id); testo = "Sei dentro! Incrocia le dita 🤞"
        await self.bot.db.esegui("UPDATE giveaway SET partecipanti=? WHERE message_id=?", json.dumps(p), row["message_id"])
        row = await self.bot.db.una("SELECT * FROM giveaway WHERE message_id=?", row["message_id"])
        await inter.response.edit_message(embed=self._embed(row))
        await inter.followup.send(embed=stile.info(testo), ephemeral=True)

    async def estrai(self, row):
        p = json.loads(row["partecipanti"])
        vincitori = random.sample(p, min(row["vincitori"], len(p))) if p else []
        await self.bot.db.esegui("UPDATE giveaway SET finito=1 WHERE message_id=?", row["message_id"])
        ch = self.bot.get_channel(row["channel_id"])
        if ch is None:
            return
        try:
            m = await ch.fetch_message(row["message_id"])
            await m.edit(embed=self._embed(row, True, vincitori), view=None)
        except discord.HTTPException:
            m = None
        if vincitori:
            await ch.send(f"🎉 Complimenti {', '.join(f'<@{x}>' for x in vincitori)}! Avete vinto **{row['premio']}**! "
                          f"Scrivete a <@{row['host_id']}> per ritirare il premio.", reference=m)
        else:
            await ch.send(embed=stile.info(f"Nessun vincitore per **{row['premio']}**: nessuno ha partecipato 😢"))

    @tasks.loop(seconds=20)
    async def controlla(self):
        rows = await self.bot.db.tutte("SELECT * FROM giveaway WHERE finito=0 AND fine<=?", time.time())
        for r in rows:
            try:
                await self.estrai(r)
            except Exception:
                pass

    @controlla.before_loop
    async def prima(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(Giveaway(bot))
