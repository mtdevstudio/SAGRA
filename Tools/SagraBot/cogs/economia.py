"""ECONOMIA della sagra: monete 🪙 con /daily, /lavora, /scommetti, /ruba, /regala e un negozio di ruoli."""
import random
import time

import discord
from discord import app_commands
from discord.ext import commands

from core import stile

LAVORI = [
    ("hai girato il calderone per tre ore senza fermarti", 40, 90),
    ("hai pelato 200 patate (e un dito, ma non diciamolo)", 30, 80),
    ("hai spento un incendio allo spiedo col secchio del pozzo", 60, 120),
    ("hai servito il sovrano senza farlo arrabbiare", 80, 150),
    ("hai lavato le ciotole al fiume", 20, 60),
    ("hai rincorso il cane che aveva rubato un arrosto", 50, 110),
    ("hai suonato il tamburello per attirare clienti", 25, 70),
    ("hai tagliato cipolle piangendo come un bambino", 35, 85),
    ("hai fatto da cavia per la Sbobba della casa", 10, 200),
    ("hai montato le bandierine sopra la piazza", 30, 75),
]
FALLIMENTI_FURTO = ["il fornaio ti ha visto e ti ha inseguito col mattarello",
                    "sei scivolato su una cipolla per terra",
                    "il sovrano ti ha fatto mettere alla gogna",
                    "il cane della sagra ti ha morso il sedere"]


class Economia(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def riga(self, gid, uid):
        r = await self.bot.db.una("SELECT * FROM economia WHERE guild_id=? AND user_id=?", gid, uid)
        if r is None:
            await self.bot.db.esegui("INSERT INTO economia (guild_id, user_id) VALUES (?,?)", gid, uid)
            r = await self.bot.db.una("SELECT * FROM economia WHERE guild_id=? AND user_id=?", gid, uid)
        return r

    async def aggiungi(self, gid, uid, quanto: int) -> int:
        await self.riga(gid, uid)
        await self.bot.db.esegui("UPDATE economia SET monete=MAX(0, monete+?) WHERE guild_id=? AND user_id=?", quanto, gid, uid)
        return (await self.riga(gid, uid))["monete"]

    @app_commands.command(name="portafoglio", description="Quante monete hai (o ha qualcuno)")
    @app_commands.guild_only()
    async def portafoglio(self, inter: discord.Interaction, utente: discord.Member = None):
        u = utente or inter.user
        r = await self.riga(inter.guild_id, u.id)
        e = stile.embed(f"🪙 Borsello di {u.display_name}", f"**{r['monete']}** monete", stile.ORO)
        e.add_field(name="Serie di /daily", value=f"🔥 {r['serie_daily']} giorni")
        e.set_thumbnail(url=u.display_avatar.url)
        await inter.response.send_message(embed=e)

    @app_commands.command(name="daily", description="Ritira la paga del giorno (piu' giorni di fila = di piu')")
    @app_commands.guild_only()
    async def daily(self, inter: discord.Interaction):
        r = await self.riga(inter.guild_id, inter.user.id)
        ora = time.time()
        if ora - r["ultimo_daily"] < 20 * 3600:
            return await inter.response.send_message(embed=stile.errore(f"Hai gia' ritirato oggi! Torna {stile.ts(r['ultimo_daily'] + 20 * 3600)}"), ephemeral=True)
        serie = r["serie_daily"] + 1 if ora - r["ultimo_daily"] < 48 * 3600 else 1
        paga = 100 + min(serie, 30) * 15
        await self.bot.db.esegui("UPDATE economia SET ultimo_daily=?, serie_daily=? WHERE guild_id=? AND user_id=?", ora, serie, inter.guild_id, inter.user.id)
        tot = await self.aggiungi(inter.guild_id, inter.user.id, paga)
        await inter.response.send_message(embed=stile.embed("💰 Paga del giorno", f"+**{paga}** 🪙 (serie 🔥 {serie})\nOra hai **{tot}** monete.", stile.VERDE))

    @app_commands.command(name="lavora", description="Fai un turno alla bancarella (ogni ora)")
    @app_commands.guild_only()
    async def lavora(self, inter: discord.Interaction):
        r = await self.riga(inter.guild_id, inter.user.id)
        if time.time() - r["ultimo_lavoro"] < 3600:
            return await inter.response.send_message(embed=stile.errore(f"Sei stanco morto. Torna al lavoro {stile.ts(r['ultimo_lavoro'] + 3600)}"), ephemeral=True)
        cosa, a, b = random.choice(LAVORI)
        paga = random.randint(a, b)
        await self.bot.db.esegui("UPDATE economia SET ultimo_lavoro=? WHERE guild_id=? AND user_id=?", time.time(), inter.guild_id, inter.user.id)
        tot = await self.aggiungi(inter.guild_id, inter.user.id, paga)
        await inter.response.send_message(embed=stile.embed("🧑‍🍳 Turno finito", f"{inter.user.mention}, {cosa}.\nPaga: **{paga}** 🪙 · Totale: **{tot}**", stile.ARANCIO))

    @app_commands.command(name="regala", description="Regala monete a un altro paesano")
    @app_commands.guild_only()
    async def regala(self, inter: discord.Interaction, utente: discord.Member, quanto: app_commands.Range[int, 1, 1_000_000]):
        if utente.bot or utente.id == inter.user.id:
            return await inter.response.send_message(embed=stile.errore("Scegli un altro paesano."), ephemeral=True)
        r = await self.riga(inter.guild_id, inter.user.id)
        if r["monete"] < quanto:
            return await inter.response.send_message(embed=stile.errore(f"Hai solo {r['monete']} monete."), ephemeral=True)
        await self.aggiungi(inter.guild_id, inter.user.id, -quanto)
        await self.aggiungi(inter.guild_id, utente.id, quanto)
        await inter.response.send_message(embed=stile.ok(f"{inter.user.mention} ha regalato **{quanto}** 🪙 a {utente.mention}. Che cuore!"))

    @app_commands.command(name="scommetti", description="Testa o croce: raddoppi o perdi tutto")
    @app_commands.guild_only()
    @app_commands.choices(scelta=[app_commands.Choice(name="🪙 Testa", value="testa"), app_commands.Choice(name="🍲 Croce", value="croce")])
    async def scommetti(self, inter: discord.Interaction, quanto: app_commands.Range[int, 10, 100_000], scelta: app_commands.Choice[str]):
        r = await self.riga(inter.guild_id, inter.user.id)
        if r["monete"] < quanto:
            return await inter.response.send_message(embed=stile.errore(f"Hai solo {r['monete']} monete."), ephemeral=True)
        esce = random.choice(["testa", "croce"])
        vinto = esce == scelta.value
        tot = await self.aggiungi(inter.guild_id, inter.user.id, quanto if vinto else -quanto)
        await inter.response.send_message(embed=stile.embed("🪙 Testa o croce...", f"E' uscito **{esce}**! " +
                                                            (f"Hai vinto **{quanto}** 🪙" if vinto else f"Hai perso **{quanto}** 🪙") + f"\nTotale: **{tot}**",
                                                            stile.VERDE if vinto else stile.ROSSO))

    @app_commands.command(name="ruba", description="Prova a rubare monete a qualcuno (rischioso! ogni 2 ore)")
    @app_commands.guild_only()
    async def ruba(self, inter: discord.Interaction, vittima: discord.Member):
        if vittima.bot or vittima.id == inter.user.id:
            return await inter.response.send_message(embed=stile.errore("Scegli una vittima vera."), ephemeral=True)
        r = await self.riga(inter.guild_id, inter.user.id)
        if time.time() - r["ultimo_furto"] < 7200:
            return await inter.response.send_message(embed=stile.errore(f"Le guardie ti tengono d'occhio. Riprova {stile.ts(r['ultimo_furto'] + 7200)}"), ephemeral=True)
        v = await self.riga(inter.guild_id, vittima.id)
        if v["monete"] < 50:
            return await inter.response.send_message(embed=stile.errore("Quel poveretto non ha neanche 50 monete. Abbi pieta'."), ephemeral=True)
        await self.bot.db.esegui("UPDATE economia SET ultimo_furto=? WHERE guild_id=? AND user_id=?", time.time(), inter.guild_id, inter.user.id)
        if random.random() < 0.4:
            bottino = random.randint(10, max(11, v["monete"] // 5))
            await self.aggiungi(inter.guild_id, vittima.id, -bottino)
            await self.aggiungi(inter.guild_id, inter.user.id, bottino)
            await inter.response.send_message(embed=stile.embed("🦹 Colpo riuscito!", f"{inter.user.mention} ha sfilato **{bottino}** 🪙 dal borsello di {vittima.mention}!", stile.VERDE))
        else:
            multa = min(r["monete"], random.randint(30, 120))
            await self.aggiungi(inter.guild_id, inter.user.id, -multa)
            await self.aggiungi(inter.guild_id, vittima.id, multa // 2)
            await inter.response.send_message(embed=stile.embed("🚨 Beccato!", f"{inter.user.mention}, {random.choice(FALLIMENTI_FURTO)}. Multa: **{multa}** 🪙 "
                                                                f"(meta' va a {vittima.mention} come risarcimento)", stile.ROSSO))

    # ---------------------------------------------------------------- negozio
    @app_commands.command(name="negozio", description="Cosa si puo' comprare con le monete")
    @app_commands.guild_only()
    async def negozio(self, inter: discord.Interaction):
        rows = await self.bot.db.tutte("SELECT * FROM negozio WHERE guild_id=? ORDER BY prezzo", inter.guild_id)
        if not rows:
            return await inter.response.send_message(embed=stile.info("La bottega e' vuota. Lo staff puo' aggiungere oggetti con /bottega aggiungi."), ephemeral=True)
        righe = [f"`#{r['id']}` **{r['nome']}** — {r['prezzo']} 🪙" + (f" · dà <@&{r['ruolo_id']}>" if r["ruolo_id"] else "") +
                 (f"\n   *{r['descrizione']}*" if r["descrizione"] else "") for r in rows]
        await inter.response.send_message(embed=stile.embed("🏪 La bottega della sagra", "\n".join(righe) + "\n\nCompra con `/compra numero`"))

    @app_commands.command(name="compra", description="Compra un oggetto della bottega")
    @app_commands.guild_only()
    async def compra(self, inter: discord.Interaction, numero: int):
        it = await self.bot.db.una("SELECT * FROM negozio WHERE id=? AND guild_id=?", numero, inter.guild_id)
        if it is None:
            return await inter.response.send_message(embed=stile.errore("Oggetto non trovato. Guarda /negozio"), ephemeral=True)
        r = await self.riga(inter.guild_id, inter.user.id)
        if r["monete"] < it["prezzo"]:
            return await inter.response.send_message(embed=stile.errore(f"Ti mancano {it['prezzo'] - r['monete']} monete."), ephemeral=True)
        ruolo = inter.guild.get_role(it["ruolo_id"]) if it["ruolo_id"] else None
        if ruolo and ruolo in inter.user.roles:
            return await inter.response.send_message(embed=stile.errore("Ce l'hai gia'!"), ephemeral=True)
        if ruolo:
            try:
                await inter.user.add_roles(ruolo, reason="Comprato in bottega")
            except discord.Forbidden:
                return await inter.response.send_message(embed=stile.errore("Non posso darti quel ruolo: avvisa lo staff."), ephemeral=True)
        await self.aggiungi(inter.guild_id, inter.user.id, -it["prezzo"])
        import json
        inv = json.loads(r["inventario"] or "[]")
        inv.append(it["nome"])
        await self.bot.db.esegui("UPDATE economia SET inventario=? WHERE guild_id=? AND user_id=?", json.dumps(inv[-50:]), inter.guild_id, inter.user.id)
        await inter.response.send_message(embed=stile.ok(f"Hai comprato **{it['nome']}** per {it['prezzo']} 🪙!"))

    @app_commands.command(name="inventario", description="Le cose che hai comprato")
    @app_commands.guild_only()
    async def inventario(self, inter: discord.Interaction):
        import json
        r = await self.riga(inter.guild_id, inter.user.id)
        inv = json.loads(r["inventario"] or "[]")
        await inter.response.send_message(embed=stile.embed(f"🎒 Inventario di {inter.user.display_name}", "\n".join(f"• {x}" for x in inv) or "Vuoto."), ephemeral=True)

    gruppo = app_commands.Group(name="bottega", description="Gestione monete e bottega (staff)", guild_only=True,
                                default_permissions=discord.Permissions(manage_guild=True))

    @gruppo.command(name="aggiungi", description="Aggiungi un oggetto alla bottega (con ruolo facoltativo)")
    async def b_aggiungi(self, inter: discord.Interaction, nome: str, prezzo: app_commands.Range[int, 1, 10_000_000],
                         ruolo: discord.Role = None, descrizione: str = None):
        await self.bot.db.esegui("INSERT INTO negozio (guild_id, nome, prezzo, ruolo_id, descrizione) VALUES (?,?,?,?,?)",
                                 inter.guild_id, nome[:60], prezzo, ruolo.id if ruolo else None, (descrizione or "")[:150])
        await inter.response.send_message(embed=stile.ok(f"**{nome}** in vendita a {prezzo} 🪙"), ephemeral=True)

    @gruppo.command(name="togli", description="Togli un oggetto dalla bottega")
    async def b_togli(self, inter: discord.Interaction, numero: int):
        await self.bot.db.esegui("DELETE FROM negozio WHERE id=? AND guild_id=?", numero, inter.guild_id)
        await inter.response.send_message(embed=stile.ok(f"Oggetto #{numero} tolto."), ephemeral=True)

    @gruppo.command(name="monete", description="Dai o togli monete a qualcuno (numero negativo = togli)")
    async def b_monete(self, inter: discord.Interaction, utente: discord.Member, quanto: int):
        tot = await self.aggiungi(inter.guild_id, utente.id, quanto)
        await inter.response.send_message(embed=stile.ok(f"{utente.mention} ora ha **{tot}** 🪙"), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Economia(bot))
