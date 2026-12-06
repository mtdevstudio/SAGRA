"""Divertimento a tema sagra: palla della strega, ricette assurde, insulti medievali (affettuosi), dadi, gogna..."""
import hashlib
import random

import discord
from discord import app_commands
from discord.ext import commands

from core import stile

PALLA = ["Si', lo dicono le cipolle.", "No, e il calderone e' d'accordo.", "Forse... chiedi al sovrano.", "Senza dubbio!",
         "Neanche se piovesse zuppa.", "Il fumo dice di si'.", "Il fumo e' nero: NO.", "Riprova dopo pranzo.",
         "Le stelle della piazza dicono di si'.", "Ho visto cose migliori nella Sbobba.", "Ovvio, l'ha detto pure il frate.",
         "Assolutamente no, e smetti di chiedere."]
AGG = ["bollita", "bruciacchiata", "del frate", "alla moda del sovrano", "dimenticata nel pozzo", "affumicata", "ripiena di sorprese",
       "che urla", "del giorno prima", "benedetta", "maledetta", "alla cipolla tripla", "caramellata per sbaglio"]
PIATTI = ["Zuppa", "Polenta", "Frittata", "Torta", "Brodaglia", "Focaccia", "Sbobba", "Minestra", "Salsiccia", "Crostata"]
INGR = ["di rape", "di castagne", "con l'osso del cane", "di cinghiale", "di cipolle piangenti", "con formaggio che cammina",
        "di patate filosofe", "al sugo di ranocchia", "di funghi sospetti", "con pane del giovedi'"]
INSULTI_A = ["Brutto", "Sciagurato", "Miserabile", "Scellerato", "Infame", "Lurido"]
INSULTI_B = ["pelapatate", "mangiasbobba", "lavaciotole", "scaldabrodo", "rubafrittelle", "cavalier senza mestolo", "zappaterra",
             "ladro di cipolle", "cuoco della domenica", "annusacalderoni"]
INSULTI_C = ["che bruci pure l'acqua!", "va' a girar la polenta!", "che il pozzo ti sia secco!", "e che ti scappi lo spiedo!",
             "torna a pelar carote!", "che il sovrano ti metta alla gogna!", "che la tua zuppa sappia di calzino!"]
GOGNA = ["pomodori marci 🍅", "cavoli 🥬", "uova 🥚", "cipolle 🧅", "torsoli di mela 🍎", "pane raffermo 🍞"]


class Divertimento(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="strega", description="Fai una domanda alla strega della sagra (palla magica)")
    async def strega(self, inter: discord.Interaction, domanda: str):
        e = stile.embed("🔮 La strega della sagra", f"**Domanda:** {domanda}\n**Risposta:** {random.choice(PALLA)}", 0x7B4FB8)
        await inter.response.send_message(embed=e)

    @app_commands.command(name="ricetta", description="Ti invento una ricetta medievale (mangiala a tuo rischio)")
    async def ricetta(self, inter: discord.Interaction):
        nome = f"{random.choice(PIATTI)} {random.choice(INGR)} {random.choice(AGG)}"
        passi = random.sample(["Gira il mestolo 40 volte in senso antiorario", "Aggiungi un pizzico di fumo",
                               "Lascia riposare sotto la luna", "Chiedi il permesso al sovrano", "Butta via meta' e ricomincia",
                               "Canta una canzone triste alla pentola", "Spegni il fuoco col secchio del pozzo", "Servi bollente urlando"], 3)
        e = stile.embed(f"📜 {nome}", "\n".join(f"{i + 1}. {p}" for i, p in enumerate(passi)) +
                        f"\n\n⭐ Voto dei clienti: {random.randint(1, 5)}/5", stile.ARANCIO)
        await inter.response.send_message(embed=e)

    @app_commands.command(name="insulta", description="Un insulto medievale (affettuoso!) per un amico")
    async def insulta(self, inter: discord.Interaction, utente: discord.Member):
        if utente.id == self.bot.user.id:
            return await inter.response.send_message(f"{inter.user.mention}, {random.choice(INSULTI_A)} {random.choice(INSULTI_B)}, a me no! 😤")
        await inter.response.send_message(f"{utente.mention}, {random.choice(INSULTI_A).lower()} {random.choice(INSULTI_B)}, {random.choice(INSULTI_C)} 🍲")

    @app_commands.command(name="gogna", description="Metti un amico alla gogna (per finta) e la piazza gli tira roba")
    @app_commands.guild_only()
    async def gogna(self, inter: discord.Interaction, utente: discord.Member, motivo: str = "aver bruciato la zuppa"):
        lanci = random.randint(3, 40)
        e = stile.embed("🪵 ALLA GOGNA!", f"{utente.mention} e' stato messo alla gogna per **{motivo}**!\n"
                        f"La piazza gli ha tirato **{lanci} {random.choice(GOGNA)}**", stile.ROSSO)
        await inter.response.send_message(embed=e)

    @app_commands.command(name="dado", description="Tira dei dadi (es. 2d6)")
    async def dado(self, inter: discord.Interaction, dadi: str = "1d6"):
        try:
            n, f = dadi.lower().split("d")
            n, f = max(1, min(int(n or 1), 20)), max(2, min(int(f), 1000))
        except ValueError:
            return await inter.response.send_message(embed=stile.errore("Formato: 2d6, 1d20..."), ephemeral=True)
        tiri = [random.randint(1, f) for _ in range(n)]
        await inter.response.send_message(embed=stile.info(f"🎲 {dadi}: {' + '.join(map(str, tiri))} = **{sum(tiri)}**"))

    @app_commands.command(name="moneta", description="Testa o croce")
    async def moneta(self, inter: discord.Interaction):
        await inter.response.send_message(embed=stile.info(f"🪙 E' uscito **{random.choice(['testa', 'croce'])}**!"))

    @app_commands.command(name="scegli", description="Scelgo io per te (opzioni separate da virgola)")
    async def scegli(self, inter: discord.Interaction, opzioni: str):
        o = [x.strip() for x in opzioni.split(",") if x.strip()]
        if len(o) < 2:
            return await inter.response.send_message(embed=stile.errore("Dammi almeno 2 opzioni separate da virgola."), ephemeral=True)
        await inter.response.send_message(embed=stile.info(f"🤔 Tra {', '.join(o)}... scelgo **{random.choice(o)}**!"))

    @app_commands.command(name="compatibilita", description="Quanto sareste bravi a cucinare insieme?")
    async def compatibilita(self, inter: discord.Interaction, utente1: discord.Member, utente2: discord.Member = None):
        u2 = utente2 or inter.user
        h = int(hashlib.md5(f"{min(utente1.id, u2.id)}-{max(utente1.id, u2.id)}".encode()).hexdigest(), 16) % 101
        verdetto = ("Disastro: bruciate anche l'acqua 🔥" if h < 25 else "Si salva la zuppa, forse 😬" if h < 50 else
                    "Bella coppia ai fornelli 👍" if h < 75 else "Leggende della sagra! Il sovrano vi vuole a corte 👑")
        await inter.response.send_message(embed=stile.embed("💘 Compatibilita' in cucina",
                                                            f"{utente1.mention} + {u2.mention}\n{stile.barra(h / 100, 14)} **{h}%**\n{verdetto}"))

    @app_commands.command(name="schiaffo", description="Schiaffeggia qualcuno con un pesce del mercato")
    async def schiaffo(self, inter: discord.Interaction, utente: discord.Member):
        pesce = random.choice(["un'aringa", "un baccala'", "una trota", "un'anguilla viscida", "un tonno intero (!)"])
        await inter.response.send_message(f"🐟 {inter.user.mention} schiaffeggia {utente.mention} con **{pesce}**!")


async def setup(bot):
    await bot.add_cog(Divertimento(bot))
