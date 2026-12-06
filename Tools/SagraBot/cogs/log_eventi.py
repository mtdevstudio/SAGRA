"""Log automatici nel canale log: messaggi cancellati/modificati, entrate/uscite, ruoli, nomi, vocali, ban."""
import discord
from discord.ext import commands

from core import stile
from core.util import log


class LogEventi(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message_delete(self, m: discord.Message):
        if m.guild is None or m.author.bot:
            return
        e = stile.embed("🗑️ Messaggio cancellato", m.content[:2000] or "*(niente testo)*", stile.ROSSO)
        e.set_author(name=str(m.author), icon_url=m.author.display_avatar.url)
        e.add_field(name="Canale", value=m.channel.mention)
        if m.attachments:
            e.add_field(name="Allegati", value="\n".join(a.filename for a in m.attachments)[:1000])
        e.timestamp = stile.adesso()
        await log(self.bot, m.guild, e)

    @commands.Cog.listener()
    async def on_bulk_message_delete(self, msgs):
        if not msgs or msgs[0].guild is None:
            return
        e = stile.embed("🧹 Pulizia di massa", f"{len(msgs)} messaggi cancellati in {msgs[0].channel.mention}", stile.GRIGIO)
        await log(self.bot, msgs[0].guild, e)

    @commands.Cog.listener()
    async def on_message_edit(self, a: discord.Message, b: discord.Message):
        if a.guild is None or a.author.bot or a.content == b.content:
            return
        e = stile.embed("✏️ Messaggio modificato", f"[Vai al messaggio]({b.jump_url})", stile.BLU)
        e.set_author(name=str(a.author), icon_url=a.author.display_avatar.url)
        e.add_field(name="Prima", value=a.content[:1000] or "—", inline=False)
        e.add_field(name="Dopo", value=b.content[:1000] or "—", inline=False)
        e.timestamp = stile.adesso()
        await log(self.bot, a.guild, e)

    @commands.Cog.listener()
    async def on_member_join(self, m: discord.Member):
        e = stile.embed("📥 Entrato", f"{m.mention} `{m.id}`\nAccount creato {stile.ts(m.created_at)}", stile.VERDE)
        e.set_thumbnail(url=m.display_avatar.url)
        if (stile.adesso() - m.created_at).days < 7:
            e.add_field(name="⚠️ Attenzione", value="Account creato da meno di una settimana")
        await log(self.bot, m.guild, e)

    @commands.Cog.listener()
    async def on_member_remove(self, m: discord.Member):
        ruoli = ", ".join(r.mention for r in m.roles[1:]) or "—"
        e = stile.embed("📤 Uscito", f"{m.mention} `{m.id}` ({m})", stile.GRIGIO)
        e.add_field(name="Ruoli", value=ruoli[:1024])
        await log(self.bot, m.guild, e)

    @commands.Cog.listener()
    async def on_member_update(self, a: discord.Member, b: discord.Member):
        if a.nick != b.nick:
            e = stile.embed("🏷️ Soprannome", f"{b.mention}: **{a.nick or a.name}** → **{b.nick or b.name}**", stile.BLU)
            await log(self.bot, b.guild, e)
        aggiunti = [r for r in b.roles if r not in a.roles]
        tolti = [r for r in a.roles if r not in b.roles]
        if aggiunti or tolti:
            testo = ""
            if aggiunti: testo += "➕ " + ", ".join(r.mention for r in aggiunti) + "\n"
            if tolti: testo += "➖ " + ", ".join(r.mention for r in tolti)
            e = stile.embed("🎭 Ruoli cambiati", f"{b.mention}\n{testo}", stile.BLU)
            await log(self.bot, b.guild, e)

    @commands.Cog.listener()
    async def on_voice_state_update(self, m: discord.Member, a: discord.VoiceState, b: discord.VoiceState):
        if a.channel == b.channel:
            return
        if a.channel is None:
            t = f"🔊 {m.mention} entra in **{b.channel.name}**"
        elif b.channel is None:
            t = f"🔇 {m.mention} esce da **{a.channel.name}**"
        else:
            t = f"🔁 {m.mention}: **{a.channel.name}** → **{b.channel.name}**"
        await log(self.bot, m.guild, stile.embed(None, t, stile.GRIGIO))

    @commands.Cog.listener()
    async def on_member_ban(self, g: discord.Guild, u):
        await log(self.bot, g, stile.embed("⛔ Ban", f"{u} (`{u.id}`)", stile.ROSSO))

    @commands.Cog.listener()
    async def on_guild_channel_create(self, ch):
        await log(self.bot, ch.guild, stile.embed("➕ Canale creato", ch.mention, stile.GRIGIO))

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, ch):
        await log(self.bot, ch.guild, stile.embed("➖ Canale eliminato", f"#{ch.name}", stile.GRIGIO))


async def setup(bot):
    await bot.add_cog(LogEventi(bot))
