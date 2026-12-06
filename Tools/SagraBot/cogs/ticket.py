"""TICKET: pannello con bottoni (Supporto, Bug, Collaborazioni) -> canale privato utente+staff.
Chiusura col bottone: trascrizione .txt nel log e in DM all'utente."""
import io
import time

import discord
from discord import app_commands
from discord.ext import commands

from core import stile
from core.util import canale, ruolo, log, e_staff

TIPI = {
    "supporto": ("🆘", "Supporto", "Problemi col gioco, domande, aiuto"),
    "bug": ("🐞", "Bug grave", "Crash, salvataggi persi, cose che bloccano"),
    "collab": ("🤝", "Collaborazioni", "Streamer, creator, stampa, publisher"),
}


class Ticket(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def pubblica_pannello(self, ch):
        v = discord.ui.View(timeout=None)
        for k, (emo, nome, _) in TIPI.items():
            v.add_item(discord.ui.Button(label=nome, emoji=emo, style=discord.ButtonStyle.primary, custom_id=f"sagra:ticket:apri:{k}"))
        e = stile.embed("🎫 Serve una mano?", "Apri un ticket: si crea un canale privato dove parli solo con lo staff.\n\n" +
                        "\n".join(f"{emo} **{nome}** — {desc}" for emo, nome, desc in TIPI.values()))
        await ch.send(embed=e, view=v)

    @commands.Cog.listener()
    async def on_interaction(self, inter: discord.Interaction):
        cid = (inter.data or {}).get("custom_id", "") if inter.type == discord.InteractionType.component else ""
        if cid.startswith("sagra:ticket:apri:"):
            await self.apri(inter, cid.split(":")[3])
        elif cid == "sagra:ticket:chiudi":
            await self.chiudi(inter)
        elif cid == "sagra:ticket:prendi":
            if not await e_staff(self.bot, inter.user):
                return await inter.response.send_message(embed=stile.errore("Solo lo staff."), ephemeral=True)
            await inter.response.send_message(embed=stile.info(f"🙋 {inter.user.mention} si occupa di questo ticket."))

    async def apri(self, inter: discord.Interaction, tipo: str):
        g = inter.guild
        gia = await self.bot.db.una("SELECT channel_id FROM ticket WHERE guild_id=? AND user_id=? AND aperto=1", g.id, inter.user.id)
        if gia and g.get_channel(gia["channel_id"]):
            return await inter.response.send_message(embed=stile.errore(f"Hai gia' un ticket aperto: <#{gia['channel_id']}>"), ephemeral=True)
        await inter.response.defer(ephemeral=True)
        cat = await canale(self.bot, g, "categoria_ticket")
        staff = await ruolo(self.bot, g, "staff")
        V = discord.PermissionOverwrite
        ow = {g.default_role: V(view_channel=False),
              inter.user: V(view_channel=True, send_messages=True, attach_files=True, read_message_history=True),
              g.me: V(view_channel=True, send_messages=True, manage_channels=True)}
        if staff:
            ow[staff] = V(view_channel=True, send_messages=True, read_message_history=True)
        n = (await self.bot.db.una("SELECT COUNT(*) AS c FROM ticket WHERE guild_id=?", g.id))["c"] + 1
        emo, nome, _ = TIPI.get(tipo, TIPI["supporto"])
        ch = await g.create_text_channel(f"{emo}・{tipo}-{n:03d}", category=cat if isinstance(cat, discord.CategoryChannel) else None,
                                         overwrites=ow, topic=f"Ticket di {inter.user} ({inter.user.id})")
        await self.bot.db.esegui("INSERT INTO ticket (channel_id, guild_id, user_id, tipo, creato, numero) VALUES (?,?,?,?,?,?)",
                                 ch.id, g.id, inter.user.id, tipo, time.time(), n)
        v = discord.ui.View(timeout=None)
        v.add_item(discord.ui.Button(label="Chiudi", emoji="🔒", style=discord.ButtonStyle.danger, custom_id="sagra:ticket:chiudi"))
        v.add_item(discord.ui.Button(label="Me ne occupo io", emoji="🙋", style=discord.ButtonStyle.secondary, custom_id="sagra:ticket:prendi"))
        e = stile.embed(f"{emo} {nome} #{n:03d}", f"Ciao {inter.user.mention}! Spiega qui il problema con piu' dettagli possibile "
                        "(cosa stavi facendo, screenshot, versione del gioco). Lo staff ti risponde appena possibile.")
        await ch.send(content=f"{inter.user.mention} {staff.mention if staff else ''}", embed=e, view=v)
        await inter.followup.send(embed=stile.ok(f"Ticket aperto: {ch.mention}"), ephemeral=True)
        await log(self.bot, g, stile.embed("🎫 Ticket aperto", f"{ch.mention} da {inter.user.mention} ({nome})", stile.BLU))

    async def chiudi(self, inter: discord.Interaction, motivo: str = None):
        row = await self.bot.db.una("SELECT * FROM ticket WHERE channel_id=?", inter.channel_id)
        if row is None:
            return await inter.response.send_message(embed=stile.errore("Questo non e' un ticket."), ephemeral=True)
        if inter.user.id != row["user_id"] and not await e_staff(self.bot, inter.user):
            return await inter.response.send_message(embed=stile.errore("Puo' chiuderlo solo chi l'ha aperto o lo staff."), ephemeral=True)
        await inter.response.send_message(embed=stile.info("🔒 Chiudo il ticket e salvo la trascrizione..."))
        righe = [f"Ticket #{row['numero']:03d} ({row['tipo']}) - {inter.channel.name}", f"Chiuso da {inter.user} - motivo: {motivo or '-'}", ""]
        async for m in inter.channel.history(limit=1000, oldest_first=True):
            t = m.created_at.strftime("%d/%m/%Y %H:%M")
            testo = m.content or ""
            if m.embeds:
                testo += " " + " | ".join((e.title or "") + " " + (e.description or "") for e in m.embeds)
            if m.attachments:
                testo += " " + " ".join(a.url for a in m.attachments)
            righe.append(f"[{t}] {m.author}: {testo}")
        dati = "\n".join(righe).encode("utf-8")
        await self.bot.db.esegui("UPDATE ticket SET aperto=0 WHERE channel_id=?", inter.channel_id)
        await log(self.bot, inter.guild, stile.embed("🎫 Ticket chiuso", f"#{inter.channel.name} da {inter.user.mention}", stile.GRIGIO),
                  file=discord.File(io.BytesIO(dati), filename=f"ticket-{row['numero']:03d}.txt"))
        utente = inter.guild.get_member(row["user_id"])
        if utente:
            try:
                await utente.send(embed=stile.embed("🎫 Il tuo ticket e' stato chiuso", f"Server: **{inter.guild.name}**\nEcco la trascrizione."),
                                  file=discord.File(io.BytesIO(dati), filename=f"ticket-{row['numero']:03d}.txt"))
            except discord.HTTPException:
                pass
        try:
            await inter.channel.delete(reason=f"Ticket chiuso da {inter.user}")
        except discord.HTTPException:
            pass

    gruppo = app_commands.Group(name="ticket", description="Gestione ticket", guild_only=True)

    @gruppo.command(name="pannello", description="Pubblica il pannello dei ticket qui (staff)")
    @app_commands.default_permissions(manage_guild=True)
    async def pannello(self, inter: discord.Interaction):
        if not await e_staff(self.bot, inter.user):
            return await inter.response.send_message(embed=stile.errore("Solo lo staff."), ephemeral=True)
        await self.pubblica_pannello(inter.channel)
        await inter.response.send_message(embed=stile.ok("Pannello ticket pubblicato."), ephemeral=True)

    @gruppo.command(name="chiudi", description="Chiudi questo ticket")
    async def chiudi_cmd(self, inter: discord.Interaction, motivo: str = None):
        await self.chiudi(inter, motivo)

    @gruppo.command(name="aggiungi", description="Aggiungi qualcuno a questo ticket")
    async def aggiungi(self, inter: discord.Interaction, utente: discord.Member):
        if not await e_staff(self.bot, inter.user) or not await self.bot.db.una("SELECT 1 FROM ticket WHERE channel_id=?", inter.channel_id):
            return await inter.response.send_message(embed=stile.errore("Solo lo staff, dentro un ticket."), ephemeral=True)
        await inter.channel.set_permissions(utente, view_channel=True, send_messages=True, read_message_history=True)
        await inter.response.send_message(embed=stile.ok(f"{utente.mention} aggiunto al ticket."))

    @gruppo.command(name="togli", description="Togli qualcuno da questo ticket")
    async def togli(self, inter: discord.Interaction, utente: discord.Member):
        if not await e_staff(self.bot, inter.user) or not await self.bot.db.una("SELECT 1 FROM ticket WHERE channel_id=?", inter.channel_id):
            return await inter.response.send_message(embed=stile.errore("Solo lo staff, dentro un ticket."), ephemeral=True)
        await inter.channel.set_permissions(utente, overwrite=None)
        await inter.response.send_message(embed=stile.ok(f"{utente.mention} tolto dal ticket."))


async def setup(bot):
    await bot.add_cog(Ticket(bot))
