"""BANCONE D'ORO (starboard): i messaggi con abbastanza ⭐ finiscono nel canale delle leggende."""
import discord
from discord.ext import commands

from core import stile
from core.util import canale

STELLA = "⭐"


class Starboard(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, p: discord.RawReactionActionEvent):
        await self.aggiorna(p)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, p: discord.RawReactionActionEvent):
        await self.aggiorna(p)

    async def aggiorna(self, p: discord.RawReactionActionEvent):
        if str(p.emoji) != STELLA or p.guild_id is None:
            return
        g = self.bot.get_guild(p.guild_id)
        sb = await canale(self.bot, g, "starboard")
        if sb is None or p.channel_id == sb.id:
            return
        ch = g.get_channel(p.channel_id) or g.get_thread(p.channel_id)
        if ch is None:
            return
        try:
            msg = await ch.fetch_message(p.message_id)
        except discord.HTTPException:
            return
        if msg.author.bot:
            return
        conta = 0
        for r in msg.reactions:
            if str(r.emoji) == STELLA:
                conta = r.count
                async for u in r.users():
                    if u.id == msg.author.id:
                        conta -= 1   # niente auto-stelle
                break
        soglia = await self.bot.db.get(p.guild_id, "stelle_soglia", 3)
        row = await self.bot.db.una("SELECT * FROM stelle WHERE message_id=?", msg.id)
        testo = f"⭐ **{conta}** · {ch.mention}"
        if row:
            try:
                sm = await sb.fetch_message(row["star_message_id"])
                if conta < soglia:
                    await sm.delete()
                    await self.bot.db.esegui("DELETE FROM stelle WHERE message_id=?", msg.id)
                else:
                    await sm.edit(content=testo)
                    await self.bot.db.esegui("UPDATE stelle SET conteggio=? WHERE message_id=?", conta, msg.id)
            except discord.HTTPException:
                pass
            return
        if conta < soglia:
            return
        e = discord.Embed(description=msg.content[:3000] or None, colour=stile.ORO, timestamp=msg.created_at)
        e.set_author(name=msg.author.display_name, icon_url=msg.author.display_avatar.url)
        e.add_field(name="Originale", value=f"[Vai al messaggio]({msg.jump_url})")
        img = next((a.url for a in msg.attachments if (a.content_type or "").startswith("image")), None)
        if img:
            e.set_image(url=img)
        sm = await sb.send(content=testo, embed=e)
        await self.bot.db.esegui("INSERT INTO stelle (message_id, guild_id, star_message_id, conteggio) VALUES (?,?,?,?)",
                                 msg.id, g.id, sm.id, conta)


async def setup(bot):
    await bot.add_cog(Starboard(bot))
