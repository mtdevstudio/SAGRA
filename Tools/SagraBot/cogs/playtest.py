"""PLAYTEST: candidatura con modulo -> lo staff accetta/rifiuta coi bottoni -> ruolo Playtester e DM.
/playtest annuncia: avvisa tutti i playtester di una nuova build."""
import time

import discord
from discord import app_commands
from discord.ext import commands

from core import stile
from core.util import canale, ruolo, e_staff, log


class ModuloCandidatura(discord.ui.Modal, title="🧪 Candidati ai playtest di SAGRA"):
    piattaforma = discord.ui.TextInput(label="Che PC hai? (scheda video, RAM)", max_length=150, placeholder="Es. RTX 3060, 16GB")
    disponibilita = discord.ui.TextInput(label="Quando puoi giocare?", max_length=150, placeholder="Es. sere in settimana, weekend")
    amici = discord.ui.TextInput(label="Hai amici con cui provarlo in co-op?", max_length=150, required=False)
    note = discord.ui.TextInput(label="Perche' vuoi provarlo? Giochi simili?", style=discord.TextStyle.paragraph, max_length=600, required=False)

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, inter: discord.Interaction):
        await self.cog.ricevi(inter, str(self.piattaforma), str(self.disponibilita), str(self.amici), str(self.note))


class Playtest(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def pubblica_pannello(self, ch):
        v = discord.ui.View(timeout=None)
        v.add_item(discord.ui.Button(label="Voglio fare il playtester!", emoji="🧪", style=discord.ButtonStyle.success, custom_id="sagra:playtest:candida"))
        e = stile.embed("🧪 Diventa playtester", "Vuoi provare SAGRA prima di tutti e aiutarci a renderlo piu' caotico (e meno buggato)?\n"
                        "Compila il modulo: se vieni scelto ricevi il ruolo **Playtester** e l'accesso alle build.", stile.VERDE)
        await ch.send(embed=e, view=v)

    @commands.Cog.listener()
    async def on_interaction(self, inter: discord.Interaction):
        cid = (inter.data or {}).get("custom_id", "") if inter.type == discord.InteractionType.component else ""
        if cid == "sagra:playtest:candida":
            r = await ruolo(self.bot, inter.guild, "playtester")
            if r and r in inter.user.roles:
                return await inter.response.send_message(embed=stile.info("Sei gia' playtester! 🧪"), ephemeral=True)
            gia = await self.bot.db.una("SELECT stato FROM playtest WHERE guild_id=? AND user_id=?", inter.guild_id, inter.user.id)
            if gia and gia["stato"] == "in attesa":
                return await inter.response.send_message(embed=stile.info("La tua candidatura e' gia' in valutazione, abbi pazienza!"), ephemeral=True)
            await inter.response.send_modal(ModuloCandidatura(self))
        elif cid.startswith("sagra:playtest:si:") or cid.startswith("sagra:playtest:no:"):
            await self.decidi(inter, cid.split(":")[2] == "si", int(cid.split(":")[3]))

    async def ricevi(self, inter, piattaforma, disponibilita, amici, note):
        await self.bot.db.esegui("INSERT OR REPLACE INTO playtest (guild_id, user_id, piattaforma, disponibilita, note, stato, ts) VALUES (?,?,?,?,?,?,?)",
                                 inter.guild_id, inter.user.id, piattaforma, disponibilita, f"{amici}\n{note}".strip(), "in attesa", time.time())
        await inter.response.send_message(embed=stile.ok("Candidatura inviata! Ti scriviamo appena la valutiamo 🧪"), ephemeral=True)
        ch = await canale(self.bot, inter.guild, "staff") or await canale(self.bot, inter.guild, "log")
        if ch is None:
            return
        e = stile.embed("🧪 Nuova candidatura playtest", f"{inter.user.mention} (`{inter.user.id}`)\nNel server da {stile.ts(inter.user.joined_at)}", stile.VERDE)
        e.set_thumbnail(url=inter.user.display_avatar.url)
        e.add_field(name="PC", value=piattaforma, inline=False)
        e.add_field(name="Disponibilita'", value=disponibilita, inline=False)
        if amici: e.add_field(name="Amici per il co-op", value=amici, inline=False)
        if note: e.add_field(name="Note", value=note[:1000], inline=False)
        v = discord.ui.View(timeout=None)
        v.add_item(discord.ui.Button(label="Accetta", emoji="✅", style=discord.ButtonStyle.success, custom_id=f"sagra:playtest:si:{inter.user.id}"))
        v.add_item(discord.ui.Button(label="Rifiuta", emoji="✖️", style=discord.ButtonStyle.danger, custom_id=f"sagra:playtest:no:{inter.user.id}"))
        await ch.send(embed=e, view=v)

    async def decidi(self, inter: discord.Interaction, accetta: bool, uid: int):
        if not await e_staff(self.bot, inter.user):
            return await inter.response.send_message(embed=stile.errore("Solo lo staff."), ephemeral=True)
        m = inter.guild.get_member(uid)
        await self.bot.db.esegui("UPDATE playtest SET stato=? WHERE guild_id=? AND user_id=?", "accettato" if accetta else "rifiutato", inter.guild_id, uid)
        r = await ruolo(self.bot, inter.guild, "playtester")
        if m and accetta and r:
            try:
                await m.add_roles(r, reason=f"Playtest accettato da {inter.user}")
            except discord.HTTPException:
                pass
        if m:
            try:
                await m.send(embed=stile.embed("🧪 Playtest SAGRA",
                                               "Sei stato **accettato** come playtester! Trovi le build nella categoria Playtest. Grazie! 🍲" if accetta else
                                               "Per questa volta non ci sono posti, ma terremo a mente la tua candidatura. Grazie! 🙏",
                                               stile.VERDE if accetta else stile.GRIGIO))
            except discord.HTTPException:
                pass
        e = inter.message.embeds[0] if inter.message.embeds else stile.embed("Candidatura")
        e.colour = stile.VERDE if accetta else stile.ROSSO
        e.add_field(name="Esito", value=f"{'✅ Accettato' if accetta else '✖️ Rifiutato'} da {inter.user.mention}", inline=False)
        await inter.response.edit_message(embed=e, view=None)
        await log(self.bot, inter.guild, stile.embed("🧪 Playtest", f"<@{uid}> {'accettato' if accetta else 'rifiutato'} da {inter.user.mention}"))

    gruppo = app_commands.Group(name="playtest", description="Playtest di SAGRA", guild_only=True)

    @gruppo.command(name="pannello", description="(staff) Pubblica il pannello delle candidature qui")
    @app_commands.default_permissions(manage_guild=True)
    async def pannello(self, inter: discord.Interaction):
        if not await e_staff(self.bot, inter.user):
            return await inter.response.send_message(embed=stile.errore("Solo lo staff."), ephemeral=True)
        await self.pubblica_pannello(inter.channel)
        await inter.response.send_message(embed=stile.ok("Pannello pubblicato."), ephemeral=True)

    @gruppo.command(name="annuncia", description="(staff) Avvisa tutti i playtester di una nuova build")
    @app_commands.default_permissions(manage_guild=True)
    async def annuncia(self, inter: discord.Interaction, versione: str, link: str, novita: str, dm: bool = False):
        if not await e_staff(self.bot, inter.user):
            return await inter.response.send_message(embed=stile.errore("Solo lo staff."), ephemeral=True)
        r = await ruolo(self.bot, inter.guild, "playtester")
        e = stile.embed(f"📦 Nuova build: {versione}", novita.replace("\\n", "\n"), stile.VERDE)
        e.add_field(name="Scarica", value=link)
        e.set_footer(text="Giocate, rompete tutto e scrivete il feedback!")
        await inter.response.send_message(content=r.mention if r else None, embed=e,
                                          allowed_mentions=discord.AllowedMentions(roles=True))
        if dm and r:
            inviati = 0
            for m in r.members:
                try:
                    await m.send(embed=e); inviati += 1
                except discord.HTTPException:
                    pass
            await inter.followup.send(embed=stile.ok(f"DM inviati a {inviati} playtester."), ephemeral=True)

    @gruppo.command(name="lista", description="(staff) Candidature in attesa")
    @app_commands.default_permissions(manage_guild=True)
    async def lista(self, inter: discord.Interaction):
        rows = await self.bot.db.tutte("SELECT * FROM playtest WHERE guild_id=? ORDER BY ts DESC LIMIT 25", inter.guild_id)
        if not rows:
            return await inter.response.send_message(embed=stile.info("Nessuna candidatura."), ephemeral=True)
        righe = [f"<@{r['user_id']}> — **{r['stato']}** — {r['piattaforma'][:40]} ({stile.ts(r['ts'])})" for r in rows]
        await inter.response.send_message(embed=stile.embed("🧪 Candidature", "\n".join(righe)), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Playtest(bot))
