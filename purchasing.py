import hashlib
from uuid import uuid4
import pandas as pd
import streamlit as st
from invoice_parser import parse_owen

COLS = ['code', 'description', 'quantity', 'unit_cost', 'resale']


def extract_pdf(data):
    import pymupdf
    with pymupdf.open(stream=data, filetype='pdf') as doc:
        return '\n'.join(p.get_text(sort=True) for p in doc)


def receiving_controls(db, order, products, categories, received, prefix):
    lines = order['lines']
    invoice_total = sum(int(x['quantity']) * float(x['unit_cost']) for x in lines)
    if invoice_total <= 0:
        st.error('Invalid invoice total'); return [], False
    factor = 1 + float(order['shipping']) / invoice_total
    options = {int(p['id']): p['name'] for p in products}
    remembered = {}
    try:
        saved = db.table('supplier_mapping_v21').select('code,product_id').eq('supplier', order['supplier']).execute().data or []
        remembered = {str(x['code']): int(x['product_id']) for x in saved}
    except Exception:
        pass
    pending = []
    st.markdown('**Select only what physically arrived**')
    st.caption('Original invoice quantities and shipping stay unchanged. Enter 0 for items not delivered.')
    for i, line in enumerate(lines):
        left = max(0, int(line['resale']) - received.get(i, 0))
        if left == 0:
            continue
        key = f'{prefix}_{i}'
        a, b = st.columns([4, 1])
        a.markdown(f"**{line['description']}**")
        a.caption(f"Ordered: {line['quantity']} · Previously received: {received.get(i,0)} · Pending: {left} · Landed: ${float(line['unit_cost'])*factor:.4f}/unit")
        qty = b.number_input('Received', min_value=0, max_value=left, value=left, step=1, key=key+'_qty')
        if qty == 0:
            continue
        action = st.radio('Inventory mapping', ['Existing product', 'New product'], horizontal=True, key=key+'_action')
        item = {'index': i, 'quantity': int(qty)}
        if action == 'Existing product':
            ids = [None] + list(options)
            default = line.get('product_id') or remembered.get(str(line.get('code') or ''))
            try:
                default = int(default)
            except (TypeError, ValueError):
                default = None
            selected = st.selectbox('Select existing inventory product', ids,
                                    index=ids.index(default) if default in ids else 0,
                                    format_func=lambda x: options.get(x, 'Choose product'), key=key+'_existing')
            if selected is not None:
                item['product_id'] = selected
        else:
            name = st.text_input('New product name', value=str(line['description']), key=key+'_name').strip()
            sku = st.text_input('SKU (optional)', value=str(line.get('code') or ''), key=key+'_sku').strip()
            cat = st.selectbox('Category', categories + ['＋ New category'], key=key+'_category')
            if cat == '＋ New category':
                cat = st.text_input('New category name', key=key+'_newcategory').strip()
            price = st.number_input('Selling price ($)', min_value=0.0, step=1.0, key=key+'_price')
            if name and cat:
                item['new_product'] = {'name': name, 'sku': sku, 'category': cat, 'default_price': price}
        pending.append(item)
    st.caption(f"Selected for this delivery: {sum(x['quantity'] for x in pending)} units")
    return pending, bool(pending) and all('product_id' in x or 'new_product' in x for x in pending)


def render(db):
    st.header('📥 Purchasing Center')
    st.caption('Upload invoice → select what arrived → map products → receive. Original invoice quantities stay intact.')
    try:
        orders = db.table('purchase_orders_v21').select('*').order('created_at', desc=True).execute().data or []
        products = db.table('inventory').select('id,name,sku,category').order('name').execute().data or []
        receipts = db.table('purchase_receipts_v23').select('*').execute().data or []
    except Exception as exc:
        st.error(f'Purchasing database unavailable: {exc}'); return
    categories = sorted({str(p['category']).strip() for p in products if p.get('category')})
    by_order = {}
    for rec in receipts:
        by_order.setdefault(rec['purchase_id'], []).append(rec)

    st.subheader('New invoice & delivery')
    upload = st.file_uploader('Supplier invoice', type=['pdf','xlsx','csv'], key='purchase_upload')
    rows = pd.DataFrame([['','',1,0.,1]], columns=COLS)
    supplier_default = ''; invoice_default = ''; shipping_default = 0.; upload_key = 'manual'
    if upload:
        upload_key = hashlib.sha256(upload.getvalue()).hexdigest()[:16]
        try:
            if upload.name.lower().endswith('.pdf'):
                raw = extract_pdf(upload.getvalue())
                try:
                    parsed, invoice_default, shipping_default = parse_owen(raw)
                    rows = pd.DataFrame(parsed, columns=COLS)
                    supplier_default = 'Shenzhen Homesee Technology Co., Ltd.'
                    st.success('Invoice extracted. Original ordered quantities are preserved.')
                except Exception:
                    st.warning('Invoice format not recognized. Enter original invoice lines manually.')
                with st.expander('Extracted invoice text'):
                    st.text_area('Invoice text', raw.split('Bank Information:')[0], height=180, disabled=True)
            else:
                source = pd.read_csv(upload) if upload.name.lower().endswith('.csv') else pd.read_excel(upload)
                source.columns = [str(c).strip().lower() for c in source.columns]
                if not set(COLS[:4]).issubset(source.columns):
                    raise ValueError('Required columns: code, description, quantity, unit_cost')
                if 'resale' not in source:
                    source['resale'] = source['quantity']
                rows = source[COLS].fillna('')
        except Exception as exc:
            st.error(str(exc)); return
    supplier = st.text_input('Supplier', value=supplier_default, key='purchase_supplier'+upload_key).strip()
    invoice = st.text_input('Invoice number', value=invoice_default, key='purchase_invoice'+upload_key).strip()
    shipping = st.number_input('Shipping / duties / other landed charges (USD)', min_value=0., step=1., value=shipping_default, key='purchase_shipping'+upload_key)
    with st.expander('Original supplier invoice lines (do not zero out undelivered items)', expanded=False):
        edited = st.data_editor(rows, num_rows='dynamic', hide_index=True, key='purchase_lines'+upload_key)
    lines = []; valid = True
    for _, r in edited.iterrows():
        try:
            q = int(r['quantity']); n = int(r['resale']); c = float(r['unit_cost'])
            if q != float(r['quantity']) or n != float(r['resale']) or not 0 <= n <= q or q <= 0 or not 0 <= c < 1e8 or not str(r['description']).strip():
                raise ValueError()
            lines.append({'code': str(r['code']), 'description': str(r['description']), 'quantity': q, 'resale': n, 'unit_cost': c, 'product_id': None})
        except (ValueError, TypeError):
            valid = False
    total = sum(x['quantity'] * x['unit_cost'] for x in lines)
    st.metric('Full supplier invoice (including shipping)', f'${total + shipping:,.2f}')
    if not valid:
        st.error('Original invoice quantities must be positive, and resale cannot exceed quantity. Use the Received fields below for missing items.')
    if valid and lines and total > 0:
        draft = {'id': 'new', 'supplier': supplier, 'invoice': invoice, 'shipping': shipping, 'lines': lines}
        pending, ready = receiving_controls(db, draft, products, categories, {}, 'v24_new_'+upload_key)
        st.caption('Saving the invoice alone does not change inventory. Receiving selected items updates stock.')
        choice = st.radio('What would you like to do?', ['Save invoice only', 'Save invoice and receive selected items'], horizontal=True, key='v24_save_choice_'+upload_key)
        confirmed = st.checkbox('I verified the invoice and physically received quantities', key='v24_confirm_'+upload_key)
        can_save = bool(supplier and invoice and valid and confirmed and (choice == 'Save invoice only' or ready))
        if st.button('Confirm purchase', type='primary', disabled=not can_save, key='v24_save_'+upload_key):
            token = st.session_state.setdefault('v24_order_token_'+upload_key, str(uuid4()))
            try:
                # Insert invoice once. If a receipt fails, retry the same invoice instead of creating a duplicate.
                try:
                    db.table('purchase_orders_v21').insert({'id': token, 'supplier': supplier, 'invoice': invoice, 'shipping': shipping, 'lines': lines}).execute()
                except Exception:
                    existing = db.table('purchase_orders_v21').select('id').eq('supplier', supplier).eq('invoice', invoice).execute().data or []
                    if not existing:
                        raise
                    token = existing[0]['id']
                if choice == 'Save invoice and receive selected items':
                    receipt_token = st.session_state.setdefault('v24_receipt_token_'+upload_key, str(uuid4()))
                    db.rpc('receive_purchase_partial_v23', {'p_purchase_id': token, 'p_receipt_id': receipt_token, 'p_lines': pending}).execute()
                    st.session_state.pop('v24_receipt_token_'+upload_key, None)
                st.session_state.pop('v24_order_token_'+upload_key, None)
                st.success('Purchase recorded.'); st.rerun()
            except Exception as exc:
                st.error(f'Not completed: {exc}. Check Purchase history before retrying.')

    st.divider(); st.subheader('Purchase history & remaining deliveries')
    for order in orders:
        recorded = by_order.get(order['id'], [])
        received = {}
        for rec in recorded:
            for item in rec['lines']:
                i = int(item['index']); received[i] = received.get(i, 0) + int(item['quantity'])
        remaining = sum(max(0, int(line['resale']) - received.get(i, 0)) for i, line in enumerate(order['lines']))
        status = 'Received' if remaining == 0 or order.get('received_at') else ('Partially received' if recorded else 'Incoming')
        with st.expander(f"{order['supplier']} · {order['invoice']} · {status} · {remaining} units pending"):
            st.dataframe(pd.DataFrame([{'Product': line['description'], 'Ordered for resale': line['resale'], 'Received': received.get(i, 0), 'Remaining': max(0, int(line['resale']) - received.get(i, 0))} for i, line in enumerate(order['lines'])]), hide_index=True)
            if recorded:
                with st.expander('Receipt history'):
                    for rec in sorted(recorded, key=lambda r: r['received_at']):
                        st.caption(f"{rec['received_at']} · {rec['id']}")
                        st.dataframe(pd.DataFrame(rec['lines']), hide_index=True)
            if remaining == 0 or order.get('received_at'):
                continue
            pending, ready = receiving_controls(db, order, products, categories, received, 'v24_existing_'+order['id'])
            confirmed = st.checkbox('Confirm physically received items', key='v24_existing_confirm_'+order['id'])
            if st.button('Receive selected items', disabled=not(ready and confirmed), key='v24_existing_save_'+order['id']):
                token_key = 'v24_existing_receipt_'+order['id']
                receipt_id = st.session_state.setdefault(token_key, str(uuid4()))
                try:
                    db.rpc('receive_purchase_partial_v23', {'p_purchase_id': order['id'], 'p_receipt_id': receipt_id, 'p_lines': pending}).execute()
                    st.session_state.pop(token_key, None)
                    st.success('Items received.'); st.rerun()
                except Exception as exc:
                    st.error(f'Receipt not completed: {exc}')
