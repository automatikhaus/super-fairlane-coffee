"""Streamlit UI for Smart Ordering; shares the existing session cart."""
import json
import uuid

import streamlit as st

from ai_config import complete, enabled, configuration
from coffee_data import CATALOG
from smart_ordering import (
    eligible_drinks, default_recommendations, validate_recommendations,
    parse_demo_order, validate_order_draft, cart_line, products,
    RECOMMENDER_SYSTEM, ORDER_SYSTEM,
)


def go_to_cart():
    # Widget callback runs before the next app render.
    st.session_state.main_page = 'Cart & Checkout'


def cart_summary():
    cart = st.session_state.setdefault('cart', [])
    total = sum(line['quantity'] * line['unit_cents'] for line in cart)
    st.caption(f"Current cart: {sum(line['quantity'] for line in cart)} items · ${total / 100:.2f} before tax")
    st.button('Review Cart & Checkout', on_click=go_to_cart, key='smart_go_cart')
    st.caption('Open Cart & Checkout to review items and pay with the demo payment button.')


def render_recommender(setting, live):
    st.subheader('Find your next favorite drink')
    st.write('Choose a few preferences. We will suggest menu items within your per-drink budget.')
    with st.form('drink_finder'):
        a, b = st.columns(2)
        temperature = a.selectbox('Temperature', ['Any', 'Hot', 'Cold'])
        strength = b.selectbox('Coffee flavor strength', ['Any', 'Mild', 'Balanced', 'Bold'])
        taste = a.selectbox('Taste preference', ['Any', 'Coffee-forward', 'Creamy', 'Sweet', 'Fruity'])
        budget = b.number_input('Maximum price per drink (USD)', min_value=0.0, max_value=100.0, value=5.0, step=0.25)
        notes = st.text_input('Anything else you enjoy? (optional)', max_chars=500,
                              placeholder='For example: something refreshing for an afternoon break')
        requested = st.form_submit_button('Find My Drink', type='primary')
    st.caption('Strength means taste, not measured caffeine. These are editable merchandising labels, not dietary guarantees. Drinks without a confirmed temperature/strength label only appear with Any for that filter.')
    if requested:
        candidates = eligible_drinks(CATALOG, temperature, strength, taste, budget)
        suggestions = default_recommendations(candidates)
        label = 'Menu-based matching · No AI call'
        warning = None
        if live and candidates:
            try:
                with st.spinner('Finding drinks from your menu…'):
                    text = complete(setting, RECOMMENDER_SYSTEM,
                        json.dumps({'preferences': {'temperature': temperature, 'strength': strength,
                            'taste': taste, 'budget_usd': budget, 'notes': notes}, 'eligible_candidates': candidates}),
                        max_tokens=1200)
                    suggestions = validate_recommendations(text, candidates)
                label = 'AI recommendations · Validated against your menu filters'
            except Exception:
                warning = 'The AI response was unavailable or could not be validated. Showing menu-based matches instead.'
        elif notes.strip() and not live:
            warning = 'Extra notes need live AI to interpret. These matches use your selected filters only.'
        st.session_state.drink_matches = {'id': uuid.uuid4().hex, 'rows': suggestions,
            'mode': label, 'warning': warning, 'added': [],
            'filters': {'temperature':temperature,'strength':strength,'taste':taste,'budget':budget},
            'preferences': f'{temperature} · {strength} · {taste} · up to ${budget:.2f} per drink'}
    result = st.session_state.get('drink_matches')
    if not result:
        return
    st.caption('Results for: ' + result['preferences'])
    st.caption(result['mode'])
    if result['warning']:
        st.info(result['warning'])
    if not result['rows']:
        st.info('No drink matches all those filters. Try Any, or increase your per-drink budget. No substitute was selected.')
        return
    current_keys = {(row['product_id'], row['variant_index']) for row in eligible_drinks(CATALOG, **result['filters'])}
    for index, row in enumerate(result['rows']):
        prefix = f"drink_{result['id']}_{index}"
        # Resolve each saved recommendation again if the menu changed on disk.
        item = products(CATALOG).get(row['product_id'])
        if not item or (row['product_id'], row['variant_index']) not in current_keys:
            st.warning('The menu changed. Please run Find My Drink again.')
            continue
        variant = item['variants'][row['variant_index']]
        with st.container(border=True):
            from menu_gallery import product_image
            product_image(item['id'])
            st.subheader(item['name'])
            st.write(item.get('description', ''))
            st.write(f"{variant['size'] or 'Standard serving'} · **${variant['price']:.2f}**")
            st.caption('Suggestion: ' + row['reason'])
            added = index in result['added']
            flavor = ''
            if item.get('flavors'):
                flavor = st.selectbox('Choose a flavor', [None] + item['flavors'],
                    format_func=lambda value: value or 'Select a flavor', key=prefix + '_flavor', disabled=added)
            quantity = st.number_input('Quantity', min_value=1, max_value=50, value=1,
                                       key=prefix + '_qty', disabled=added)
            if st.button('Added to cart' if added else 'Add this drink to cart',
                         key=prefix + '_add', disabled=added or flavor is None):
                try:
                    line = cart_line(CATALOG, row['product_id'], row['variant_index'], int(quantity), flavor)
                    st.session_state.setdefault('cart', []).append(line)
                    result['added'].append(index)
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
            if added:
                st.success('Added. You can review or remove it in your cart.')
    st.caption('Confirm ingredients or allergen concerns with staff. The menu does not provide complete dietary information.')


def render_order_editor(request):
    result = st.session_state.get('smart_order_draft')
    if not result:
        return
    st.subheader('Review your draft')
    st.caption(result['mode'])
    if result.get('warning'):
        st.info(result['warning'])
    st.write('Original request:', result['request'])
    if result.get('added'):
        st.success('This draft has already been added to your cart. Create a new draft for more items.')
        return
    stale = request.strip() != result['request']
    if stale:
        st.warning('You changed the request. Click Create order draft again before adding it.')
    for question in result['draft']['questions']:
        st.info(question)
    lookup = products(CATALOG)
    resolved = []
    incomplete = []
    for index, item in enumerate(result['draft']['items']):
        prefix = f"order_{result['id']}_{index}"
        with st.container(border=True):
            st.markdown(f"**Line {index + 1}** · {item['source_text']}")
            if item['clarification']:
                st.caption('Draft note: ' + item['clarification'])
            skip = st.checkbox('Remove this line from the draft', key=prefix + '_skip')
            if skip:
                continue
            ids = [None] + list(lookup)
            selected = st.selectbox('Confirm product', ids,
                index=ids.index(item['product_id']),
                format_func=lambda value: lookup[value]['name'] if value else 'Choose a menu product',
                key=prefix + '_product')
            if selected is None:
                incomplete.append(index + 1)
                continue
            current = lookup[selected]
            # Dependent keys prevent stale size/flavor selections after changing product.
            child = prefix + '_' + selected
            choices = [None] + list(range(len(current['variants'])))
            selected_variant = item['variant_index'] if selected == item['product_id'] else None
            # Single-variant unknown products still require an explicit size confirmation.
            variant = st.selectbox('Confirm size', choices,
                index=choices.index(selected_variant),
                format_func=lambda value, variants=current['variants']: 'Choose a size' if value is None else variants[value]['size'] or 'Standard serving',
                key=child + '_size')
            flavor = ''
            if current.get('flavors'):
                flavors = [None] + current['flavors']
                default_flavor = item['flavor'] if selected == item['product_id'] else None
                flavor = st.selectbox('Confirm flavor', flavors,
                    index=flavors.index(default_flavor) if default_flavor in flavors else 0,
                    format_func=lambda value: value or 'Choose a flavor', key=child + '_flavor')
            quantity = st.number_input('Confirm quantity', min_value=1, max_value=50,
                value=item['quantity'], step=1, key=prefix + '_quantity')
            special = st.text_input('Special request for staff (optional)', value=item['special'],
                max_chars=300, key=prefix + '_special')
            if special:
                st.caption('Request only: staff must confirm feasibility and ingredient/allergen questions.')
            if variant is None or flavor is None:
                incomplete.append(index + 1)
                continue
            try:
                line = cart_line(CATALOG, selected, variant, int(quantity), flavor, special)
                resolved.append(line)
                st.write(f"Menu price: **${line['unit_cents'] / 100:.2f}** each · Line subtotal: **${line['unit_cents'] * line['quantity'] / 100:.2f}**")
            except ValueError as error:
                incomplete.append(index + 1)
                st.error(str(error))
    if incomplete:
        st.info('Finish the product, size, and flavor selections for line(s): ' + ', '.join(map(str, incomplete)))
    total = sum(line['unit_cents'] * line['quantity'] for line in resolved)
    st.metric('Resolved draft subtotal (USD)', f'${total / 100:.2f}')
    st.caption('Prices are recalculated from menu.json. Compare every line and quantity with your original request; AI or demo parsing may miss details.')
    if st.button('Add reviewed items to cart', type='primary', key='smart_add_draft',
                 disabled=stale or bool(incomplete) or not resolved):
        # This is the only cart mutation for a natural-language draft.
        st.session_state.setdefault('cart', []).extend(resolved)
        result['added'] = True
        st.rerun()


def render_natural_order(setting, live):
    st.subheader('Order in Your Own Words')
    st.write('Describe your items. We will create an editable draft for you to check.')
    from voice_ordering import render as render_voice
    render_voice(setting)
    request = st.text_area('What would you like to order?', max_chars=2000,
        placeholder='Two medium iced coffees and a brownie', key='smart_request')
    st.caption('Try: “Two medium iced coffees and a brownie” or “One small mango smoothie”. Multi-size products and flavored drinks need a confirmed size/flavor. Orders are classroom demonstrations.')
    if st.button('Create order draft', type='primary', key='smart_parse'):
        st.session_state.pop('smart_order_draft', None)
        if not request.strip():
            st.warning('Enter your order first.')
        else:
            draft = None
            label = 'English demo parser · No AI call'
            warning = None
            if live:
                try:
                    with st.spinner('Reading your order…'):
                        text = complete(setting, ORDER_SYSTEM,
                            json.dumps({'menu': CATALOG, 'customer_request': request.strip()}), max_tokens=2500)
                        draft = validate_order_draft(text, request.strip(), CATALOG)
                    label = 'AI draft · Menu-validated · Review required'
                except Exception:
                    warning = 'The AI response was unavailable or could not be validated. The English demo parser was used instead; please review carefully.'
            if draft is None:
                try:
                    draft = parse_demo_order(request, CATALOG)
                except ValueError as error:
                    st.warning(str(error))
            if draft:
                st.session_state.smart_order_draft = {'id': uuid.uuid4().hex,
                    'request': request.strip(), 'draft': draft, 'mode': label,
                    'warning': warning, 'added': False}
    render_order_editor(request)
    if not live:
        st.caption('The demo understands a limited English item list. It flags unknown products, ambiguous wording, and unrecognized modifications for review. It is not a language model.')


def render(setting):
    st.title('Smart Ordering')
    live = enabled(setting)
    st.caption('Live AI · OpenRouter · ' + configuration(setting)[1] if live else 'Menu-based demo · Set OPENROUTER_API_KEY to enable AI interpretation')
    if live:
        st.caption('Submitting a finder or draft request sends those preferences/order words and menu data to OpenRouter and its model provider. Your cart, reservation records, and visitor name are not sent automatically.')
    finder, ordering = st.tabs(['Find My Drink', 'Order in Your Own Words'])
    with finder:
        render_recommender(setting, live)
    with ordering:
        render_natural_order(setting, live)
    st.divider()
    cart_summary()
