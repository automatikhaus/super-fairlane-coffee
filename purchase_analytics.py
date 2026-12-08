"""Historical paid-demo data only; dates use Detroit business time."""
from datetime import date, datetime
from zoneinfo import ZoneInfo
import pandas as pd
import streamlit as st
from purchases import purchases


def frames(history):
    payments, lines = [], []
    for purchase in history:
        local = datetime.fromisoformat(purchase['paid_at']).astimezone(ZoneInfo('America/Detroit'))
        common = {'Receipt': purchase['id'], 'Order': purchase['order_id'],
                  'Date': local.date().isoformat(), 'Month': local.strftime('%Y-%m'),
                  'Paid at (Detroit)': local.isoformat(), 'Method': purchase['method'],
                  'Payment status': purchase['payment_status']}
        payments.append({**common, 'Subtotal cents': purchase['subtotal_cents'],
                         'Tax cents': purchase['tax_cents'], 'Total cents': purchase['total_cents']})
        for item in purchase['items']:
            lines.append({**common, 'Product': item['product'], 'Product ID': item['product_id'],
                          'Category': item['category'], 'Size': item['size'], 'Flavor': item['flavor'],
                          'Quantity': item['quantity'], 'Unit cents': item['unit_cents'],
                          'Line total cents': item['quantity'] * item['unit_cents']})
    return pd.DataFrame(payments), pd.DataFrame(lines)


def drink_ranking(lines):
    drinks = lines[lines['Category'].isin(['Coffee', 'Soft Drink', 'Tea'])]
    return drinks.groupby('Product')['Quantity'].sum().sort_values(ascending=False)


def favorite_text(lines):
    ranked = drink_ranking(lines)
    if ranked.empty:
        return 'No drinks purchased'
    maximum = ranked.iloc[0]
    return ', '.join(ranked[ranked == maximum].index) + f' ({maximum} sold)'


def render():
    st.subheader('Completed Demo Purchases')
    st.caption('Shared classroom dataset · Only demo-paid purchases count. Legacy unpaid orders are excluded. Dates use Detroit time.')
    history = purchases()
    if not history:
        st.info('Add items, then select Pay & Submit Order (Demo) in Cart & Checkout to populate this dashboard.')
        return
    payments, lines = frames(history)
    period = st.radio('Reporting period', ['Today', 'This month', 'All time', 'Custom dates'], horizontal=True)
    today = datetime.now(ZoneInfo('America/Detroit')).date()
    if period == 'Today':
        start = end = today
    elif period == 'This month':
        start, end = today.replace(day=1), today
    elif period == 'Custom dates':
        left, right = st.columns(2)
        start = left.date_input('From', date.fromisoformat(payments['Date'].min()))
        end = right.date_input('Through', today)
    else:
        start, end = date.fromisoformat(payments['Date'].min()), date.fromisoformat(payments['Date'].max())
    if start > end:
        st.warning('The start date must be on or before the end date.')
        return
    mask = (payments['Date'] >= start.isoformat()) & (payments['Date'] <= end.isoformat())
    selected = payments[mask]
    items = lines[lines['Receipt'].isin(selected['Receipt'])]
    if selected.empty:
        st.info('No completed purchases in this period. Try All time or another date range.')
        return
    a, b, c, d = st.columns(4)
    a.metric('Demo-paid purchases', len(selected))
    b.metric('Demo sales (USD)', f"${selected['Subtotal cents'].sum()/100:.2f}")
    c.metric('Average purchase', f"${selected['Total cents'].mean()/100:.2f}")
    d.metric('Items sold', int(items['Quantity'].sum()))
    st.caption('Simulated sales only. These figures do not represent real cash, profit, or a complete accounting ledger. Tax is $0 in this demo; expenses, refunds, and inventory costs are not implemented.')
    st.subheader('Favorite Drinks')
    st.write('Favorite means highest purchased quantity; ties are shown together.')
    st.write('**Today:**', favorite_text(lines[lines['Date'] == today.isoformat()]))
    st.write('**This month:**', favorite_text(lines[lines['Month'] == today.strftime('%Y-%m')]))
    st.write('**Selected period:**', favorite_text(items))
    ranked = drink_ranking(items)
    if not ranked.empty: st.bar_chart(ranked)
    daily_favorites = [{'Date': day, 'Favorite drink(s)': favorite_text(group)} for day, group in items.groupby('Date')]
    monthly_favorites = [{'Month': month, 'Favorite drink(s)': favorite_text(group)} for month, group in items.groupby('Month')]
    st.dataframe(daily_favorites, hide_index=True)
    st.dataframe(monthly_favorites, hide_index=True)
    st.subheader('Purchase Trends & Accounting Export')
    daily = selected.groupby('Date')[['Subtotal cents', 'Tax cents', 'Total cents']].sum()
    st.line_chart((daily['Subtotal cents']/100).rename('Demo sales USD'))
    monthly = selected.groupby('Month')[['Subtotal cents', 'Tax cents', 'Total cents']].sum()
    st.write('Monthly totals (USD)')
    st.dataframe(monthly.rename(columns=lambda value: value.replace('cents', 'USD'))/100)
    st.write('Payment method totals (USD)')
    st.dataframe((selected.groupby('Method')[['Total cents']].sum()/100).rename(columns={'Total cents':'Total USD'}))
    st.write('Product, size, and flavor preferences')
    preferences = items.fillna({'Size':'Standard serving', 'Flavor':''}).groupby(['Product','Size','Flavor'], dropna=False)[['Quantity','Line total cents']].sum().reset_index()
    preferences['Sales USD'] = preferences.pop('Line total cents')/100
    st.dataframe(preferences, hide_index=True)
    exported = selected.copy()
    for column in ['Subtotal cents', 'Tax cents', 'Total cents']:
        exported[column.replace('cents', 'USD')] = exported.pop(column)/100
    st.dataframe(exported, hide_index=True)
    st.download_button('Download purchase ledger CSV', exported.to_csv(index=False), 'demo_purchase_ledger.csv', 'text/csv')
    st.download_button('Download purchase items CSV', items.to_csv(index=False), 'demo_purchase_items.csv', 'text/csv')
    st.download_button('Download daily favorites CSV', pd.DataFrame(daily_favorites).to_csv(index=False), 'daily_favorites.csv', 'text/csv')
    st.download_button('Download monthly favorites CSV', pd.DataFrame(monthly_favorites).to_csv(index=False), 'monthly_favorites.csv', 'text/csv')
