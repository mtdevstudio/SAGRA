"""/sondaggio: fino a 5 opzioni coi bottoni, barre dei risultati in tempo reale, chiusura automatica."""
import json
import time

import discord
from discord import app_commands
from discord.ext import commands, tasks

from core import stile

NUMERI = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣"]


class Sondaggi(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def cog_load(self):
        self.controlla.start()

    async def cog_unload(self):
        self.controlla.cancel()

    def _embed(self, row, chiuso=False) -> discord.Embed:
        opzioni = json.loads(row["opzioni"])
        voti = json.loads(row["voti"])
        conti = [sum(1 for v in voti.values() if v == i) for i in range(len(opzioni))]
        tot = sum(conti)
        righe = []
        for i, o in enumerate(opzioni):
            k = conti[i] / tot if tot else 0
            righe.append(f"{NUMERI[i]} **{o}**\n{stile.barra(k, 14)} {round(k * 100)}% ({conti[i]})")
        e = stile.embed(("📊 " if not chiuso else "🏁 RISULTATI: ") + row["domanda"], "\n\n".join(righe), stile.GRIGIO if chiuso else stile.BLU)
        piede = f"{tot} voti"
        if row["fine"] and not chiuso:
            e.add_field(name="Chiude", value=stile.ts(row["fine"]))
        e.set_footer(text=piede + (" · puoi cambiare voto" if not chiuso else ""))
        return e

    @app_commands.command(name="sondaggio", description="Crea un sondaggio con i bottoni (2-5 opzioni)")
    @app_commands.guild_only()
    @app_commands.describe(durata="Es. 1h, 1g (vuoto = resta aperto)")
    async def sondaggio(self, inter: discord.Interaction, domanda: str, opzione1: str, opzione2: str, opzione3: str = None,
                        opzione4: str = None, opzione5: str = None, durata: str = None):
        opz = [o[:80] for o in (opzione1, opzione2, opzione3, opzione4, opzione5) if o]
        fine = time.time() + stile.durata(durata) if durata and stile.durata(durata) else None
        await inter.response.send_message(embed=stile.embed("📊 ...", "preparo il sondaggio"))
        msg = await inter.original_response()
        await self.bot.db.esegui("INSERT INTO sondaggi (message_id, guild_id, channel_id, domanda, opzioni, fine, autore_id) VALUES (?,?,?,?,?,?,?)",
                                 msg.id, inter.guild_id, inter.channel_id, domanda[:200], json.dumps(opz), fine, inter.user.id)
        row = await self.bot.db.una("SELECT * FROM sondaggi WHERE message_id=?", msg.id)
        v = discord.ui.View(timeout=None)
        for i, o in enumerate(opz):
            v.add_item(discord.ui.Button(label=o, emoji=NUMERI[i], style=discord.ButtonStyle.secondary, custom_id=f"sagra:poll:{msg.id}:{i}"))
        await msg.edit(embed=self._embed(row), view=v)

    @commands.Cog.listener()
    async def on_interaction(self, inter: discord.Interaction):
        cid = (inter.data or {}).get("custom_id", "") if inter.type == discord.InteractionType.component else ""
        if not cid.startswith("sagra:poll:"):
            return
        _, _, mid, i = cid.split(":")
        row = await self.bot.db.una("SELECT * FROM sondaggi WHERE message_id=?", int(mid))
        if row is None or row["finito"]:
            return await inter.response.send_message(embed=stile.errore("Sondaggio chiuso."), ephemeral=True)
        voti = json.loads(row["voti"])
        k = str(inter.user.id)
        if voti.get(k) == int(i):
            voti.pop(k)
        else:
            voti[k] = int(i)
        await self.bot.db.esegui("UPDATE sondaggi SET voti=? WHERE message_id=?", json.dumps(voti), row["message_id"])
        row = await self.bot.db.una("SELECT * FROM sondaggi WHERE message_id=?", row["message_id"])
        await inter.response.edit_message(embed=self._embed(row))

    async def chiudi(self, row):
        await self.bot.db.esegui("UPDATE sondaggi SET finito=1 WHERE message_id=?", row["message_id"])
        ch = self.bot.get_channel(row["channel_id"])
        if ch:
            try:
                m = await ch.fetch_message(row["message_id"])
                await m.edit(embed=self._embed(row, True), view=None)
            except discord.HTTPException:
                pass

    @tasks.loop(seconds=30)
    async def controlla(self):
        for r in await self.bot.db.tutte("SELECT * FROM sondaggi WHERE finito=0 AND fine IS NOT NULL AND fine<=?", time.time()):
            await self.chiudi(r)

    @controlla.before_loop
    async def prima(self):
        await self.bot.wait_until_ready()

    @app_commands.command(name="chiudi-sondaggio", description="Chiudi un tuo sondaggio (ID del messaggio)")
    @app_commands.guild_only()
    async def chiudi_cmd(self, inter: discord.Interaction, id_messaggio: str):
        row = await self.bot.db.una("SELECT * FROM sondaggi WHERE message_id=?", int(id_messaggio))
        if row is None:
            return await inter.response.send_message(embed=stile.errore("Sondaggio non trovato."), ephemeral=True)
        if row["autore_id"] != inter.user.id and not inter.user.guild_permissions.manage_messages:
            return await inter.response.send_message(embed=stile.errore("Non e' tuo."), ephemeral=True)
        await self.chiudi(row)
        await inter.response.send_message(embed=stile.ok("Sondaggio chiuso."), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Sondaggi(bot))
