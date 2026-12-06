"""Colori, emoji e piccole utilita' per gli embed: tutto il bot ha lo stesso stile della sagra."""
import discord
from datetime import datetime, timezone

ORO = 0xDCA54C
ARANCIO = 0xE8853A
VERDE = 0x6BBF59
ROSSO = 0xE5533D
BLU = 0x4A8FD8
CREMA = 0xF5E6C8
GRIGIO = 0x8A7F72


def embed(titolo: str = None, testo: str = None, colore: int = ORO, **kw) -> discord.Embed:
    e = discord.Embed(title=titolo, description=testo, colour=colore, **kw)
    return e


def ok(testo: str) -> discord.Embed:
    return discord.Embed(description=f"✅ {testo}", colour=VERDE)


def errore(testo: str) -> discord.Embed:
    return discord.Embed(description=f"❌ {testo}", colour=ROSSO)


def info(testo: str) -> discord.Embed:
    return discord.Embed(description=testo, colour=ORO)


def adesso() -> datetime:
    return datetime.now(timezone.utc)


def ts(dt_or_epoch, stile: str = "R") -> str:
    """Timestamp di Discord: si vede nell'ora locale di chi legge."""
    if isinstance(dt_or_epoch, datetime):
        dt_or_epoch = dt_or_epoch.timestamp()
    return f"<t:{int(dt_or_epoch)}:{stile}>"


def durata(testo: str) -> int | None:
    """'10m', '2h', '1d', '1h30m', '45s' -> secondi. None se non valida."""
    testo = (testo or "").strip().lower().replace(" ", "")
    if not testo:
        return None
    unita = {"s": 1, "m": 60, "h": 3600, "o": 3600, "d": 86400, "g": 86400, "w": 604800, "set": 604800}
    tot, num = 0, ""
    i = 0
    while i < len(testo):
        c = testo[i]
        if c.isdigit():
            num += c
            i += 1
            continue
        if not num:
            return None
        if testo.startswith("set", i):
            tot += int(num) * 604800; i += 3
        elif c in unita:
            tot += int(num) * unita[c]; i += 1
        else:
            return None
        num = ""
    if num:
        tot += int(num) * 60   # numero senza unita' = minuti
    return tot if tot > 0 else None


def formatta_durata(sec: int) -> str:
    parti = []
    for n, s in (("g", 86400), ("h", 3600), ("m", 60), ("s", 1)):
        if sec >= s:
            parti.append(f"{sec // s}{n}")
            sec %= s
    return " ".join(parti) or "0s"


def barra(valore: float, lunghezza: int = 12) -> str:
    valore = max(0.0, min(1.0, valore))
    pieni = round(valore * lunghezza)
    return "▰" * pieni + "▱" * (lunghezza - pieni)
