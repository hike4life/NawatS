"""NawatCORE Purchasing Center V2.5 — streamlined, partial, mapped receiving.
Uses existing purchase_orders_v21 / purchase_receipts_v23 and receive_purchase_partial_v23.
"""
import hashlib
from uuid import uuid4

import pandas as pd
import streamlit as st
from invoice_parser import parse_owen

COLS = ['code', 'description', 'quantity', 'unit_cost', 'resale']
PRICE_FIELDS = ('default_price', 'selling_price', 'price', 'sale_price')


def extract_pdf(data):
    import pymupdf
    with pymupdf.open(stream=data, filetype='pdf') as doc:
        return '\n'.join(p.get_text(sort=True) for p in doc)


def _received(receipts):
    totals = {}
    for receipt in receipts:
        for entry in receipt.get('lines') or []:
            i = int(entry['index'])
            totals[i] = totals.get(i, 0) + int(entry['quantity'])
    return totals


def _pricing_field(product):
    return next((field for field in PRICE_FIELDS if field in product), None)


def _invoice_lines(dataframe):
    lines = []
    for _, row in dataframe.iterrows():
        qty = int(row['quantity'])
        resale = int(row['resale'])
        cost = float(row['unit_cost'])
        if (qty <= 0 or qty != float(row['quantity']) or resale != float(row['resale'])
                or not 0 <= resale <= qty or not 0 <= cost < 1e8
                or not str(row['description']).strip()):
            raise ValueError('Every invoice line needs a description, positive ordered quantity, valid cost, and resale between 0 and ordered.')
        lines.append({'code': str(row.get('code') or ''), 'description': str(row['description']).strip(),
                      'quantity': qty, 'resale': resale, 'unit_cost': cost, 'product_id': None})
    if not lines or sum(x['quantity'] * x['unit_cost'] for x in lines) <= 0:
        raise ValueError('Invoice must contain at least one positive-cost item.')
    return lines


def _receive_order(db, order, products, receipts, categories):
    received = _received(receipts)
    lines = order['lines']
    remaining = [max(0, int(line['resale']) - received.get(i, 0)) for i, line in enumerate(lines)]
    if not any(remaining):
        st.success('All invoice inventory has been received.')
        return
    invoice_total = sum(int(x['quantity']) * float(x['unit_cost']) for x in lines)
    if invoice_total <= 0:
        st.error('Invalid invoice cost.'); return
    factor = 1 + float(order.get('shipping') or 0) / invoice_total
    prefix = 'v25_' + str(order['id']) + '_'
    st.markdown('#### 1. What arrived?')
    st.caption('Received defaults to the outstanding quantity. Change missing products to 0. Ordered quantities never change.')
    table = pd.DataFrame([{'Product': line['description'], 'Ordered': int(line['quantity']),
                           'Already received': received.get(i, 0), 'Remaining': remaining[i],
                           'Received now': remaining[i]} for i, line in enumerate(lines)])
    edited = st.data_editor(table, key=prefix+'quantities', hide_index=True, use_container_width=True,
                            disabled=['Product', 'Ordered', 'Already received', 'Remaining'],
                            column_config={'Received now': st.column_config.NumberColumn('Received now', min_value=0, step=1)},
                            height=min(560, 38 * (len(lines) + 1) + 20))
    pending_indices = []
    error = False
    for i, row in edited.iterrows():
        try:
            val = int(row['Received now'])
            if val != float(row['Received now']) or val < 0 or val > remaining[i]:
                raise ValueError()
            if val:
                pending_indices.append((i, val))
        except (ValueError, TypeError):
            error = True
    if error:
        st.error('Received quantities must be whole numbers between 0 and Remaining.')
    st.caption(f'{sum(q for _, q in pending_indices)} units selected for this delivery')
    if not pending_indices:
        st.info('Enter at least one received item to continue.')
        return

    st.markdown('#### 2. Match products and review pricing')
    product_by_id = {int(p['id']): p for p in products}
    product_names = {pid: str(p.get('name') or '') for pid, p in product_by_id.items()}
    supplier_matches = {}
    try:
        result = db.table('supplier_mapping_v21').select('code,product_id').eq('supplier', order['supplier']).execute().data or []
        supplier_matches = {str(x['code']): int(x['product_id']) for x in result if x.get('product_id') is not None}
    except Exception:
        pass
    payload = []
    pricing_updates = []
    ready = not error
    for i, qty in pending_indices:
        line = lines[i]
        landed = float(line['unit_cost']) * factor
        st.markdown(f"**{line['description']}** — {qty} received · Landed **${landed:.2f}/unit**")
        key = prefix + str(i)
        suggested = line.get('product_id') or supplier_matches.get(str(line.get('code') or ''))
        if suggested is None:
            match = next((pid for pid, name in product_names.items() if name.strip().casefold() == str(line['description']).strip().casefold()), None)
            suggested = match
        try:
            suggested = int(suggested)
        except (TypeError, ValueError):
            suggested = None
        choices = [None] + list(product_names)
        c1, c2 = st.columns([1, 2])
        action = c1.radio('Match', ['Existing', 'New'], horizontal=True, key=key+'_mode')
        item = {'index': i, 'quantity': qty}
        if action == 'Existing':
            selected = c2.selectbox('Inventory product', choices,
                                    index=choices.index(suggested) if suggested in choices else 0,
                                    format_func=lambda pid: product_names.get(pid, 'Select a product'), key=key+'_product')
            if selected is None:
                ready = False
                st.caption('Select an inventory product to continue.')
            else:
                item['product_id'] = int(selected)
                p = product_by_id[selected]
                price_field = _pricing_field(p)
                previous = float(p.get(price_field) or 0) if price_field else 0.0
                a, b, c = st.columns(3)
                a.metric('Previous selling price', f'${previous:.2f}' if price_field else 'Not available')
                b.metric('New landed cost', f'${landed:.2f}')
                new_price = c.number_input('Selling price ($)', min_value=0.0, value=previous,
                                           step=0.5, key=key+'_sell')
                if price_field and abs(new_price - previous) > 0.00001:
                    pricing_updates.append((selected, price_field, float(new_price)))
                if not price_field:
                    st.caption('Existing product price field was not found; receiving will not alter its selling price.')
        else:
            name = st.text_input('New product name', value=str(line['description']), key=key+'_name').strip()
            sku = st.text_input('SKU (optional)', value=str(line.get('code') or ''), key=key+'_sku').strip()
            cat = st.selectbox('Category', categories + ['＋ New category'], key=key+'_cat')
            if cat == '＋ New category':
                cat = st.text_input('New category name', key=key+'_newcat').strip()
            a, b = st.columns(2)
            a.metric('Landed cost', f'${landed:.2f}')
            selling = b.number_input('Selling price ($)', min_value=0.0, step=0.5, key=key+'_newprice')
            if not name or not cat:
                ready = False
            else:
                item['new_product'] = {'name': name, 'sku': sku, 'category': cat, 'default_price': float(selling)}
        payload.append(item)
        st.divider()

    st.markdown('#### 3. Confirm receipt')
    st.caption(f"{sum(p['quantity'] for p in payload)} units · {len(payload)} product lines · Supplier: {order['supplier']} · Invoice: {order['invoice']}")
    verified = st.checkbox('I verified the physical quantities, product mappings, and selling prices', key=prefix+'confirm')
    if st.button('Confirm & add to inventory', type='primary', disabled=not (ready and verified), key=prefix+'submit'):
        receipt_token_key = prefix+'receipt_token'
        receipt_id = st.session_state.setdefault(receipt_token_key, str(uuid4()))
        try:
            db.rpc('receive_purchase_partial_v23', {'p_purchase_id': order['id'],
                   'p_receipt_id': receipt_id, 'p_lines': payload}).execute()
        except Exception as exc:
            st.error(f'Receipt could not be confirmed: {exc}. Do not retry until receipt history is checked.')
            return
        st.session_state.pop(receipt_token_key, None)
        failed_prices = []
        for pid, field, new_price in pricing_updates:
            try:
                db.table('inventory').update({field: new_price}).eq('id', pid).execute()
            except Exception as exc:
                failed_prices.append(f'{product_names.get(pid, pid)}: {exc}')
        if failed_prices:
            st.warning('Inventory receipt was saved, but some selling prices were not updated: ' + '; '.join(failed_prices))
            return
        st.session_state['_executive_notice'] = 'Inventory receipt saved successfully.'
        st.rerun()


def render(db):
    st.header('📥 Purchasing Center')
    st.caption('1. What arrived → 2. Match and price → 3. Confirm')
    try:
        orders = db.table('purchase_orders_v21').select('*').order('created_at', desc=True).execute().data or []
        products = db.table('inventory').select('*').order('name').execute().data or []
        receipts = db.table('purchase_receipts_v23').select('*').execute().data or []
    except Exception as exc:
        st.error(f'Purchasing database unavailable: {exc}')
        return
    categories = sorted({str(p.get('category') or '').strip() for p in products if p.get('category')})
    by_order = {}
    for rec in receipts:
        by_order.setdefault(rec['purchase_id'], []).append(rec)
    active_orders = []
    for order in orders:
        counts = _received(by_order.get(order['id'], []))
        remaining = sum(max(0, int(line['resale']) - counts.get(i, 0)) for i, line in enumerate(order['lines']))
        if remaining > 0 and not order.get('received_at'):
            active_orders.append((order, remaining))

    st.subheader('Receive inventory')
    mode = st.radio('Choose source', ['Existing invoice', 'Upload new invoice'], horizontal=True)
    if mode == 'Existing invoice':
        if not active_orders:
            st.info('No outstanding supplier invoices. Upload a new invoice to get started.')
        else:
            labels = {o['id']: f"{o['supplier']} · {o['invoice']} · {remaining} units outstanding" for o, remaining in active_orders}
            selected_id = st.selectbox('Supplier invoice', list(labels), format_func=lambda x: labels[x])
            order = next(o for o, _ in active_orders if o['id'] == selected_id)
            _receive_order(db, order, products, by_order.get(selected_id, []), categories)
    else:
        upload = st.file_uploader('Upload supplier invoice', type=['pdf', 'xlsx', 'csv'])
        rows = pd.DataFrame([['', '', 1, 0., 1]], columns=COLS)
        supplier_default = ''; invoice_default = ''; shipping_default = 0.0
        upload_key = 'manual'
        if upload:
            upload_key = hashlib.sha256(upload.getvalue()).hexdigest()[:16]
            try:
                if upload.name.lower().endswith('.pdf'):
                    raw = extract_pdf(upload.getvalue())
                    parsed, invoice_default, shipping_default = parse_owen(raw)
                    rows = pd.DataFrame(parsed, columns=COLS)
                    supplier_default = 'Shenzhen Homesee Technology Co., Ltd.'
                else:
                    source = pd.read_csv(upload) if upload.name.lower().endswith('.csv') else pd.read_excel(upload)
                    source.columns = [str(c).strip().lower() for c in source.columns]
                    if not set(COLS[:4]).issubset(source.columns):
                        raise ValueError('Required columns: code, description, quantity, unit_cost')
                    if 'resale' not in source:
                        source['resale'] = source['quantity']
                    rows = source[COLS].fillna('')
            except Exception as exc:
                st.error(f'Could not parse invoice: {exc}')
                return
        supplier = st.text_input('Supplier', value=supplier_default, key='v25_supplier_'+upload_key).strip()
        invoice = st.text_input('Invoice number', value=invoice_default, key='v25_invoice_'+upload_key).strip()
        shipping = st.number_input('Shipping / duties / landed charges ($)', min_value=0.0,
                                   value=float(shipping_default), key='v25_shipping_'+upload_key)
        with st.expander('Original invoice details', expanded=True):
            edited = st.data_editor(rows, hide_index=True, num_rows='dynamic', key='v25_lines_'+upload_key)
        try:
            lines = _invoice_lines(edited)
            total = sum(x['quantity'] * x['unit_cost'] for x in lines) + shipping
            st.metric('Invoice total (including shipping)', f'${total:,.2f}')
        except Exception as exc:
            lines = None
            st.warning(str(exc))
        st.caption('First save the original invoice. Then the receiving screen opens with quantities, mapping and pricing. Saving alone does not add stock.')
        if st.button('Save invoice & continue to receiving', disabled=not (supplier and invoice and lines), type='primary'):
            existing = next((o for o in orders if o['supplier'] == supplier and o['invoice'] == invoice), None)
            if existing:
                st.warning('This invoice is already saved. Switch to Existing invoice to receive it; no duplicate was created.')
            else:
                try:
                    db.table('purchase_orders_v21').insert({'id': str(uuid4()), 'supplier': supplier,
                        'invoice': invoice, 'shipping': shipping, 'lines': lines}).execute()
                    st.session_state['_executive_notice'] = 'Invoice saved. Select Existing invoice to receive inventory.'
                    st.rerun()
                except Exception as exc:
                    st.error(f'Invoice was not saved: {exc}')

    with st.expander('Purchase history and receipt audit'):
        for order in orders:
            recs = by_order.get(order['id'], [])
            totals = _received(recs)
            remaining = sum(max(0, int(l['resale']) - totals.get(i, 0)) for i, l in enumerate(order['lines']))
            st.markdown(f"**{order['supplier']} · {order['invoice']}** — {remaining} units outstanding")
            st.dataframe(pd.DataFrame([{'Product': l['description'], 'Ordered': l['quantity'],
                'Received': totals.get(i, 0), 'Remaining': max(0, int(l['resale'])-totals.get(i, 0))}
                for i, l in enumerate(order['lines'])]), hide_index=True)
            if recs:
                st.caption(f'{len(recs)} recorded receipt(s)')
