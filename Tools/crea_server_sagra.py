"""
SAGRA - costruisce il server Discord in un colpo solo.

Crea ruoli, categorie, canali (testo, voce, forum), permessi e i messaggi
di benvenuto/regole. Si puo' rilanciare: quello che esiste gia' non viene duplicato.

COME SI USA (una volta sola):
  1. pip install -U discord.py
  2. https://discord.com/developers/applications -> New Application -> "SAGRA Builder"
     -> scheda Bot -> Reset Token -> copia il token (NON mandarlo a nessuno, NON metterlo su GitHub)
  3. scheda OAuth2 -> URL Generator -> spunta "bot" -> permessi: "Administrator"
     -> apri il link generato e aggiungi il bot al server SAGRA (vuoto, appena creato)
  4. su Discord: Impostazioni utente -> Avanzate -> Modalita' sviluppatore ON
     -> tasto destro sul server -> Copia ID server
  5. Windows (PowerShell):
        $env:DISCORD_TOKEN="il_token"; $env:GUILD_ID="id_del_server"; python crea_server_sagra.py
  6. Finito: puoi togliere il bot dal server (o tenerlo per il futuro).
     Per il template: Impostazioni server -> Modello server -> Genera modello.
"""
import asyncio
import os
import sys

import discord

TOKEN = os.environ.get("DISCORD_TOKEN")
GUILD_ID = os.environ.get("GUILD_ID")

# ---------------------------------------------------------------- ruoli
# (nome, colore esadecimale, separato nella lista membri, menzionabile)
RUOLI = [
    ("Fondatori", 0xDCA54C, True, False),       # Mattia e Daniele
    ("Team SAGRA", 0xE8853A, True, True),        # chi lavora al gioco
    ("Playtester", 0x6BBF59, True, True),        # amici che provano le build
    ("Paesani", 0xC9B8A0, False, False),         # la community
]

# ---------------------------------------------------------------- struttura
# tipo: "testo" | "voce" | "forum"
# accesso: "tutti" | "solo-lettura" | "team" | "playtest"
STRUTTURA = [
    ("📜 BENVENUTO", "tutti", [
        ("testo", "👋・benvenuto", "solo-lettura", "Cos'è SAGRA e da dove cominciare"),
        ("testo", "📌・regole", "solo-lettura", "Le regole della piazza"),
        ("testo", "📣・annunci", "solo-lettura", "Novità, build, date importanti"),
        ("testo", "🗺️・roadmap", "solo-lettura", "Cosa stiamo facendo e cosa arriva dopo"),
    ]),
    ("🎪 LA PIAZZA", "tutti", [
        ("testo", "🍲・chiacchiere", "tutti", "Si parla di tutto, ma con la bocca piena"),
        ("testo", "💡・idee-e-ricette", "tutti", "Proponi piatti, postazioni, eventi caotici"),
        ("testo", "📸・screenshot-e-clip", "tutti", "I vostri momenti migliori (e peggiori) in cucina"),
        ("testo", "🤡・meme", "tutti", "Qui vale tutto (quasi)"),
        ("forum", "🐞・bug", "tutti", "Un post per ogni bug: cosa hai fatto, cosa è successo, screenshot"),
    ]),
    ("🎮 GIOCHIAMO", "tutti", [
        ("testo", "🔍・cerco-squadra", "tutti", "Scrivi qui il codice della tua partita"),
        ("voce", "🥘 Bancarella 1", "tutti", 4),
        ("voce", "🥘 Bancarella 2", "tutti", 4),
        ("voce", "🍷 Osteria", "tutti", 0),
    ]),
    ("🧪 PLAYTEST", "playtest", [
        ("testo", "📦・build", "playtest", "Link alle build da provare e istruzioni"),
        ("testo", "📝・feedback", "playtest", "Cosa vi ha fatto ridere, annoiare, arrabbiare"),
        ("voce", "🎙️ Playtest", "playtest", 0),
    ]),
    ("🔧 SVILUPPO", "team", [
        ("testo", "📔・diario-dev", "team", "Cosa abbiamo fatto oggi"),
        ("testo", "✅・da-fare", "team", "Lista lavori e priorità"),
        ("testo", "🎨・arte-e-modelli", "team", "Personaggi, oggetti, stile KayKit, atlante colori"),
        ("testo", "🧠・game-design", "team", "Meccaniche, ricette, bilanciamento"),
        ("testo", "💻・codice", "team", "Unity, script, rete"),
        ("testo", "🔀・git-commit", "team", "Notifiche automatiche dei commit da GitHub"),
        ("testo", "📈・steam-e-marketing", "team", "Pagina Steam, trailer, publisher, wishlist"),
        ("voce", "🛠️ Officina", "team", 0),
    ]),
]

BENVENUTO = """# Benvenuto alla SAGRA! 🎪

**SAGRA** è un gioco co-op in prima persona da 1 a 4 giocatori: tu e i tuoi amici gestite una bancarella a una sagra di paese... nel caos più totale.
Si parte dal **Medioevo**: zuppe nel calderone da girare col mestolo, clienti che perdono la pazienza, cibo che vola.

**Da dove cominciare**
📌 Leggi le regole
📣 Segui gli annunci per le novità
🔍 Cerca una squadra in #cerco-squadra
🐞 Hai trovato un bug? Apri un post nel forum dei bug

Fatto con amore (e un po' di bruciato) da **Mattia e Daniele**.
"""

REGOLE = """# Regole della piazza 📌

**1.** Rispetto per tutti. Si scherza, non si offende.
**2.** Niente spam, pubblicità o link sospetti.
**3.** Niente contenuti NSFW, violenti o d'odio.
**4.** Bug nel forum dei bug, idee in #idee-e-ricette: aiutateci a non perdere niente.
**5.** Niente spoiler delle build di playtest fuori dalla categoria Playtest.
**6.** Le decisioni del Team sono finali (ma ascoltiamo tutto, giuriamo).

Buona sagra! 🍲
"""

ROADMAP = """# Roadmap 🗺️

**Fatto**
✅ Prototipo multiplayer online (fino a 4 giocatori)
✅ Borgo medievale con piazza della sagra
✅ Calderone da mescolare davvero, ricette e clienti con ordini

**In corso**
🔨 Seconda postazione (tagliere, spiedo)
🔨 Eventi caotici della serata
🔨 Personaggi dei giocatori

**Dopo**
⏳ Suoni e musica
⏳ Pagina Steam e wishlist
⏳ Nuove epoche: anni '50, oggi...
"""


async def costruisci(guild: discord.Guild, bot_id: int):
    print(f"Server: {guild.name}")

    # ---- ruoli
    ruoli = {r.name: r for r in guild.roles}
    for nome, colore, separato, menzionabile in RUOLI:
        if nome not in ruoli:
            perms = discord.Permissions.none()
            if nome == "Fondatori":
                perms = discord.Permissions(administrator=True)
            ruoli[nome] = await guild.create_role(
                name=nome, colour=discord.Colour(colore), hoist=separato,
                mentionable=menzionabile, permissions=perms, reason="SAGRA builder")
            print(f"  + ruolo {nome}")
    tutti = guild.default_role
    team, fond, play = ruoli["Team SAGRA"], ruoli["Fondatori"], ruoli["Playtester"]

    def permessi(accesso):
        V = discord.PermissionOverwrite
        if accesso == "solo-lettura":
            return {tutti: V(send_messages=False, add_reactions=True, create_public_threads=False),
                    team: V(send_messages=True), fond: V(send_messages=True)}
        if accesso == "team":
            return {tutti: V(view_channel=False), team: V(view_channel=True), fond: V(view_channel=True)}
        if accesso == "playtest":
            return {tutti: V(view_channel=False), play: V(view_channel=True),
                    team: V(view_channel=True), fond: V(view_channel=True)}
        return {}

    # ---- categorie e canali
    canali_creati = {}
    for nome_cat, acc_cat, canali in STRUTTURA:
        cat = discord.utils.get(guild.categories, name=nome_cat)
        if cat is None:
            cat = await guild.create_category(nome_cat, overwrites=permessi(acc_cat), reason="SAGRA builder")
            print(f"+ categoria {nome_cat}")
        for tipo, nome, accesso, extra in canali:
            esistente = discord.utils.get(cat.channels, name=nome if tipo != "testo" else nome.lower())
            if esistente is not None:
                canali_creati[nome] = esistente
                continue
            ow = permessi(accesso) or permessi(acc_cat)
            if tipo == "testo":
                ch = await guild.create_text_channel(nome, category=cat, topic=extra, overwrites=ow)
            elif tipo == "voce":
                ch = await guild.create_voice_channel(nome, category=cat, user_limit=extra, overwrites=ow)
            else:
                try:
                    ch = await guild.create_forum(nome, category=cat, topic=extra, overwrites=ow)
                except Exception:
                    # forum disattivati se il server non e' "Community": ripiego su un canale testo
                    ch = await guild.create_text_channel(nome, category=cat, topic=extra, overwrites=ow)
            canali_creati[nome] = ch
            print(f"  + {tipo} {nome}")

    # ---- messaggi fissati
    for nome, testo in (("👋・benvenuto", BENVENUTO), ("📌・regole", REGOLE), ("🗺️・roadmap", ROADMAP)):
        ch = canali_creati.get(nome)
        if isinstance(ch, discord.TextChannel):
            gia = [m async for m in ch.history(limit=5) if m.author.id == bot_id]
            if not gia:
                msg = await ch.send(testo)
                await msg.pin()
                print(f"  messaggio in {nome}")

    print("\nFatto! Ora assegnati il ruolo Fondatori (tasto destro sul tuo nome -> Ruoli).")


async def main():
    if not TOKEN or not GUILD_ID:
        print("Imposta DISCORD_TOKEN e GUILD_ID (vedi istruzioni in cima al file).")
        sys.exit(1)
    intents = discord.Intents.default()
    client = discord.Client(intents=intents)

    @client.event
    async def on_ready():
        try:
            guild = client.get_guild(int(GUILD_ID)) or await client.fetch_guild(int(GUILD_ID))
            await costruisci(guild, client.user.id)
        finally:
            await client.close()

    await client.start(TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
