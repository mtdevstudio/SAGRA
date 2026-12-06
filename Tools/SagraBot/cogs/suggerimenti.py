"""/suggerisci e /bug: moduli compilabili -> post con voti 👍👎 e discussione; lo staff cambia lo stato."""
import json
import time

import discord
from discord import app_commands
from discord.ext import commands

from core import stile
from core.util import canale, e_staff, log

STATI = {
    "nuovo": ("🆕", "Nuovo", stile.ORO),
    "valutazione": ("🤔", "In valutazione", stile.BLU),
    "approvato": ("✅", "Approvato", stile.VERDE),
    "in-corso": ("🔨", "In lavorazione", stile.ARANCIO),
    "fatto": ("🎉", "Fatto / Risolto", stile.VERDE),
    "rifiutato": ("❌", "Rifiutato", stile.ROSSO),
    "duplicato": ("♻️", "Duplicato", stile.GRIGIO),
}


class ModuloSuggerimento(discord.ui.Modal, title="💡 Proponi un'idea"):
    titolo = discord.ui.TextInput(label="Titolo", max_length=100, placeholder="Es. Postazione delle frittelle")
    testo = discord.ui.TextInput(label="Descrivi l'idea", style=discord.TextStyle.paragraph, max_length=1500,
                                 placeholder="Come funziona? Perche' sarebbe divertente?")

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, inter: discord.Interaction):
        await self.cog.pubblica(inter, "idea", str(self.titolo), str(self.testo))


class ModuloBug(discord.ui.Modal, title="🐞 Segnala un bug"):
    titolo = discord.ui.TextInput(label="Cosa non va (in breve)", max_length=100, placeholder="Es. Il secchio passa nel muro")
    passi = discord.ui.TextInput(label="Come farlo succedere", style=discord.TextStyle.paragraph, max_length=1000,
                                 placeholder="1. Prendi il secchio\n2. Cammina verso il pozzo\n3. ...")
    atteso = discord.ui.TextInput(label="Cosa ti aspettavi", style=discord.TextStyle.short, max_length=200, required=False)
    versione = discord.ui.TextInput(label="Versione / build (se la sai)", max_length=50, required=False)

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, inter: discord.Interaction):
        testo = f"**Come succede**\n{self.passi}"
        if str(self.atteso): testo += f"\n\n**Cosa mi aspettavo**\n{self.atteso}"
        if str(self.versione): testo += f"\n\n**Versione:** `{self.versione}`"
        await self.cog.pubblica(inter, "bug", str(self.titolo), testo)


class Suggerimenti(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def _embed(self, row, autore_nome: str, avatar: str) -> discord.Embed:
        emo, nome, col = STATI.get(row["stato"], STATI["nuovo"])
        su, giu = len(json.loads(row["voti_su"])), len(json.loads(row["voti_giu"]))
        tipo = "🐞 Bug" if row["tipo"] == "bug" else "💡 Idea"
        titolo, _, corpo = row["testo"].partition("\n\n")
        e = discord.Embed(title=f"{tipo} #{row['id']}: {titolo}"[:256], description=corpo[:3500], colour=col)
        e.set_author(name=autore_nome, icon_url=avatar)
        tot = su + giu
        e.add_field(name="Stato", value=f"{emo} {nome}")
        e.add_field(name="Voti", value=f"👍 {su}  ·  👎 {giu}\n{stile.barra(su / tot if tot else 0.5, 10)}")
        e.set_footer(text="Vota coi bottoni · discuti nel thread")
        return e

    def _view(self, sid: int) -> discord.ui.View:
        v = discord.ui.View(timeout=None)
        v.add_item(discord.ui.Button(emoji="👍", style=discord.ButtonStyle.success, custom_id=f"sagra:sugg:su:{sid}"))
        v.add_item(discord.ui.Button(emoji="👎", style=discord.ButtonStyle.danger, custom_id=f"sagra:sugg:giu:{sid}"))
        return v

    async def pubblica(self, inter: discord.Interaction, tipo: str, titolo: str, testo: str):
        ch = await canale(self.bot, inter.guild, "bug" if tipo == "bug" else "suggerimenti")
        if ch is None:
            return await inter.response.send_message(embed=stile.errore("Lo staff non ha ancora scelto il canale (/config canale)."), ephemeral=True)
        sid = await self.bot.db.esegui("INSERT INTO suggerimenti (guild_id, channel_id, user_id, testo, tipo, ts) VALUES (?,?,?,?,?,?)",
                                       inter.guild_id, ch.id, inter.user.id, f"{titolo}\n\n{testo}", tipo, time.time())
        row = await self.bot.db.una("SELECT * FROM suggerimenti WHERE id=?", sid)
        msg = await ch.send(embed=self._embed(row, inter.user.display_name, inter.user.display_avatar.url), view=self._view(sid))
        await self.bot.db.esegui("UPDATE suggerimenti SET message_id=? WHERE id=?", msg.id, sid)
        try:
            await msg.create_thread(name=f"{'Bug' if tipo == 'bug' else 'Idea'} #{sid}: {titolo}"[:90])
        except discord.HTTPException:
            pass
        await inter.response.send_message(embed=stile.ok(f"Fatto! Il tuo {'bug' if tipo == 'bug' else 'suggerimento'} e' qui: {msg.jump_url}"), ephemeral=True)

    @commands.Cog.listener()
    async def on_interaction(self, inter: discord.Interaction):
        cid = (inter.data or {}).get("custom_id", "") if inter.type == discord.InteractionType.component else ""
        if not cid.startswith("sagra:sugg:"):
            return
        _, _, verso, sid = cid.split(":")
        row = await self.bot.db.una("SELECT * FROM suggerimenti WHERE id=?", int(sid))
        if row is None:
            return await inter.response.send_message(embed=stile.errore("Non trovo questo post."), ephemeral=True)
        su, giu = json.loads(row["voti_su"]), json.loads(row["voti_giu"])
        uid = inter.user.id
        if verso == "su":
            if uid in su: su.remove(uid)
            else: su.append(uid); giu = [x for x in giu if x != uid]
        else:
            if uid in giu: giu.remove(uid)
            else: giu.append(uid); su = [x for x in su if x != uid]
        await self.bot.db.esegui("UPDATE suggerimenti SET voti_su=?, voti_giu=? WHERE id=?", json.dumps(su), json.dumps(giu), row["id"])
        row = await self.bot.db.una("SELECT * FROM suggerimenti WHERE id=?", row["id"])
        autore = inter.guild.get_member(row["user_id"])
        await inter.response.edit_message(embed=self._embed(row, autore.display_name if autore else "Paesano",
                                                            autore.display_avatar.url if autore else None))

    @app_commands.command(name="suggerisci", description="Proponi un'idea per SAGRA (la community vota!)")
    @app_commands.guild_only()
    @app_commands.checks.cooldown(1, 60)
    async def suggerisci(self, inter: discord.Interaction):
        await inter.response.send_modal(ModuloSuggerimento(self))

    @app_commands.command(name="bug", description="Segnala un bug del gioco")
    @app_commands.guild_only()
    @app_commands.checks.cooldown(1, 60)
    async def bug(self, inter: discord.Interaction):
        await inter.response.send_modal(ModuloBug(self))

    @app_commands.command(name="stato", description="(staff) Cambia lo stato di un'idea o di un bug")
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.guild_only()
    @app_commands.choices(stato=[app_commands.Choice(name=f"{v[0]} {v[1]}", value=k) for k, v in STATI.items()])
    async def stato(self, inter: discord.Interaction, numero: int, stato: app_commands.Choice[str], nota: str = None):
        if not await e_staff(self.bot, inter.user):
            return await inter.response.send_message(embed=stile.errore("Solo lo staff."), ephemeral=True)
        row = await self.bot.db.una("SELECT * FROM suggerimenti WHERE id=? AND guild_id=?", numero, inter.guild_id)
        if row is None:
            return await inter.response.send_message(embed=stile.errore(f"Nessun post #{numero}."), ephemeral=True)
        await self.bot.db.esegui("UPDATE suggerimenti SET stato=? WHERE id=?", stato.value, numero)
        row = await self.bot.db.una("SELECT * FROM suggerimenti WHERE id=?", numero)
        ch = inter.guild.get_channel(row["channel_id"])
        autore = inter.guild.get_member(row["user_id"])
        if ch and row["message_id"]:
            try:
                m = await ch.fetch_message(row["message_id"])
                e = self._embed(row, autore.display_name if autore else "Paesano", autore.display_avatar.url if autore else None)
                if nota:
                    e.add_field(name=f"Nota dello staff ({inter.user.display_name})", value=nota[:1000], inline=False)
                await m.edit(embed=e)
            except discord.HTTPException:
                pass
        if autore:
            try:
                await autore.send(embed=stile.embed(f"Aggiornamento sul tuo post #{numero}", f"Nuovo stato: **{STATI[stato.value][0]} {STATI[stato.value][1]}**" +
                                                    (f"\nNota: {nota}" if nota else ""), STATI[stato.value][2]))
            except discord.HTTPException:
                pass
        await inter.response.send_message(embed=stile.ok(f"#{numero} → {stato.name}"), ephemeral=True)
        await log(self.bot, inter.guild, stile.embed("📝 Stato cambiato", f"#{numero} → {stato.name} da {inter.user.mention}", stile.BLU))

    @app_commands.command(name="top-idee", description="Le idee piu' votate dalla community")
    @app_commands.guild_only()
    async def top(self, inter: discord.Interaction):
        rows = await self.bot.db.tutte("SELECT * FROM suggerimenti WHERE guild_id=? AND tipo='idea' AND stato NOT IN ('rifiutato','duplicato','fatto')", inter.guild_id)
        rows = sorted(rows, key=lambda r: len(json.loads(r["voti_su"])) - len(json.loads(r["voti_giu"])), reverse=True)[:10]
        if not rows:
            return await inter.response.send_message(embed=stile.info("Ancora nessuna idea. Usa /suggerisci!"), ephemeral=True)
        righe = [f"**#{r['id']}** {r['testo'].split(chr(10))[0][:60]} — 👍 {len(json.loads(r['voti_su']))} 👎 {len(json.loads(r['voti_giu']))}" for r in rows]
        await inter.response.send_message(embed=stile.embed("🏆 Le idee piu' amate", "\n".join(righe)))


async def setup(bot):
    await bot.add_cog(Suggerimenti(bot))
