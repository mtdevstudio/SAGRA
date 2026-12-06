"""Database SQLite (un file in data/sagra.db). Niente server da installare."""
import json
import os
import aiosqlite

SCHEMA = """
CREATE TABLE IF NOT EXISTS config (
    guild_id INTEGER, chiave TEXT, valore TEXT,
    PRIMARY KEY (guild_id, chiave)
);
CREATE TABLE IF NOT EXISTS warns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id INTEGER, user_id INTEGER, mod_id INTEGER, motivo TEXT, ts REAL
);
CREATE TABLE IF NOT EXISTS livelli (
    guild_id INTEGER, user_id INTEGER, xp INTEGER DEFAULT 0, livello INTEGER DEFAULT 0,
    ultimo REAL DEFAULT 0, messaggi INTEGER DEFAULT 0,
    PRIMARY KEY (guild_id, user_id)
);
CREATE TABLE IF NOT EXISTS economia (
    guild_id INTEGER, user_id INTEGER, monete INTEGER DEFAULT 0,
    ultimo_daily REAL DEFAULT 0, ultimo_lavoro REAL DEFAULT 0, ultima_cucina REAL DEFAULT 0,
    ultimo_furto REAL DEFAULT 0, serie_daily INTEGER DEFAULT 0, inventario TEXT DEFAULT '[]',
    PRIMARY KEY (guild_id, user_id)
);
CREATE TABLE IF NOT EXISTS negozio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id INTEGER, nome TEXT, prezzo INTEGER, ruolo_id INTEGER, descrizione TEXT
);
CREATE TABLE IF NOT EXISTS ticket (
    channel_id INTEGER PRIMARY KEY, guild_id INTEGER, user_id INTEGER, tipo TEXT,
    aperto INTEGER DEFAULT 1, creato REAL, numero INTEGER
);
CREATE TABLE IF NOT EXISTS suggerimenti (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id INTEGER, channel_id INTEGER, message_id INTEGER, user_id INTEGER,
    testo TEXT, tipo TEXT, stato TEXT DEFAULT 'nuovo', voti_su TEXT DEFAULT '[]', voti_giu TEXT DEFAULT '[]', ts REAL
);
CREATE TABLE IF NOT EXISTS giveaway (
    message_id INTEGER PRIMARY KEY, guild_id INTEGER, channel_id INTEGER, premio TEXT,
    vincitori INTEGER, fine REAL, host_id INTEGER, finito INTEGER DEFAULT 0,
    partecipanti TEXT DEFAULT '[]', ruolo_richiesto INTEGER
);
CREATE TABLE IF NOT EXISTS sondaggi (
    message_id INTEGER PRIMARY KEY, guild_id INTEGER, channel_id INTEGER, domanda TEXT,
    opzioni TEXT, voti TEXT DEFAULT '{}', fine REAL, finito INTEGER DEFAULT 0, autore_id INTEGER
);
CREATE TABLE IF NOT EXISTS promemoria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER, channel_id INTEGER, guild_id INTEGER, testo TEXT, quando REAL
);
CREATE TABLE IF NOT EXISTS playtest (
    guild_id INTEGER, user_id INTEGER, piattaforma TEXT, disponibilita TEXT, note TEXT,
    stato TEXT DEFAULT 'in attesa', ts REAL,
    PRIMARY KEY (guild_id, user_id)
);
CREATE TABLE IF NOT EXISTS squadre (
    message_id INTEGER PRIMARY KEY, guild_id INTEGER, channel_id INTEGER, host_id INTEGER,
    codice TEXT, posti INTEGER, membri TEXT DEFAULT '[]', nota TEXT, fine REAL, chiusa INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS tag (
    guild_id INTEGER, nome TEXT, contenuto TEXT, autore_id INTEGER, usi INTEGER DEFAULT 0,
    PRIMARY KEY (guild_id, nome)
);
CREATE TABLE IF NOT EXISTS stelle (
    message_id INTEGER PRIMARY KEY, guild_id INTEGER, star_message_id INTEGER, conteggio INTEGER
);
CREATE TABLE IF NOT EXISTS ruoli_livello (
    guild_id INTEGER, livello INTEGER, ruolo_id INTEGER,
    PRIMARY KEY (guild_id, livello)
);
CREATE TABLE IF NOT EXISTS stato_feed (
    chiave TEXT PRIMARY KEY, valore TEXT
);
"""


class Database:
    def __init__(self, percorso: str = "data/sagra.db"):
        self.percorso = percorso
        self.conn: aiosqlite.Connection | None = None

    async def apri(self):
        os.makedirs(os.path.dirname(self.percorso) or ".", exist_ok=True)
        self.conn = await aiosqlite.connect(self.percorso)
        self.conn.row_factory = aiosqlite.Row
        await self.conn.executescript(SCHEMA)
        await self.conn.commit()

    async def chiudi(self):
        if self.conn:
            await self.conn.close()

    # ---------------------------------------------------------------- query generiche
    async def esegui(self, sql: str, *args):
        cur = await self.conn.execute(sql, args)
        await self.conn.commit()
        return cur.lastrowid

    async def una(self, sql: str, *args):
        cur = await self.conn.execute(sql, args)
        return await cur.fetchone()

    async def tutte(self, sql: str, *args):
        cur = await self.conn.execute(sql, args)
        return await cur.fetchall()

    # ---------------------------------------------------------------- config per server
    async def get(self, guild_id: int, chiave: str, default=None):
        r = await self.una("SELECT valore FROM config WHERE guild_id=? AND chiave=?", guild_id, chiave)
        if r is None:
            return default
        try:
            return json.loads(r["valore"])
        except Exception:
            return r["valore"]

    async def set(self, guild_id: int, chiave: str, valore):
        await self.esegui(
            "INSERT INTO config (guild_id, chiave, valore) VALUES (?,?,?) "
            "ON CONFLICT(guild_id, chiave) DO UPDATE SET valore=excluded.valore",
            guild_id, chiave, json.dumps(valore))

    async def togli(self, guild_id: int, chiave: str):
        await self.esegui("DELETE FROM config WHERE guild_id=? AND chiave=?", guild_id, chiave)

    async def tutta_config(self, guild_id: int) -> dict:
        rows = await self.tutte("SELECT chiave, valore FROM config WHERE guild_id=?", guild_id)
        out = {}
        for r in rows:
            try:
                out[r["chiave"]] = json.loads(r["valore"])
            except Exception:
                out[r["chiave"]] = r["valore"]
        return out

    # ---------------------------------------------------------------- stato dei feed (GitHub, Steam)
    async def stato(self, chiave: str, default=None):
        r = await self.una("SELECT valore FROM stato_feed WHERE chiave=?", chiave)
        return r["valore"] if r else default

    async def set_stato(self, chiave: str, valore: str):
        await self.esegui("INSERT INTO stato_feed (chiave, valore) VALUES (?,?) "
                          "ON CONFLICT(chiave) DO UPDATE SET valore=excluded.valore", chiave, valore)
