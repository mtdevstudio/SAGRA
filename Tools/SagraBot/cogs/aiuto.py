"""/aiuto: tutti i comandi divisi per categoria, con un menu a tendina. Si aggiorna da solo."""
import discord
from discord import app_commands
from discord.ext import commands

from core import stile

CATEGORIE = {
    "🎮 Giocare e divertirsi": ["Cucina", "Economia", "Livelli", "Divertimento", "Squadre", "Sondaggi", "Giveaway"],
    "💬 Community": ["Suggerimenti", "Playtest", "Ticket", "Tag", "Utilita", "Steam", "GitHubFeed"],
    "📣 Annunci (staff)": ["Annunci"],
    "🛡️ Moderazione (staff)": ["Moderazione", "Automod"],
    "⚙️ Impostazioni (admin)": ["Config", "Setup", "Benvenuto", "Ruoli"],
}


class MenuAiuto(discord.ui.View):
    def __init__(self, cog):
        super().__init__(timeout=180)
        self.cog = cog
        sel = discord.ui.Select(placeholder="Scegli una categoria...",
                                options=[discord.SelectOption(label=k[2:].strip(), emoji=k[0], value=k) for k in CATEGORIE])
        sel.callback = self.scelta
        self.add_item(sel)

    async def scelta(self, inter: discord.Interaction):
        k = inter.data["values"][0]
        await inter.response.edit_message(embed=self.cog.embed_categoria(k), view=self)


class Aiuto(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def comandi_di(self, nome_cog: str):
        cog = self.bot.get_cog(nome_cog)
        if cog is None:
            return []
        out = []
        for c in cog.walk_app_commands():
            if isinstance(c, app_commands.Command):
                out.append((c.qualified_name, c.description))
        return out

    def embed_categoria(self, k: str) -> discord.Embed:
        righe = []
        for nome in CATEGORIE[k]:
            for q, d in self.comandi_di(nome):
                righe.append(f"`/{q}` — {d}")
        e = stile.embed(k, "\n".join(righe)[:4000] or "—")
        e.set_footer(text="SAGRA BOT · i comandi da staff li vede solo chi ha i permessi")
        return e

    @app_commands.command(name="aiuto", description="Tutti i comandi del bot di SAGRA")
    async def aiuto(self, inter: discord.Interaction):
        tot = sum(len(self.comandi_di(n)) for v in CATEGORIE.values() for n in v)
        e = stile.embed("🍲 Aiuto di SAGRA BOT",
                        f"Ho **{tot} comandi**. Scegli una categoria dal menu qui sotto.\n\n"
                        "**I piu' usati**\n`/cucina` minigioco · `/daily` paga del giorno · `/lavora` turno alla bancarella\n"
                        "`/livello` la tua card · `/cercosquadra` trova compagni · `/suggerisci` proponi un'idea · `/bug` segnala un bug")
        e.set_thumbnail(url=self.bot.user.display_avatar.url)
        await inter.response.send_message(embed=e, view=MenuAiuto(self), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Aiuto(bot))
