import json
import uuid
import streamlit as st
from purchases import METHODS, pay, purchases


def open_cart():
    st.session_state.main_page = 'Cart & Checkout'


def render():
    st.title('Cart & Checkout')
    st.info('Demo payment only. No money is charged. Do not enter card or bank details.')
    cart_tab, history_tab = st.tabs(['Cart & Pay', 'My Purchase History'])
    with cart_tab:
        receipt_id = st.session_state.get('last_purchase')
        if receipt_id:
            receipt = next((p for p in purchases(st.session_state.owner) if p['id'] == receipt_id), None)
            if receipt:
                st.success(f"Demo payment complete! Receipt {receipt_id} · Kitchen order {receipt['order_id']}")
                st.write(f"Total: ${receipt['total_cents']/100:.2f} · {receipt['method']}")
                st.download_button('Download receipt', json.dumps(receipt, indent=2),
                                   f'receipt_{receipt_id}.json', 'application/json')
        cart = st.session_state.setdefault('cart', [])
        if not cart:
            st.info('Your cart is empty. Add drinks in Smart Ordering or Business Operations → Purchase.')
        else:
            for index, line in enumerate(cart):
                with st.container(border=True):
                    st.write(f"**{line['product']}** · {line['size'] or 'Standard serving'} · {line['flavor']}")
                    if line.get('special'): st.caption('Special request: ' + line['special'])
                    quantity = st.number_input('Quantity', min_value=1, max_value=50,
                        value=line['quantity'], step=1, key=f'cart_qty_{st.session_state.get("cart_revision", 0)}_{index}')
                    if quantity != line['quantity']:
                        line['quantity'] = int(quantity)
                        st.session_state.pop('checkout_key', None)
                    st.write(f"${line['unit_cents']/100:.2f} each · ${line['unit_cents']*line['quantity']/100:.2f}")
                    if st.button('Remove item', key=f'cart_remove_{index}'):
                        cart.pop(index)
                        st.session_state.cart_revision = st.session_state.get('cart_revision', 0) + 1
                        st.session_state.pop('checkout_key', None)
                        st.rerun()
            total = sum(i['unit_cents']*i['quantity'] for i in cart)
            st.metric('Total (USD)', f'${total/100:.2f}')
            st.caption('Demo total equals menu subtotal. Tax, tips, and discounts are not applied.')
            method = st.selectbox('Demo payment method', METHODS)
            st.session_state.setdefault('checkout_key', uuid.uuid4().hex)
            if st.button('Pay & Submit Order (Demo)', type='primary'):
                try:
                    identifier = pay(st.session_state.owner, cart, method, st.session_state.checkout_key)
                except ValueError as error:
                    st.error(str(error))
                except Exception:
                    st.error('Payment could not be saved. Your cart is retained. Please try again.')
                else:
                    st.session_state.last_purchase = identifier
                    st.session_state.cart = []
                    st.session_state.pop('checkout_key', None)
                    st.session_state.cart_revision = st.session_state.get('cart_revision', 0) + 1
                    st.rerun()
    with history_tab:
        history = purchases(st.session_state.owner)
        st.caption('Purchases from this browser session. Aggregate purchase analytics persist across app restarts.')
        if not history: st.info('No completed demo purchases yet.')
        for row in history:
            with st.expander(f"{row['paid_at']} · {row['id']} · ${row['total_cents']/100:.2f}"):
                st.write('Payment:', row['method'], '·', row['payment_status'])
                st.dataframe(row['items'], hide_index=True)
