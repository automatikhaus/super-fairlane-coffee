from pathlib import Path
import streamlit as st
from coffee_data import CATALOG

ASSETS = Path(__file__).resolve().parent / 'assets' / 'menu'

def product_image(product_id, width=220):
    path = ASSETS / (product_id + '.png')
    if path.is_file():
        st.image(str(path), width=width)

def render():
    st.title('Menu & Prices')
    st.caption('Illustrative AI-generated pictures · Sample menu · USD · Tax not included')
    category = st.selectbox('Category', ['All'] + [c['name'] for c in CATALOG['categories']])
    search = st.text_input('Search the menu', placeholder='Try latte or brownie').casefold()
    matches = [(cat, item) for cat in CATALOG['categories'] for item in cat['items']
               if (category == 'All' or cat['name'] == category) and search in item['name'].casefold()]
    if not matches:
        st.info('No matching products. Try another search.')
    columns = st.columns(3)
    for index, (cat, item) in enumerate(matches):
        with columns[index % 3]:
            with st.container(border=True):
                product_image(item['id'])
                st.subheader(item['name'])
                st.caption(cat['name'])
                if item['description']: st.write(item['description'])
                for variant in item['variants']:
                    st.write(f"{variant['size'] or 'Standard serving'} — **${variant['price']:.2f}**")
                if item.get('flavors'): st.caption('Flavors: ' + ', '.join(item['flavors']))
    st.caption('Pictures illustrate product types; actual presentation and ingredients may differ. Confirm allergens with staff. Order in Smart Ordering or Business Operations → Purchase.')
