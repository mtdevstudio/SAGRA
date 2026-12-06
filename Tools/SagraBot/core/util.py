"""Canali e ruoli configurabili, controllo "staff", piccole funzioni condivise."""
import discord
from discord import app_commands

# chiave -> descrizione (compaiono nei menu di /config)
CANALI = {
    "log": "Log di moderazione ed eventi",
    "benvenuto": "Messaggi di benvenuto e addio",
    "annunci": "Annunci ufficiali",
    "devlog": "Diario di sviluppo",
    "suggerimenti": "Idee della community",
    "bug": "Segnalazioni di bug",
    "livelli": "Messaggi di level-up (vuoto = nel canale dove si scrive)",
    "starboard": "Bancone d'oro (messaggi con tante ⭐)",
    "github": "Commit da GitHub",
    "steam": "News da Steam",
    "staff": "Canale dello staff (candidature playtest, avvisi)",
    "squadre": "Cerco squadra",
    "contatore": "Canale vocale che mostra quanti membri ci sono",
    "categoria_ticket": "Categoria dove nascono i ticket",
}

RUOLI = {
    "staff": "Chi puo' usare i comandi da staff",
    "verificato": "Dato col bottone di verifica",
    "autorole": "Dato a tutti appena entrano",
    "playtester": "Chi e' stato accettato ai playtest",
    "ping_annunci": "Taggato negli annunci",
    "ping_devlog": "Taggato nei devlog",
}


async def canale(bot, guild: discord.Guild, chiave: str):
    if guild is None:
        return None
    cid = await bot.db.get(guild.id, f"canale_{chiave}")
    return guild.get_channel(int(cid)) if cid else None


async def ruolo(bot, guild: discord.Guild, chiave: str):
    if guild is None:
        return None
    rid = await bot.db.get(guild.id, f"ruolo_{chiave}")
    return guild.get_role(int(rid)) if rid else None


async def e_staff(bot, member) -> bool:
    if not isinstance(member, discord.Member):
        return False
    if member.guild_permissions.administrator or member.guild_permissions.manage_guild:
        return True
    r = await ruolo(bot, member.guild, "staff")
    if r and r in member.roles:
        return True
    # ripiego: ruoli col nome del team
    return any(x.name in ("Fondatori", "Team SAGRA") for x in member.roles)


def solo_staff():
    async def predicate(inter: discord.Interaction) -> bool:
        if await e_staff(inter.client, inter.user):
            return True
        raise app_commands.CheckFailure("Questo comando e' solo per lo staff della sagra.")
    return app_commands.check(predicate)


async def log(bot, guild: discord.Guild, embed: discord.Embed, file: discord.File = None):
    """Manda un embed nel canale log (se configurato)."""
    ch = await canale(bot, guild, "log")
    if ch is None:
        return
    try:
        await ch.send(embed=embed, file=file) if file else await ch.send(embed=embed)
    except discord.HTTPException:
        pass


async def rispondi(inter: discord.Interaction, embed: discord.Embed = None, *, content: str = None,
                   ephemeral: bool = True, view: discord.ui.View = None, file: discord.File = None):
    """Risponde all'interazione sia che sia gia' stata 'presa in carico' sia che no."""
    kw = {"ephemeral": ephemeral}
    if embed is not None: kw["embed"] = embed
    if content is not None: kw["content"] = content
    if view is not None: kw["view"] = view
    if file is not None: kw["file"] = file
    if inter.response.is_done():
        return await inter.followup.send(**kw)
    return await inter.response.send_message(**kw)
