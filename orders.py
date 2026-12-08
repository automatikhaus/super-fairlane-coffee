"""Demo order persistence with integer-cent totals and guarded status transitions."""
import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from reservations import connection

STATUSES = ['Received', 'Preparing', 'Ready', 'Served']

def db():
    conn = connection()
    conn.execute('''CREATE TABLE IF NOT EXISTS orders (
      id TEXT PRIMARY KEY, owner TEXT NOT NULL, created TEXT NOT NULL,
      items TEXT NOT NULL, total_cents INTEGER NOT NULL,
      status TEXT NOT NULL DEFAULT 'Received', updated TEXT NOT NULL)''')
    conn.commit()
    return conn

def cents(value):
    return int(Decimal(str(value)) * 100)

def submit(owner, items):
    if not owner or not items:
        raise ValueError('Add at least one item.')
    for item in items:
        if not isinstance(item['quantity'], int) or not 1 <= item['quantity'] <= 50:
            raise ValueError('Quantity must be between 1 and 50.')
    total = sum(i['unit_cents'] * i['quantity'] for i in items)
    identifier=uuid.uuid4().hex[:12].upper()
    stamp=datetime.now(timezone.utc).isoformat()
    with db() as conn:
        conn.execute('INSERT INTO orders VALUES (?,?,?,?,?,?,?)',
                     (identifier,owner,stamp,json.dumps(items),total,'Received',stamp))
    return identifier

def records(owner=None):
    with db() as conn:
        rows=conn.execute('SELECT * FROM orders'+(' WHERE owner=?' if owner else '')+' ORDER BY created DESC', (owner,) if owner else ()).fetchall()
    return [{**dict(row),'items':json.loads(row['items'])} for row in rows]

def advance(identifier, expected):
    if expected not in STATUSES[:-1]:
        return False
    with db() as conn:
        changed=conn.execute('UPDATE orders SET status=?, updated=? WHERE id=? AND status=?',
            (STATUSES[STATUSES.index(expected)+1],datetime.now(timezone.utc).isoformat(),identifier,expected)).rowcount
    return bool(changed)
