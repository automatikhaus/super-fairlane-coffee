"""Editable sample business data; not the professor's actual coffee shop data."""
import json
from pathlib import Path
CATALOG = json.loads(Path(__file__).with_name('menu.json').read_text(encoding='utf-8'))
MENU = [{'Item': i['name'] + (' · ' + v['size'] if v['size'] else ''),
         'Category': cat['name'], 'Price': v['price']}
        for cat in CATALOG['categories'] for i in cat['items'] for v in i['variants']]

TABLES = {'Window table · 2 seats': 2, 'Corner table · 2 seats': 2,
          'Community table · 6 seats': 6, 'Lounge table · 4 seats': 4}
from business_hours import OPERATION_HOURS
HOURS = '; '.join(f'{day}: {hours}' for day, hours in OPERATION_HOURS.items()) + '. One-hour reservations end by closing.'
