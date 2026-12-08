"""Atomic, idempotent demo payments. Existing unpaid orders remain separate."""
import json
import uuid
from datetime import datetime, timezone
from orders import db, cents
from coffee_data import CATALOG

METHODS = ['Demo card', 'Demo cash', 'Demo mobile wallet']

def connection():
    conn = db()
    conn.execute("""CREATE TABLE IF NOT EXISTS purchases (
        id TEXT PRIMARY KEY, order_id TEXT NOT NULL UNIQUE,
        checkout_key TEXT NOT NULL UNIQUE, owner TEXT NOT NULL,
        paid_at TEXT NOT NULL, method TEXT NOT NULL,
        subtotal_cents INTEGER NOT NULL, tax_cents INTEGER NOT NULL,
        total_cents INTEGER NOT NULL, items TEXT NOT NULL,
        payment_status TEXT NOT NULL DEFAULT 'Demo paid')""")
    conn.commit()
    return conn

def validated_items(items):
    if not items:
        raise ValueError('Your cart is empty.')
    lookup = {i['name']: (cat['name'], i) for cat in CATALOG['categories'] for i in cat['items']}
    result = []
    for line in items:
        if line.get('product') not in lookup:
            raise ValueError('A product is no longer on the menu. Remove it and choose again.')
        category, product = lookup[line['product']]
        variant = next((v for v in product['variants'] if v['size'] == line.get('size')), None)
        quantity = line.get('quantity')
        if type(quantity) is not int or not 1 <= quantity <= 50 or variant is None:
            raise ValueError('Confirm each size and quantity (1–50).')
        flavor = line.get('flavor') or ''
        if (product.get('flavors') and flavor not in product['flavors']) or (not product.get('flavors') and flavor):
            raise ValueError('Confirm a valid menu flavor.')
        unit = cents(variant['price'])
        if line.get('unit_cents') != unit:
            raise ValueError('A menu price changed. Remove the item and add it again to confirm the new price.')
        result.append(dict(product_id=product['id'], product=product['name'], category=category,
            size=variant['size'], flavor=flavor, quantity=quantity, unit_cents=unit,
            special=str(line.get('special', ''))[:300]))
    return result

def pay(owner, items, method, checkout_key):
    if not owner or not checkout_key or method not in METHODS:
        raise ValueError('Invalid checkout details.')
    conn = connection()
    try:
        conn.execute('BEGIN IMMEDIATE')
        prior = conn.execute('SELECT id, owner FROM purchases WHERE checkout_key=?', (checkout_key,)).fetchone()
        if prior:
            if prior['owner'] != owner:
                raise ValueError('This checkout belongs to another session.')
            conn.commit()
            return prior['id']
        lines = validated_items(items)
        subtotal = sum(i['unit_cents'] * i['quantity'] for i in lines)
        stamp = datetime.now(timezone.utc).isoformat()
        purchase_id, order_id = uuid.uuid4().hex[:12].upper(), uuid.uuid4().hex[:12].upper()
        encoded = json.dumps(lines)
        conn.execute('INSERT INTO orders (id,owner,created,items,total_cents,status,updated) VALUES (?,?,?,?,?,?,?)',
                     (order_id, owner, stamp, encoded, subtotal, 'Received', stamp))
        conn.execute('INSERT INTO purchases (id,order_id,checkout_key,owner,paid_at,method,subtotal_cents,tax_cents,total_cents,items) VALUES (?,?,?,?,?,?,?,?,?,?)',
                     (purchase_id,order_id,checkout_key,owner,stamp,method,subtotal,0,subtotal,encoded))
        conn.commit()
        return purchase_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def purchases(owner=None):
    conn = connection()
    try:
        rows = conn.execute('SELECT * FROM purchases' + (' WHERE owner=?' if owner else '') +
            ' ORDER BY paid_at DESC', (owner,) if owner else ()).fetchall()
        return [{**dict(row), 'items': json.loads(row['items'])} for row in rows]
    finally:
        conn.close()
