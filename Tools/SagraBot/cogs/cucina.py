"""/cucina: minigioco coi bottoni, come nel gioco vero! Arriva un ordine, metti gli ingredienti giusti
(tagliali col coltello se serve), mescola o gira lo spiedo e servi prima che il cliente si arrabbi."""
import random
import time

import discord
from discord import app_commands
from discord.ext import commands

from core import stile

RICETTE = [
    {"nome": "Zuppa del Borgo", "emoji": "🍲", "ingr": ["carota_t", "cipolla_t", "patata"], "lavoro": ("mescola", 3)},
    {"nome": "Zuppa di Cipolle", "emoji": "🧅", "ingr": ["cipolla_t", "cipolla_t"], "lavoro": ("mescola", 3)},
    {"nome": "Arrosto allo spiedo", "emoji": "🍖", "ingr": ["carne"], "lavoro": ("gira", 5)},
]
NOMI = {"carota": "🥕 Carota", "cipolla": "🧅 Cipolla", "patata": "🥔 Patata", "carne": "🍖 Carne",
        "carota_t": "🥕 Carota tagliata", "cipolla_t": "🧅 Cipolla tagliata", "patata_t": "🥔 Patata tagliata"}
CLIENTI = ["un contadino affamato", "un frate goloso", "un mercante con fretta", "un servitore stanco", "👑 IL SOVRANO (paga doppio!)"]


class Partita(discord.ui.View):
    def __init__(self, cog, utente: discord.Member):
        super().__init__(timeout=40)
        self.cog, self.utente = cog, utente
        self.ric = random.choice(RICETTE)
        self.cliente = random.choices(CLIENTI, weights=[3, 3, 3, 3, 1])[0]
        self.dentro: list[str] = []
        self.lavoro = 0
        self.inizio = time.time()
        self.limite = 30
        self.finita = False
        self.messaggio = None
        tipo = self.ric["lavoro"][0]
        self.b_lavoro.label = "Mescola" if tipo == "mescola" else "Gira lo spiedo"
        self.b_lavoro.emoji = "🥄" if tipo == "mescola" else "🔄"

    def embed(self, esito: str = None, colore=stile.ARANCIO) -> discord.Embed:
        resto = self.limite - (time.time() - self.inizio)
        pazienza = max(0.0, resto / self.limite)
        e = stile.embed(f"{self.ric['emoji']} Ordine: {self.ric['nome']}",
                        f"Cliente: **{self.cliente}**\nPazienza: {stile.barra(pazienza, 14)}", colore)
        ricetta = " + ".join(NOMI[i] for i in self.ric["ingr"])
        tipo, n = self.ric["lavoro"]
        e.add_field(name="📜 Ricetta", value=f"{ricetta}\npoi {'mescola' if tipo == 'mescola' else 'gira lo spiedo'} **{n}** volte", inline=False)
        e.add_field(name="🫕 Nella pentola" if tipo == "mescola" else "🔥 Sullo spiedo",
                    value=" · ".join(NOMI[i] for i in self.dentro) or "*vuoto*", inline=False)
        e.add_field(name="Lavoro", value=stile.barra(self.lavoro / n, 10) + f" {self.lavoro}/{n}")
        if esito:
            e.add_field(name="Risultato", value=esito, inline=False)
        e.set_footer(text="🔪 Coltello = taglia l'ultimo ingrediente messo")
        return e

    async def interaction_check(self, inter: discord.Interaction) -> bool:
        if inter.user.id != self.utente.id:
            await inter.response.send_message(embed=stile.errore("Questa e' la cucina di un altro! Usa /cucina"), ephemeral=True)
            return False
        if time.time() - self.inizio > self.limite and not self.finita:
            await self.fine(inter, False, "Il cliente se n'e' andato urlando 'VERGOGNA!' 😡")
            return False
        return True

    async def aggiungi(self, inter, ingr):
        if len(self.dentro) >= 4:
            return await inter.response.send_message(embed=stile.errore("E' pieno!"), ephemeral=True)
        self.dentro.append(ingr)
        await inter.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(label="Carota", emoji="🥕", style=discord.ButtonStyle.secondary, row=0)
    async def b_carota(self, inter, _): await self.aggiungi(inter, "carota")

    @discord.ui.button(label="Cipolla", emoji="🧅", style=discord.ButtonStyle.secondary, row=0)
    async def b_cipolla(self, inter, _): await self.aggiungi(inter, "cipolla")

    @discord.ui.button(label="Patata", emoji="🥔", style=discord.ButtonStyle.secondary, row=0)
    async def b_patata(self, inter, _): await self.aggiungi(inter, "patata")

    @discord.ui.button(label="Carne", emoji="🍖", style=discord.ButtonStyle.secondary, row=0)
    async def b_carne(self, inter, _): await self.aggiungi(inter, "carne")

    @discord.ui.button(label="Coltello", emoji="🔪", style=discord.ButtonStyle.primary, row=1)
    async def b_coltello(self, inter, _):
        if not self.dentro or self.dentro[-1].endswith("_t") or self.dentro[-1] == "carne":
            return await inter.response.send_message(embed=stile.errore("Niente da tagliare (la carne va intera sullo spiedo)."), ephemeral=True)
        self.dentro[-1] += "_t"
        await inter.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(label="Mescola", emoji="🥄", style=discord.ButtonStyle.primary, row=1)
    async def b_lavoro(self, inter, _):
        if not self.dentro:
            return await inter.response.send_message(embed=stile.errore("Prima metti qualcosa!"), ephemeral=True)
        self.lavoro += 1
        await inter.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(label="Butta tutto", emoji="🗑️", style=discord.ButtonStyle.danger, row=1)
    async def b_butta(self, inter, _):
        self.dentro.clear(); self.lavoro = 0
        await inter.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(label="SERVI!", emoji="🛎️", style=discord.ButtonStyle.success, row=1)
    async def b_servi(self, inter, _):
        giusto = sorted(self.dentro) == sorted(self.ric["ingr"])
        # la patata tagliata va bene al posto di quella intera (come nel gioco)
        if not giusto:
            norm = sorted("patata" if i == "patata_t" else i for i in self.dentro)
            giusto = norm == sorted(self.ric["ingr"])
        n = self.ric["lavoro"][1]
        if not giusto:
            return await self.fine(inter, False, "Hai servito la **Sbobba** 🤢 Il cliente ti tira dietro la ciotola.")
        if self.lavoro < n:
            return await self.fine(inter, False, "Crudo! Dovevi " + ("mescolare" if self.ric["lavoro"][0] == "mescola" else "girare") + " di piu' 😬")
        if self.lavoro > n + 3:
            return await self.fine(inter, False, "Bruciato! Hai esagerato e il calderone ha preso fuoco 🔥 (serve il secchio!)")
        await self.fine(inter, True, None)

    async def fine(self, inter, vinto: bool, testo: str):
        self.finita = True
        for c in self.children:
            c.disabled = True
        if vinto:
            secondi = time.time() - self.inizio
            paga = int(40 + max(0, self.limite - secondi) * 4)
            if "SOVRANO" in self.cliente:
                paga *= 2
            await self.cog.bot.get_cog("Economia").aggiungi(inter.guild_id, self.utente.id, paga)
            liv = self.cog.bot.get_cog("Livelli")
            if liv:
                await liv.dai_xp(self.utente, 20, inter.channel)
            testo = f"Servito in **{secondi:.1f}s**! 'BUONOOO!' +**{paga}** 🪙 e +20 XP"
        await inter.response.edit_message(embed=self.embed(testo, stile.VERDE if vinto else stile.ROSSO), view=self)
        self.stop()

    async def on_timeout(self):
        if self.finita or self.messaggio is None:
            return
        for c in self.children:
            c.disabled = True
        try:
            await self.messaggio.edit(embed=self.embed("Il cliente si e' stufato e se n'e' andato 😡", stile.ROSSO), view=self)
        except discord.HTTPException:
            pass


class Cucina(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="cucina", description="Minigioco: prepara l'ordine del cliente prima che perda la pazienza!")
    @app_commands.guild_only()
    async def cucina(self, inter: discord.Interaction):
        eco = self.bot.get_cog("Economia")
        r = await eco.riga(inter.guild_id, inter.user.id)
        attesa = await self.bot.db.get(inter.guild_id, "cucina_attesa", 300)
        if time.time() - r["ultima_cucina"] < attesa:
            return await inter.response.send_message(embed=stile.errore(f"I fornelli sono ancora caldi! Riprova {stile.ts(r['ultima_cucina'] + attesa)}"), ephemeral=True)
        await self.bot.db.esegui("UPDATE economia SET ultima_cucina=? WHERE guild_id=? AND user_id=?", time.time(), inter.guild_id, inter.user.id)
        p = Partita(self, inter.user)
        await inter.response.send_message(embed=p.embed(), view=p)
        p.messaggio = await inter.original_response()


async def setup(bot):
    await bot.add_cog(Cucina(bot))
