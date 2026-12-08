"""ISM580 student project: run with python -m streamlit run app.py."""
import json
import os
import secrets
import sqlite3
from datetime import timedelta
from pathlib import Path
import streamlit as st
from coffee_data import MENU, TABLES, HOURS
from business_hours import slots_for
from reservations import available, reserve, mine, cancel, now_local

st.set_page_config(page_title='Super Fairline Coffee | ISM580', page_icon='☕', layout='wide')

def setting(key, default=''):
    try:
        return st.secrets.get(key, os.getenv(key, default))
    except FileNotFoundError:
        return os.getenv(key, default)

# Keep the logo beside app.py. Both common saved filenames are supported.
APP_DIR = Path(__file__).resolve().parent
LOGO_CANDIDATES = [
    APP_DIR / 'logo.png',
    APP_DIR / 'Super Fairline Coffee logo.png',
    APP_DIR / 'super_fairline_coffee_logo.png',
]
LOGO_PATH = next((path for path in LOGO_CANDIDATES if path.is_file()), None)


def show_logo(width=220):
    if LOGO_PATH is not None:
        st.image(str(LOGO_PATH), width=width)
    else:
        st.caption('To display your logo, save it as logo.png beside app.py.')


st.markdown('''<style>
.stApp {background:#fbf7ef;color:#30231c}
[data-testid="stSidebar"] {background:#ede3d4}
h1,h2,h3 {color:#432b20}
.stButton>button[kind="primary"] {background:#6b432c;border-color:#6b432c;color:white}
.hero {padding:2.3rem;border-radius:18px;background:#35261f;color:#fff5e5;margin-bottom:1.5rem}
.hero h1 {color:#fff5e5;font-size:3rem}.hero p {color:#e5d5bd;font-size:1.1rem}
</style>''', unsafe_allow_html=True)

if 'owner' not in st.session_state:
    st.session_state.owner = secrets.token_urlsafe(24)
if 'app_access' not in st.session_state:
    st.session_state.app_access = False
if not st.session_state.app_access:
    show_logo(width=300)
    st.title('Super Fairline Coffee')
    st.write('A welcoming place to connect, create, and enjoy your next cup.')
    st.caption('Independent ISM580 student project • Sample business data')
    with st.form('entry'):
        name = st.text_input('Your name', max_chars=80)
        code = st.text_input('Course access code', type='password')
        if st.form_submit_button('Enter the coffee house', type='primary'):
            if name.strip() and secrets.compare_digest(code, str(setting('COURSE_ACCESS_CODE', 'umdearborn'))):
                st.session_state.name = name.strip()
                st.session_state.app_access = True
                st.rerun()
            else:
                st.error('Enter your name and the correct course code.')
    st.caption('Assigned code: umdearborn · Classroom access gate only; this does not create an authenticated account.')
    st.stop()

with st.sidebar:
    show_logo(width=200)
    st.caption('SUPER FAIRLINE COFFEE · ISM580')
    st.write('Welcome,', st.session_state.name)
    page = st.radio('Explore', ['Coffee House', 'Menu & Prices', 'Smart Ordering', 'Cart & Checkout', 'Business Operations', 'Table Reservations', 'Coffee Assistant',
                              'Marketing AI', 'Data Analytics', 'Virtual Interview', 'Kitchen & Service', 'Business Model'], key='main_page')
    st.divider()
    st.caption('Sample hours · Detroit time')
    from business_hours import OPERATION_HOURS, is_open
    st.write('Today: '+OPERATION_HOURS[now_local().strftime('%A')])
    st.caption('Open now' if is_open() else 'Closed now')
    if st.button('Sign out'):
        st.session_state.clear()
        st.rerun()

if page == 'Coffee House':
    show_logo(width=320)
    st.markdown('''<div class="hero"><small>YOUR DAILY PAUSE, MADE BETTER.</small>
    <h1>Good coffee.<br>Great company.</h1>
    <p>A quiet corner to study. A table to catch up. A cup made just for you.</p></div>''', unsafe_allow_html=True)
    cols = st.columns(3)
    for col, title, body in zip(cols, ['Crafted with care', 'A seat for every moment', 'A little help, anytime'],
                               ['Explore coffee, tea, and fresh bakery favorites.',
                                'Find an available table and reserve a one-hour visit.',
                                'Ask our assistant about the menu, hours, or reservations.']):
        with col:
            with st.container(border=True):
                st.subheader(title)
                st.write(body)
    st.subheader('Make yourself at home')
    st.write('Fairlane Coffee House is a fictional neighborhood café built as a business application for ISM580. Our concept combines a welcoming café experience with digital services that reduce routine customer inquiries and simplify reservations.')
    st.info('All prices, opening hours, tables, and café descriptions are editable demonstration data.')

elif page == 'Smart Ordering':
    from smart_ordering_page import render as render_smart_ordering
    render_smart_ordering(setting)

elif page == 'Cart & Checkout':
    from checkout_page import render
    render()

elif page == 'Menu & Prices':
    from menu_gallery import render
    render()

elif page == 'Table Reservations':
    st.title('A place for your next moment')
    st.write('Secure your perfect spot for a gathering, a study session, or a quiet cup. Each reservation lasts one hour.')
    st.caption('Detroit local time • Demonstration bookings • No payment required')
    day = st.date_input('Visit date', min_value=now_local().date(), max_value=now_local().date() + timedelta(days=90))
    slots = [s for s in slots_for(day) if str(day) > str(now_local().date()) or s > now_local().strftime('%H:%M')]
    if not slots:
        st.info('No remaining times today. Choose a later date.')
    else:
        slot = st.selectbox('Available time slots', slots)
        guests = st.number_input('Number of guests', min_value=1, max_value=6, step=1)
        tables = available(day, slot, guests)
        st.metric('Available tables for your party', len(tables))
        if tables:
            with st.form('booking'):
                table = st.selectbox('Choose your table', tables)
                guest = st.text_input('Reservation name', value=st.session_state.name, max_chars=80)
                if st.form_submit_button('Confirm reservation', type='primary'):
                    try:
                        identifier = reserve(st.session_state.owner, guest, day, slot, table, int(guests))
                        st.session_state.booking_notice = f'Reservation {identifier} confirmed: {day}, {slot}, {table}.'
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.warning('That table was just booked. Change the time or reload to refresh availability.')
                    except ValueError as exc:
                        st.error(str(exc))
        else:
            st.warning('No suitable tables at this time. Try another slot or date.')
    if st.session_state.get('booking_notice'):
        st.success(st.session_state.pop('booking_notice'))
    st.subheader('Your reservations in this session')
    records = mine(st.session_state.owner)
    if records:
        st.dataframe(records, hide_index=True, use_container_width=True)
        selected = st.selectbox('Reservation to cancel', [r['id'] for r in records])
        if st.button('Cancel selected reservation'):
            cancel(st.session_state.owner, selected)
            st.rerun()
    else:
        st.caption('No reservations in this session yet.')
    st.caption('Bookings remain in SQLite after a restart. This demo can manage bookings only during the current browser session; reopening or signing out loses access to that session’s bookings.')

elif page == 'Coffee Assistant':
    import json
    from ai_config import enabled, configuration, stream_chat
    from coffee_data import CATALOG
    st.title('Fairlane_Chatbot')
    live = enabled(setting)
    st.caption('Live AI · OpenRouter · '+configuration(setting)[1] if live else 'Rules-based demonstration · No external AI calls')
    st.write('Ask about our products, hours, location, or how to reserve a table.')
    if live:
        st.info('When you send a message, recent chat messages are sent to OpenRouter and its model provider. No reservation records or names are included automatically.')
    if st.button('Clear conversation'):
        st.session_state.chatbot_messages = []
    messages = st.session_state.setdefault('chatbot_messages', [])
    for message in messages:
        with st.chat_message(message['role']):
            st.markdown(message['content'])
    prompt = st.chat_input('Chat with Fairlane_Chatbot', max_chars=1500)
    if prompt:
        messages.append({'role': 'user', 'content': prompt})
        with st.chat_message('user'):
            st.markdown(prompt)
        with st.chat_message('assistant'):
            if live:
                context = ('Your name is Fairlane_Chatbot, an intelligent attendant for a fictional ISM580 coffee house. '
                           'Use only this business information: address=' + str(setting('BUSINESS_ADDRESS', 'Not provided')) +
                           '; menu=' + json.dumps(CATALOG) + '; hours=' + HOURS +
                           '. Recommend available menu products based on stated preferences. Prices are USD. '
                           'The supplied nutrition figures are course sample data. Do not invent ingredients, '
                           'allergen information, prices, addresses, discounts, stock, or live availability. '
                           'Direct reservations to Table Reservations and orders to Cart & Checkout after adding items. '
                           'You cannot create bookings, fulfill orders, change records, or confirm transactions. '
                           'Tell users to verify allergen concerns with staff. Answer in the user’s language.')
                try:
                    response = st.write_stream(stream_chat(setting, context, messages))
                    if not response:
                        response = 'No response was returned. Please try again.'
                except Exception:
                    response = 'The AI service is unavailable. Check the OpenRouter key, model availability, and quota. You can still use the menu and reservation pages.'
                    st.error(response)
            else:
                q = prompt.casefold()
                if any(w in q for w in ['allerg', 'ingredient', 'gluten', 'dairy', 'nut']):
                    response = 'Ingredient and allergen information is not available. Please confirm with café staff before ordering.'
                elif any(w in q for w in ['reserv', 'book', 'table', 'cancel', 'available']):
                    response = 'Open Table Reservations and choose a date, time, party size, and available table. Use the form to confirm or cancel. The chatbot cannot change bookings.'
                elif any(w in q for w in ['hour', 'open', 'close', 'time']):
                    response = HOURS
                elif any(w in q for w in ['address', 'location', 'where']):
                    response = str(setting('BUSINESS_ADDRESS', 'The business address has not been provided.'))
                elif any(w in q for w in ['menu', 'price', 'cost', 'coffee', 'tea', 'latte', 'espresso', 'muffin', 'croissant', 'brew', 'cappuccino', 'americano', 'smoothie', 'cookie', 'brownie', 'donut']):
                    response = '\n'.join(f"• {m['Item']}: ${m['Price']:.2f}" for m in MENU)
                else:
                    response = 'This rules-based demo answers basic menu, location, hours, and reservation questions. Configure OPENROUTER_API_KEY to enable the customized AI assistant.'
                st.markdown(response)
        messages.append({'role': 'assistant', 'content': response})
        st.session_state.chatbot_messages = messages[-24:]

if page in ['Business Operations', 'Marketing AI', 'Data Analytics', 'Virtual Interview', 'Kitchen & Service', 'Business Model']:
    from advanced_pages import render
    render(page, setting)

st.divider()
st.caption('Fairlane Coffee House · Independent ISM580 student project · Python + Streamlit + SQLite')
