"""SQLite enforces one reservation per table/date/hour, including concurrent requests."""
import os
import sqlite3
import uuid
from datetime import datetime, date
from pathlib import Path
from zoneinfo import ZoneInfo
from coffee_data import TABLES
from business_hours import slots_for

DB_PATH = Path(os.getenv('COFFEE_DB_PATH', str(Path(__file__).with_name('coffee.db'))))

def now_local():
    return datetime.now(ZoneInfo('America/Detroit'))

def connection():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('''CREATE TABLE IF NOT EXISTS reservations (
        id TEXT PRIMARY KEY, owner TEXT NOT NULL, guest TEXT NOT NULL,
        day TEXT NOT NULL, slot TEXT NOT NULL, table_name TEXT NOT NULL,
        guests INTEGER NOT NULL, UNIQUE(day, slot, table_name))''')
    conn.commit()
    return conn

def available(day, slot, guests):
    with connection() as conn:
        busy = {r[0] for r in conn.execute(
            'SELECT table_name FROM reservations WHERE day=? AND slot=?', (str(day), slot))}
    return [t for t, seats in TABLES.items() if seats >= guests and t not in busy]

def reserve(owner, guest, day, slot, table, guests):
    if not guest.strip() or not owner or table not in TABLES or slot not in slots_for(date.fromisoformat(str(day))):
        raise ValueError('Please complete all reservation details.')
    if not isinstance(guests, int) or not 1 <= guests <= TABLES[table]:
        raise ValueError('The selected table cannot accommodate this party.')
    start = datetime.fromisoformat(f'{day}T{slot}').replace(tzinfo=ZoneInfo('America/Detroit'))
    if start <= now_local():
        raise ValueError('Please select a future time.')
    identifier = uuid.uuid4().hex[:12].upper()
    with connection() as conn:
        conn.execute('INSERT INTO reservations VALUES (?,?,?,?,?,?,?)',
                     (identifier, owner, guest.strip(), str(day), slot, table, guests))
    return identifier

def mine(owner):
    with connection() as conn:
        return [dict(r) for r in conn.execute(
            'SELECT id, guest, day, slot, table_name, guests FROM reservations WHERE owner=? ORDER BY day, slot', (owner,))]

def cancel(owner, identifier):
    with connection() as conn:
        return conn.execute('DELETE FROM reservations WHERE owner=? AND id=?', (owner, identifier)).rowcount
