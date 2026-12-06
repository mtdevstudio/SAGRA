# 🍲 SAGRA BOT

Il bot del server Discord di **SAGRA** (MTDEVSTUDIO). 97 comandi, tutti in italiano, a tema sagra.

| Area | Cosa fa |
|---|---|
| ⚙️ Setup | `/setup server` costruisce ruoli, categorie e canali e li collega al bot · `/setup pannelli` mette i bottoni |
| 🛡️ Moderazione | ban, kick, timeout, warn con punizioni automatiche (3 = timeout 1h, 5 = kick), pulizia, slowmode, blocco canali |
| 🤖 Automod | anti-spam, anti-link (con siti permessi), anti-inviti, parole vietate, menzioni di massa, maiuscole |
| 📋 Log | messaggi cancellati/modificati, entrate/uscite, ruoli, soprannomi, vocali, ban, ticket |
| 👋 Benvenuto | card illustrata con l'avatar, addio, ruolo automatico, verifica col bottone (anti-raid) |
| 🎫 Ticket | Supporto / Bug grave / Collaborazioni → canale privato, chiusura con trascrizione in DM e nel log |
| 💡 Idee e bug | `/suggerisci` e `/bug` con moduli, voti 👍👎, thread di discussione, `/stato` per lo staff (avvisa l'autore in DM) |
| 🧪 Playtest | candidature con modulo, lo staff accetta/rifiuta coi bottoni, `/playtest annuncia` nuova build (anche in DM) |
| 🔍 Cerco squadra | `/cercosquadra` con codice partita e posti, bottone Unisciti, si chiude da solo |
| 🎁 Giveaway e 📊 sondaggi | bottoni, estrazione/chiusura automatica, reroll |
| ⭐ Bancone d'oro | i messaggi con 3+ stelle finiscono in un canale delle leggende |
| ⭐ Livelli | XP scrivendo e in vocale, card del livello, classifica, ruoli premio, titoli (da Lavapiatti a Divinità del calderone) |
| 🪙 Economia | `/daily` con serie, `/lavora`, `/scommetti`, `/ruba`, `/regala`, bottega di ruoli |
| 🍳 Minigioco | `/cucina`: arriva un ordine, metti gli ingredienti, taglia, mescola/gira lo spiedo e servi prima che il cliente si arrabbi |
| 📣 Annunci | `/annuncio`, `/devlog` numerati, `/changelog`, `/embed`, `/di`, `/modifica` |
| 🔀 GitHub | i commit del gioco arrivano da soli in #git-commit, `/github` |
| 🎮 Steam | `/steam gioco` (prezzo, recensioni), `/steam news`, news automatiche del vostro gioco quando avrete la pagina |
| 😂 Divertimento | `/strega`, `/ricetta`, `/insulta`, `/gogna`, `/schiaffo`, `/compatibilita`, dadi... |
| 🧰 Utilità | `/promemoria`, `/afk`, `/tag` (risposte pronte/FAQ), info server/utente, avatar, contatore membri |

---

## 1. Crea il bot su Discord (5 minuti)

1. Vai su https://discord.com/developers/applications → **New Application** → nome `SAGRA` (o riusa "SAGRA Builder").
2. Scheda **Bot**:
   - **Reset Token** → copia il token. **Non mandarlo a nessuno e non metterlo su GitHub.**
   - Più giù accendi **SERVER MEMBERS INTENT** e **MESSAGE CONTENT INTENT** → Save. *(Senza questi due il bot non parte.)*
3. Scheda **OAuth2 → URL Generator**: spunta `bot` e `applications.commands`, poi permesso **Administrator**. Apri il link e aggiungi il bot al server.
4. Su Discord: **Impostazioni server → Ruoli** → trascina il ruolo del bot **in cima** (sotto solo a Fondatori). Se sta in basso non può dare ruoli né moderare.
5. Copia l'ID del server: Impostazioni utente → Avanzate → **Modalità sviluppatore** ON → tasto destro sul server → **Copia ID server**.

## 2. Hosting gratis su Wispbyte

1. Crea il server **Python** (512 MB bastano).
2. Scheda **Startup / Avvio**:
   - file da avviare (`PY_FILE` / "App py file"): `bot.py`
   - file dei requisiti (`REQUIREMENTS_FILE`): `requirements.txt`
   - versione di Python (docker image): **3.11 o più recente**
3. Scheda **Files**: carica `sagra-bot.zip` → tasto destro → **Unarchive/Estrai**. I file (`bot.py`, `cogs/`, `core/`...) devono stare nella cartella principale, non dentro una sottocartella: se finiscono in `sagra-bot/`, spostali su.
4. Sempre in **Files**: **New File** → nome `.env` → incolla:
   ```
   DISCORD_TOKEN=il_token_del_bot
   GUILD_ID=id_del_server
   GITHUB_TOKEN=
   GITHUB_REPO=mtdevstudio/sagra
   ```
5. **Console** → **Start**. Quando vedi `Online come SAGRA#...` è vivo.
6. Ricordati: su Wispbyte gratis devi **entrare nel pannello almeno ogni 2 settimane**, altrimenti lo fermano.

> Altri hosting gratis funzionano uguale (bot-hosting.net, Oracle Cloud Always Free, la tua VPS): servono Python 3.11+, `pip install -r requirements.txt`, il file `.env` e `python bot.py`. Se un hosting chiede una porta web, aggiungi `PORT=8080` nel `.env`.

## 3. Primo avvio sul server

1. `/setup server` → crea tutto (ruoli, canali, categorie Ticket/Playtest/Sviluppo, contatore) e collega i canali al bot. Non duplica quello che esiste già.
2. `/setup pannelli` → verifica, scelta notifiche, ticket, candidature playtest.
3. Datti il ruolo **Fondatori** (e a Daniele).
4. Facoltativo:
   - `/automod parola` per le parole vietate, `/automod filtro link acceso:True` per bloccare i link;
   - `/bottega aggiungi` per vendere ruoli con le monete;
   - `/livelli ruolo` per i ruoli premio;
   - `/tag-crea requisiti ...` per le FAQ.
5. `/config mostra` per vedere tutto, `/config canale` e `/config ruolo` per cambiare.

**Notifiche GitHub:** il repo è privato, quindi serve un token. Su GitHub → Settings → Developer settings → Fine-grained tokens → accesso in sola lettura a `mtdevstudio/sagra` (Contents: Read) → mettilo in `GITHUB_TOKEN`.

**Steam:** quando avrete la pagina, `/config imposta steam_app_id 1234567` e le news arrivano da sole in #steam.

## Avvio sul tuo PC (per provarlo)

```
pip install -r requirements.txt
copy .env.example .env      (poi apri .env e incolla il token)
python bot.py
```

## Struttura

```
bot.py            avvio, caricamento moduli, errori, sincronizzazione comandi
core/db.py        database SQLite (data/sagra.db, si crea da solo)
core/util.py      canali/ruoli configurabili, controllo staff, log
core/immagini.py  card di benvenuto e del livello (Pillow, font Lilita One OFL)
cogs/*.py         un file per funzione: aggiungi o togli moduli dalla lista MODULI in bot.py
```

Il database sta in `data/sagra.db`: **non cancellarlo**, ci sono livelli, monete, warn e impostazioni. Per fare un backup basta scaricare quel file.
