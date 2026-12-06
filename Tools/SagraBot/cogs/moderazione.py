"""Moderazione: ban, kick, timeout, warn (con punizioni automatiche), pulizia, slowmode, blocco canali."""
import time
from datetime import timedelta

import discord
from discord import app_commands
from discord.ext import commands

from core import stile
from core.util import log, solo_staff


def sopra(mod: discord.Member, bersaglio: discord.Member) -> bool:
    """Lo staff puo' agire solo su chi ha ruoli piu' bassi."""
    if mod.guild.owner_id == mod.id:
        return True
    return mod.top_role > bersaglio.top_role


class Moderazione(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def _controlla(self, inter: discord.Interaction, utente: discord.Member) -> bool:
        if utente.id == inter.user.id:
            await inter.response.send_message(embed=stile.errore("Non puoi farlo a te stesso 😅"), ephemeral=True); return False
        if utente.id == self.bot.user.id:
            await inter.response.send_message(embed=stile.errore("Su di me? Che cattiveria."), ephemeral=True); return False
        if isinstance(inter.user, discord.Member) and not sopra(inter.user, utente):
            await inter.response.send_message(embed=stile.errore("Ha un ruolo uguale o piu' alto del tuo."), ephemeral=True); return False
        if utente.top_role >= inter.guild.me.top_role:
            await inter.response.send_message(embed=stile.errore("Il suo ruolo e' sopra il mio: spostami piu' in alto nei ruoli."), ephemeral=True); return False
        return True

    async def _registra(self, inter, azione: str, utente, motivo: str, colore=stile.ROSSO, extra: str = ""):
        e = stile.embed(f"🔨 {azione}", colore=colore)
        e.add_field(name="Utente", value=f"{utente.mention} (`{utente.id}`)")
        e.add_field(name="Staff", value=inter.user.mention)
        e.add_field(name="Motivo", value=motivo or "—", inline=False)
        if extra:
            e.add_field(name="Dettagli", value=extra, inline=False)
        e.timestamp = stile.adesso()
        await log(self.bot, inter.guild, e)

    async def _dm(self, utente, testo: str):
        try:
            await utente.send(embed=stile.embed("Avviso dalla SAGRA", testo, colore=stile.ARANCIO))
        except discord.HTTPException:
            pass

    @app_commands.command(name="ban", description="Banna un utente")
    @app_commands.default_permissions(ban_members=True)
    @app_commands.describe(cancella_giorni="Quanti giorni di messaggi cancellare (0-7)")
    @app_commands.guild_only()
    async def ban(self, inter: discord.Interaction, utente: discord.Member, motivo: str = None,
                  cancella_giorni: app_commands.Range[int, 0, 7] = 0):
        if not await self._controlla(inter, utente): return
        await self._dm(utente, f"Sei stato bannato da **{inter.guild.name}**.\nMotivo: {motivo or '—'}")
        await utente.ban(reason=f"{inter.user}: {motivo}", delete_message_seconds=cancella_giorni * 86400)
        await inter.response.send_message(embed=stile.ok(f"{utente} bannato. Addio dalla sagra 👋"))
        await self._registra(inter, "Ban", utente, motivo)

    @app_commands.command(name="unban", description="Togli il ban (serve l'ID dell'utente)")
    @app_commands.default_permissions(ban_members=True)
    @app_commands.guild_only()
    async def unban(self, inter: discord.Interaction, id_utente: str, motivo: str = None):
        try:
            u = await self.bot.fetch_user(int(id_utente))
            await inter.guild.unban(u, reason=f"{inter.user}: {motivo}")
        except (ValueError, discord.NotFound):
            return await inter.response.send_message(embed=stile.errore("Utente non trovato o non bannato."), ephemeral=True)
        await inter.response.send_message(embed=stile.ok(f"{u} sbannato."))
        await self._registra(inter, "Unban", u, motivo, stile.VERDE)

    @app_commands.command(name="kick", description="Butta fuori un utente")
    @app_commands.default_permissions(kick_members=True)
    @app_commands.guild_only()
    async def kick(self, inter: discord.Interaction, utente: discord.Member, motivo: str = None):
        if not await self._controlla(inter, utente): return
        await self._dm(utente, f"Sei stato espulso da **{inter.guild.name}**.\nMotivo: {motivo or '—'}")
        await utente.kick(reason=f"{inter.user}: {motivo}")
        await inter.response.send_message(embed=stile.ok(f"{utente} espulso dalla piazza."))
        await self._registra(inter, "Kick", utente, motivo)

    @app_commands.command(name="timeout", description="Silenzia un utente per un po' (es. 10m, 2h, 1g)")
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    async def timeout(self, inter: discord.Interaction, utente: discord.Member, durata: str, motivo: str = None):
        if not await self._controlla(inter, utente): return
        sec = stile.durata(durata)
        if not sec or sec > 28 * 86400:
            return await inter.response.send_message(embed=stile.errore("Durata non valida (max 28g). Esempi: 10m, 2h, 1g"), ephemeral=True)
        await utente.timeout(timedelta(seconds=sec), reason=f"{inter.user}: {motivo}")
        await inter.response.send_message(embed=stile.ok(f"{utente.mention} in castigo per **{stile.formatta_durata(sec)}** 🤐"))
        await self._registra(inter, "Timeout", utente, motivo, stile.ARANCIO, stile.formatta_durata(sec))

    @app_commands.command(name="untimeout", description="Toglie il silenzio")
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    async def untimeout(self, inter: discord.Interaction, utente: discord.Member):
        await utente.timeout(None, reason=str(inter.user))
        await inter.response.send_message(embed=stile.ok(f"{utente.mention} puo' parlare di nuovo."))
        await self._registra(inter, "Fine timeout", utente, None, stile.VERDE)

    # ---------------------------------------------------------------- warn
    @app_commands.command(name="warn", description="Ammonisci un utente (3 warn = timeout 1h, 5 = kick)")
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    async def warn(self, inter: discord.Interaction, utente: discord.Member, motivo: str):
        if not await self._controlla(inter, utente): return
        await self.aggiungi_warn(inter.guild, utente, inter.user, motivo)
        n = len(await self.bot.db.tutte("SELECT id FROM warns WHERE guild_id=? AND user_id=?", inter.guild_id, utente.id))
        await inter.response.send_message(embed=stile.embed("⚠️ Ammonizione", f"{utente.mention} ha ricevuto un warn.\n**Motivo:** {motivo}\n**Totale:** {n}", stile.ARANCIO))
        await self._registra(inter, f"Warn #{n}", utente, motivo, stile.ARANCIO)

    async def aggiungi_warn(self, guild: discord.Guild, utente: discord.Member, mod, motivo: str):
        """Usata anche dall'automod. Applica le punizioni a scaglioni."""
        await self.bot.db.esegui("INSERT INTO warns (guild_id, user_id, mod_id, motivo, ts) VALUES (?,?,?,?,?)",
                                 guild.id, utente.id, mod.id, motivo, time.time())
        n = len(await self.bot.db.tutte("SELECT id FROM warns WHERE guild_id=? AND user_id=?", guild.id, utente.id))
        await self._dm(utente, f"Hai ricevuto un'ammonizione su **{guild.name}** (totale {n}).\nMotivo: {motivo}")
        soglia_to = await self.bot.db.get(guild.id, "warn_timeout", 3)
        soglia_kick = await self.bot.db.get(guild.id, "warn_kick", 5)
        try:
            if n == soglia_kick:
                await utente.kick(reason=f"{n} ammonizioni")
            elif n == soglia_to:
                await utente.timeout(timedelta(hours=1), reason=f"{n} ammonizioni")
        except discord.HTTPException:
            pass
        return n

    @app_commands.command(name="warns", description="Vedi le ammonizioni di un utente")
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    async def warns(self, inter: discord.Interaction, utente: discord.Member):
        rows = await self.bot.db.tutte("SELECT * FROM warns WHERE guild_id=? AND user_id=? ORDER BY ts DESC LIMIT 15",
                                       inter.guild_id, utente.id)
        if not rows:
            return await inter.response.send_message(embed=stile.ok(f"{utente.display_name} e' un santo: nessun warn."), ephemeral=True)
        righe = [f"`#{r['id']}` {stile.ts(r['ts'])} — {r['motivo']} (da <@{r['mod_id']}>)" for r in rows]
        await inter.response.send_message(embed=stile.embed(f"⚠️ Warn di {utente.display_name} ({len(rows)})", "\n".join(righe), stile.ARANCIO), ephemeral=True)

    @app_commands.command(name="togliwarn", description="Cancella un warn (numero dalla lista /warns) o tutti")
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    async def togliwarn(self, inter: discord.Interaction, utente: discord.Member, numero: int = None):
        if numero is None:
            await self.bot.db.esegui("DELETE FROM warns WHERE guild_id=? AND user_id=?", inter.guild_id, utente.id)
            return await inter.response.send_message(embed=stile.ok(f"Tutti i warn di {utente.mention} cancellati."), ephemeral=True)
        await self.bot.db.esegui("DELETE FROM warns WHERE id=? AND guild_id=? AND user_id=?", numero, inter.guild_id, utente.id)
        await inter.response.send_message(embed=stile.ok(f"Warn #{numero} cancellato."), ephemeral=True)

    # ---------------------------------------------------------------- canali
    @app_commands.command(name="pulisci", description="Cancella gli ultimi messaggi (anche solo di un utente)")
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.guild_only()
    async def pulisci(self, inter: discord.Interaction, quanti: app_commands.Range[int, 1, 500], utente: discord.Member = None,
                      contiene: str = None):
        await inter.response.defer(ephemeral=True)

        def filtro(m: discord.Message):
            if utente and m.author.id != utente.id: return False
            if contiene and contiene.lower() not in m.content.lower(): return False
            return not m.pinned
        tolti = await inter.channel.purge(limit=quanti, check=filtro, reason=str(inter.user))
        await inter.followup.send(embed=stile.ok(f"Spazzato via {len(tolti)} messaggi 🧹"), ephemeral=True)
        await self._registra(inter, "Pulizia", inter.user, f"{len(tolti)} messaggi in {inter.channel.mention}", stile.GRIGIO)

    @app_commands.command(name="slowmode", description="Imposta la modalita' lenta (0 = off). Es: 10s, 1m")
    @app_commands.default_permissions(manage_channels=True)
    @app_commands.guild_only()
    async def slowmode(self, inter: discord.Interaction, durata: str = "0"):
        sec = 0 if durata.strip() == "0" else (stile.durata(durata) or 0)
        sec = min(sec, 21600)
        await inter.channel.edit(slowmode_delay=sec)
        await inter.response.send_message(embed=stile.ok(f"Modalita' lenta: **{stile.formatta_durata(sec) if sec else 'off'}**"))

    @app_commands.command(name="blocca", description="Blocca il canale (nessuno scrive tranne lo staff)")
    @app_commands.default_permissions(manage_channels=True)
    @app_commands.guild_only()
    async def blocca(self, inter: discord.Interaction, motivo: str = None):
        ow = inter.channel.overwrites_for(inter.guild.default_role)
        ow.send_messages = False
        await inter.channel.set_permissions(inter.guild.default_role, overwrite=ow, reason=str(inter.user))
        await inter.response.send_message(embed=stile.embed("🔒 Canale bloccato", motivo or "Torniamo subito.", stile.ARANCIO))

    @app_commands.command(name="sblocca", description="Sblocca il canale")
    @app_commands.default_permissions(manage_channels=True)
    @app_commands.guild_only()
    async def sblocca(self, inter: discord.Interaction):
        ow = inter.channel.overwrites_for(inter.guild.default_role)
        ow.send_messages = None
        await inter.channel.set_permissions(inter.guild.default_role, overwrite=ow, reason=str(inter.user))
        await inter.response.send_message(embed=stile.ok("🔓 Canale sbloccato, si riparte!"))

    @app_commands.command(name="soprannome", description="Cambia il soprannome di un utente")
    @app_commands.default_permissions(manage_nicknames=True)
    @app_commands.guild_only()
    async def soprannome(self, inter: discord.Interaction, utente: discord.Member, nome: str = None):
        if not await self._controlla(inter, utente): return
        await utente.edit(nick=nome)
        await inter.response.send_message(embed=stile.ok(f"Soprannome di {utente.mention}: **{nome or 'originale'}**"), ephemeral=True)

    @app_commands.command(name="ruolo-dai", description="Dai o togli un ruolo a un utente")
    @app_commands.default_permissions(manage_roles=True)
    @app_commands.guild_only()
    async def ruolo_dai(self, inter: discord.Interaction, utente: discord.Member, ruolo: discord.Role):
        if ruolo >= inter.guild.me.top_role:
            return await inter.response.send_message(embed=stile.errore("Quel ruolo e' sopra il mio."), ephemeral=True)
        if isinstance(inter.user, discord.Member) and ruolo >= inter.user.top_role and inter.guild.owner_id != inter.user.id:
            return await inter.response.send_message(embed=stile.errore("Quel ruolo e' sopra il tuo."), ephemeral=True)
        if ruolo in utente.roles:
            await utente.remove_roles(ruolo, reason=str(inter.user))
            await inter.response.send_message(embed=stile.ok(f"Tolto {ruolo.mention} a {utente.mention}"), ephemeral=True)
        else:
            await utente.add_roles(ruolo, reason=str(inter.user))
            await inter.response.send_message(embed=stile.ok(f"Dato {ruolo.mention} a {utente.mention}"), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Moderazione(bot))
