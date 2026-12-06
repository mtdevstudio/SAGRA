"""TAG / FAQ: risposte pronte richiamabili con /tag nome (es. requisiti, data di uscita, come entrare in partita)."""
import discord
from discord import app_commands
from discord.ext import commands

from core import stile
from core.util import e_staff


class Tag(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def completa(self, inter: discord.Interaction, attuale: str):
        rows = await self.bot.db.tutte("SELECT nome FROM tag WHERE guild_id=? AND nome LIKE ? ORDER BY usi DESC LIMIT 25",
                                       inter.guild_id, f"%{attuale.lower()}%")
        return [app_commands.Choice(name=r["nome"], value=r["nome"]) for r in rows]

    @app_commands.command(name="tag", description="Mostra una risposta pronta (FAQ)")
    @app_commands.guild_only()
    async def tag(self, inter: discord.Interaction, nome: str, per: discord.Member = None):
        r = await self.bot.db.una("SELECT * FROM tag WHERE guild_id=? AND nome=?", inter.guild_id, nome.lower())
        if r is None:
            return await inter.response.send_message(embed=stile.errore("Tag non trovato. Lista: /tag-lista"), ephemeral=True)
        await self.bot.db.esegui("UPDATE tag SET usi=usi+1 WHERE guild_id=? AND nome=?", inter.guild_id, r["nome"])
        await inter.response.send_message(content=per.mention if per else None, embed=stile.embed(f"📌 {r['nome']}", r["contenuto"]))

    tag.autocomplete("nome")(completa)

    @app_commands.command(name="tag-crea", description="(staff) Crea o modifica una risposta pronta. Usa \\n per andare a capo")
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.guild_only()
    async def crea(self, inter: discord.Interaction, nome: str, contenuto: str):
        if not await e_staff(self.bot, inter.user):
            return await inter.response.send_message(embed=stile.errore("Solo lo staff."), ephemeral=True)
        await self.bot.db.esegui("INSERT OR REPLACE INTO tag (guild_id, nome, contenuto, autore_id, usi) VALUES (?,?,?,?, COALESCE((SELECT usi FROM tag WHERE guild_id=? AND nome=?),0))",
                                 inter.guild_id, nome.lower()[:40], contenuto.replace("\\n", "\n")[:4000], inter.user.id, inter.guild_id, nome.lower()[:40])
        await inter.response.send_message(embed=stile.ok(f"Tag **{nome.lower()}** salvato. Usalo con `/tag {nome.lower()}`"), ephemeral=True)

    @app_commands.command(name="tag-cancella", description="(staff) Cancella una risposta pronta")
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.guild_only()
    async def cancella(self, inter: discord.Interaction, nome: str):
        await self.bot.db.esegui("DELETE FROM tag WHERE guild_id=? AND nome=?", inter.guild_id, nome.lower())
        await inter.response.send_message(embed=stile.ok(f"Tag **{nome}** cancellato."), ephemeral=True)

    cancella.autocomplete("nome")(completa)

    @app_commands.command(name="tag-lista", description="Tutte le risposte pronte")
    @app_commands.guild_only()
    async def lista(self, inter: discord.Interaction):
        rows = await self.bot.db.tutte("SELECT nome, usi FROM tag WHERE guild_id=? ORDER BY nome", inter.guild_id)
        await inter.response.send_message(embed=stile.embed("📌 Risposte pronte", ", ".join(f"`{r['nome']}`" for r in rows) or "Nessuna. Lo staff le crea con /tag-crea"), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Tag(bot))
