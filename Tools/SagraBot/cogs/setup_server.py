"""/setup server: costruisce ruoli, categorie e canali di SAGRA e collega da solo i canali al bot.
/setup pannelli: pubblica i pannelli coi bottoni (verifica, ticket, playtest, ruoli)."""
import discord
from discord import app_commands
from discord.ext import commands

from core import stile
from core.util import solo_staff

RUOLI = [
    ("Fondatori", 0xDCA54C, True, False),
    ("Team SAGRA", 0xE8853A, True, True),
    ("Playtester", 0x6BBF59, True, True),
    ("Paesani", 0xC9B8A0, False, False),
    ("📣 Notifiche annunci", 0x4A8FD8, False, True),
    ("📔 Notifiche devlog", 0x9B7BD8, False, True),
    ("🎮 Cerco squadra", 0xE5533D, False, True),
]

# (tipo, nome, accesso, extra, chiave config)
STRUTTURA = [
    ("📜 BENVENUTO", "tutti", [
        ("testo", "👋・benvenuto", "solo-lettura", "Cos'è SAGRA e da dove cominciare", "benvenuto"),
        ("testo", "✅・verifica", "verifica", "Premi il bottone per entrare in piazza", None),
        ("testo", "📌・regole", "solo-lettura", "Le regole della piazza", None),
        ("testo", "📣・annunci", "solo-lettura", "Novità, build, date importanti", "annunci"),
        ("testo", "🗺️・roadmap", "solo-lettura", "Cosa stiamo facendo e cosa arriva dopo", None),
        ("testo", "🎭・ruoli", "solo-lettura", "Scegli le notifiche che vuoi", None),
    ]),
    ("🎪 LA PIAZZA", "tutti", [
        ("testo", "🍲・chiacchiere", "tutti", "Si parla di tutto, ma con la bocca piena", None),
        ("testo", "💡・suggerimenti", "tutti", "Usa /suggerisci: la community vota", "suggerimenti"),
        ("testo", "📸・screenshot-e-clip", "tutti", "I vostri momenti migliori (e peggiori) in cucina", None),
        ("testo", "🤡・meme", "tutti", "Qui vale tutto (quasi)", None),
        ("testo", "⭐・bancone-d-oro", "solo-lettura", "I messaggi con più stelle finiscono qui", "starboard"),
        ("testo", "🐞・bug", "tutti", "Usa /bug per segnalare un problema", "bug"),
        ("testo", "🎰・bottega", "tutti", "Monete, minigiochi e livelli: /daily /lavora /cucina", "livelli"),
    ]),
    ("🎮 GIOCHIAMO", "tutti", [
        ("testo", "🔍・cerco-squadra", "tutti", "Usa /cercosquadra con il codice della partita", "squadre"),
        ("voce", "🥘 Bancarella 1", "tutti", 4, None),
        ("voce", "🥘 Bancarella 2", "tutti", 4, None),
        ("voce", "🍷 Osteria", "tutti", 0, None),
    ]),
    ("🎫 TICKET", "team", []),
    ("🧪 PLAYTEST", "playtest", [
        ("testo", "📦・build", "playtest", "Link alle build da provare e istruzioni", None),
        ("testo", "📝・feedback", "playtest", "Cosa vi ha fatto ridere, annoiare, arrabbiare", None),
        ("voce", "🎙️ Playtest", "playtest", 0, None),
    ]),
    ("🔧 SVILUPPO", "team", [
        ("testo", "📔・diario-dev", "team", "Cosa abbiamo fatto oggi (/devlog)", "devlog"),
        ("testo", "🛡️・staff", "team", "Candidature playtest, avvisi del bot", "staff"),
        ("testo", "📋・log", "team", "Tutto quello che succede nel server", "log"),
        ("testo", "🔀・git-commit", "team", "Commit da GitHub", "github"),
        ("testo", "📈・steam", "team", "News e numeri da Steam", "steam"),
        ("testo", "🎨・arte-e-modelli", "team", "Personaggi, oggetti, stile", None),
        ("testo", "💻・codice", "team", "Unity, script, rete", None),
        ("voce", "🛠️ Officina", "team", 0, None),
    ]),
    ("📊 NUMERI", "tutti", [
        ("voce", "👥 Paesani: ...", "bloccato", 0, "contatore"),
    ]),
]

REGOLE = """# Regole della piazza 📌
**1.** Rispetto per tutti. Si scherza, non si offende.
**2.** Niente spam, pubblicità o link sospetti (il bot li toglie da solo).
**3.** Niente contenuti NSFW, violenti o d'odio.
**4.** Bug con `/bug`, idee con `/suggerisci`: aiutateci a non perdere niente.
**5.** Niente spoiler delle build di playtest fuori dalla categoria Playtest.
**6.** Le decisioni del Team sono finali (ma ascoltiamo tutto, giuriamo).
Buona sagra! 🍲"""

BENVENUTO = """# Benvenuto alla SAGRA! 🎪
**SAGRA** è un gioco co-op in prima persona da 1 a 4 giocatori: tu e i tuoi amici gestite una bancarella a una sagra di paese... nel caos più totale.
Si parte dal **Medioevo**: zuppe da girare col mestolo, spiedi, fuochi da spegnere col secchio, clienti che perdono la pazienza.

✅ Verificati in #verifica · 📌 leggi le regole · 🎭 scegli le notifiche
🔍 trova una squadra con `/cercosquadra` · 🐞 bug con `/bug` · 💡 idee con `/suggerisci`
🪙 guadagna monete con `/daily`, `/lavora` e il minigioco `/cucina`

Fatto con amore (e un po' di bruciato) da **Mattia e Daniele**."""


class Setup(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    gruppo = app_commands.Group(name="setup", description="Costruzione del server (solo admin)",
                                default_permissions=discord.Permissions(administrator=True), guild_only=True)

    @gruppo.command(name="server", description="Crea ruoli, categorie e canali di SAGRA e li collega al bot")
    @app_commands.checks.has_permissions(administrator=True)
    async def server(self, inter: discord.Interaction):
        await inter.response.defer(ephemeral=True, thinking=True)
        g = inter.guild
        creati = []
        ruoli = {r.name: r for r in g.roles}
        for nome, colore, separato, menz in RUOLI:
            if nome not in ruoli:
                perms = discord.Permissions(administrator=True) if nome == "Fondatori" else discord.Permissions.none()
                ruoli[nome] = await g.create_role(name=nome, colour=discord.Colour(colore), hoist=separato,
                                                  mentionable=menz, permissions=perms, reason="SAGRA setup")
                creati.append(f"ruolo {nome}")
        tutti, team, fond, play, paes = g.default_role, ruoli["Team SAGRA"], ruoli["Fondatori"], ruoli["Playtester"], ruoli["Paesani"]
        db = self.bot.db
        await db.set(g.id, "ruolo_staff", team.id)
        await db.set(g.id, "ruolo_verificato", paes.id)
        await db.set(g.id, "ruolo_playtester", play.id)
        await db.set(g.id, "ruolo_ping_annunci", ruoli["📣 Notifiche annunci"].id)
        await db.set(g.id, "ruolo_ping_devlog", ruoli["📔 Notifiche devlog"].id)
        V = discord.PermissionOverwrite
        me = g.me

        def ow(acc):
            base = {me: V(view_channel=True, send_messages=True, manage_channels=True, manage_messages=True, connect=True)}
            if acc == "solo-lettura":
                base.update({tutti: V(send_messages=False, add_reactions=True), team: V(send_messages=True), fond: V(send_messages=True)})
            elif acc == "team":
                base.update({tutti: V(view_channel=False), team: V(view_channel=True), fond: V(view_channel=True)})
            elif acc == "playtest":
                base.update({tutti: V(view_channel=False), play: V(view_channel=True), team: V(view_channel=True), fond: V(view_channel=True)})
            elif acc == "verifica":
                base.update({tutti: V(view_channel=True, send_messages=False), paes: V(view_channel=False)})
            elif acc == "bloccato":
                base.update({tutti: V(view_channel=True, connect=False)})
            return base

        for nome_cat, acc_cat, canali in STRUTTURA:
            cat = discord.utils.get(g.categories, name=nome_cat)
            if cat is None:
                cat = await g.create_category(nome_cat, overwrites=ow(acc_cat), reason="SAGRA setup")
                creati.append(f"categoria {nome_cat}")
            if nome_cat == "🎫 TICKET":
                await db.set(g.id, "canale_categoria_ticket", cat.id)
            for tipo, nome, acc, extra, chiave in canali:
                nome_cmp = nome.lower() if tipo == "testo" else nome
                ch = discord.utils.find(lambda c: c.name == nome_cmp or (chiave == "contatore" and c.name.startswith("👥")), cat.channels)
                if ch is None:
                    o = ow(acc) if acc != "tutti" else ow(acc_cat)
                    if tipo == "testo":
                        ch = await g.create_text_channel(nome, category=cat, topic=extra, overwrites=o)
                    else:
                        ch = await g.create_voice_channel(nome, category=cat, user_limit=extra or 0, overwrites=o)
                    creati.append(f"{tipo} {nome}")
                if chiave:
                    await db.set(g.id, f"canale_{chiave}", ch.id)
                if nome == "📌・regole" and isinstance(ch, discord.TextChannel):
                    await self._messaggio_fisso(ch, REGOLE)
                if nome == "👋・benvenuto" and isinstance(ch, discord.TextChannel):
                    await self._messaggio_fisso(ch, BENVENUTO)
        e = stile.ok(f"Server costruito! {len(creati)} cose create, canali collegati al bot.\n"
                     "Ora lancia **/setup pannelli** per mettere i bottoni (verifica, ticket, ruoli, playtest).")
        if creati:
            e.add_field(name="Creati", value="\n".join(creati)[:1024])
        await inter.followup.send(embed=e, ephemeral=True)

    async def _messaggio_fisso(self, ch: discord.TextChannel, testo: str):
        try:
            gia = [m async for m in ch.history(limit=10) if m.author.id == self.bot.user.id]
            if not gia:
                m = await ch.send(testo)
                await m.pin()
        except discord.HTTPException:
            pass

    @gruppo.command(name="pannelli", description="Pubblica i pannelli coi bottoni nei canali giusti")
    @app_commands.checks.has_permissions(administrator=True)
    async def pannelli(self, inter: discord.Interaction):
        await inter.response.defer(ephemeral=True, thinking=True)
        g = inter.guild
        fatti = []
        trova = lambda n: discord.utils.get(g.text_channels, name=n)
        ver = trova("✅・verifica")
        if ver:
            await self.bot.get_cog("Benvenuto").pubblica_verifica(ver); fatti.append(ver.mention)
        ruo = trova("🎭・ruoli")
        if ruo:
            ids = [r.id for r in g.roles if r.name in ("📣 Notifiche annunci", "📔 Notifiche devlog", "🎮 Cerco squadra")]
            await self.bot.get_cog("Ruoli").pubblica_pannello(ruo, "🎭 Scegli le tue notifiche",
                                                              "Premi un bottone per prendere o togliere il ruolo.", ids)
            fatti.append(ruo.mention)
        tic = trova("🍲・chiacchiere")
        sup = trova("🐞・bug") or tic
        if sup:
            await self.bot.get_cog("Ticket").pubblica_pannello(sup); fatti.append(sup.mention + " (ticket)")
        bld = trova("👋・benvenuto")
        if bld:
            await self.bot.get_cog("Playtest").pubblica_pannello(bld); fatti.append(bld.mention + " (playtest)")
        await inter.followup.send(embed=stile.ok("Pannelli pubblicati in: " + ", ".join(fatti) if fatti else
                                                  "Non ho trovato i canali: lancia prima /setup server."), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Setup(bot))
