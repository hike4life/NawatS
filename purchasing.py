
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


def render(db):
    st.header('📥 Purchasing Center')
    st.caption('USD only · Shipping-inclusive landed cost · Partial receipts supported')
    try:
        orders = db.table('purchase_orders_v21').select('*').order('created_at', desc=True).execute().data or []
        products = db.table('inventory').select('id,name,sku,category').order('name').execute().data or []
        receipts = db.table('purchase_receipts_v23').select('*').execute().data or []
    except Exception as exc:
        st.error(f'Unable to load Purchasing Center. Apply the V2.3 receiving migration first. Details: {exc}')
        return
    mapping = {int(p['id']): p['name'] for p in products}
    categories = sorted({str(p.get('category') or '').strip() for p in products if p.get('category')})
    receipt_by_order = {}
    for rec in receipts:
        receipt_by_order.setdefault(rec['purchase_id'], []).append(rec)

    with st.expander('＋ Enter a new supplier purchase', expanded=not bool(orders)):
        upload = st.file_uploader('Supplier invoice', type=['pdf', 'xlsx', 'csv'], key='purchase_upload')
        rows = pd.DataFrame([['', '', 1, 0., 1]], columns=COLS)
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
                        st.success('Invoice reconciled. You can map products later during receiving.')
                    except Exception:
                        st.warning('Invoice format not recognized. Enter lines manually.')
                    with st.expander('Extracted merchandise text'):
                        st.text_area('Invoice text', raw.split('Bank Information:')[0], height=220, disabled=True)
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
        edited = st.data_editor(rows, num_rows='dynamic', hide_index=True, key='purchase_lines'+upload_key)
        lines = []; valid = True
        for _, r in edited.iterrows():
            try:
                q = int(r['quantity']); n = int(r['resale']); c = float(r['unit_cost'])
                if q != float(r['quantity']) or n != float(r['resale']) or not (0 <= n <= q) or q <= 0 or not (0 <= c < 1e8) or not str(r['description']).strip():
                    raise ValueError()
                lines.append(dict(code=str(r['code']), description=str(r['description']), quantity=q, resale=n, unit_cost=c, product_id=None))
            except (ValueError, TypeError):
                valid = False
        total = sum(l['quantity']*l['unit_cost'] for l in lines)
        st.metric('Invoice total', f'${total+shipping:,.2f}')
        if total > 0:
            st.dataframe(pd.DataFrame([{**l, 'landed_unit': round(l['unit_cost']*(1+shipping/total), 4)} for l in lines]), hide_index=True)
        if st.button('Save incoming purchase', disabled=not(valid and supplier and invoice and total > 0 and lines), key='purchase_save'):
            try:
                db.table('purchase_orders_v21').insert(dict(id=str(uuid4()), supplier=supplier, invoice=invoice, shipping=shipping, lines=lines)).execute()
                st.session_state['_executive_notice'] = 'Incoming purchase saved.'
                st.rerun()
            except Exception as exc:
                st.error(f'Purchase not saved: {exc}')

    st.divider(); st.subheader('Purchase history & receiving')
    for o in orders:
        order_receipts = receipt_by_order.get(o['id'], [])
        received_by_line = {}
        for rec in order_receipts:
            for entry in rec['lines']:
                index = int(entry['index'])
                received_by_line[index] = received_by_line.get(index, 0) + int(entry['quantity'])
        remaining_total = sum(max(0, int(line['resale'])-received_by_line.get(i, 0)) for i, line in enumerate(o['lines']))
        state = 'Received' if remaining_total == 0 else ('Partially received' if order_receipts else 'Incoming')
        with st.expander(f"{o['supplier']} · {o['invoice']} · {state}"):
            invoice_total = sum(int(l['quantity'])*float(l['unit_cost']) for l in o['lines'])
            if invoice_total <= 0:
                st.error('Invalid invoice total.'); continue
            shipping_factor = 1 + float(o['shipping'])/invoice_total
            summary = []
            for i, l in enumerate(o['lines']):
                summary.append({'Item': l['description'], 'Ordered for resale': int(l['resale']),
                                'Previously received': received_by_line.get(i, 0),
                                'Remaining': max(0, int(l['resale'])-received_by_line.get(i, 0)),
                                'Landed unit cost': round(float(l['unit_cost'])*shipping_factor, 4)})
            st.dataframe(pd.DataFrame(summary), hide_index=True)
            st.caption(f"Shipping and duties: ${float(o['shipping']):,.2f} · Allocated proportionally to all invoice merchandise")
            if order_receipts:
                with st.expander('Receiving history'):
                    for rec in sorted(order_receipts, key=lambda r: r['received_at']):
                        st.write(f"{rec['received_at']} · Receipt {rec['id'][:8]}")
                        st.dataframe(pd.DataFrame(rec['lines']), hide_index=True)
            if remaining_total == 0 or o.get('received_at'):
                continue
            st.markdown('**Receive items physically in hand**')
            pending = []
            for i, l in enumerate(o['lines']):
                remaining = int(l['resale'])-received_by_line.get(i, 0)
                if remaining <= 0:
                    continue
                key = f"v23_{o['id']}_{i}"
                st.markdown(f"**{l['description']}** · {remaining} remaining · ${float(l['unit_cost'])*shipping_factor:.4f} landed/unit")
                qty = st.number_input('Quantity received now', min_value=0, max_value=remaining, value=remaining, step=1, key=key+'_qty')
                if qty == 0:
                    continue
                default_id = l.get('product_id')
                options = ['Map existing', 'Create new']
                action = st.radio('Inventory action', options, horizontal=True, key=key+'_action')
                payload = {'index': i, 'quantity': int(qty)}
                if action == 'Map existing':
                    try:
                        known = db.table('supplier_mapping_v21').select('product_id').eq('supplier', o['supplier']).eq('code', str(l.get('code') or '')).execute().data or []
                        if known:
                            default_id = known[0]['product_id']
                    except Exception:
                        pass
                    ids = [None] + list(mapping)
                    choice = st.selectbox('Match inventory product', ids, index=ids.index(int(default_id)) if default_id is not None and int(default_id) in mapping else 0,
                                          format_func=lambda pid: mapping.get(pid, 'Select a product'), key=key+'_product')
                    if choice is not None:
                        payload['product_id'] = int(choice)
                else:
                    name = st.text_input('New product name', value=str(l['description']), key=key+'_name').strip()
                    sku = st.text_input('SKU (optional)', value=str(l.get('code') or ''), key=key+'_sku').strip()
                    category = st.selectbox('Category', categories+['＋ New category'], key=key+'_cat')
                    if category == '＋ New category':
                        category = st.text_input('New category name', key=key+'_newcat').strip()
                    selling = st.number_input('Selling price ($)', min_value=0., value=0., step=1., key=key+'_price')
                    if name and category:
                        payload['new_product'] = dict(name=name, sku=sku, category=category, default_price=float(selling))
                pending.append(payload)
            if pending:
                ready = all(('product_id' in p or 'new_product' in p) for p in pending)
                confirm = st.checkbox('Confirm these items and quantities were physically received', key='v23_confirm_'+o['id'])
                if st.button('Receive selected items', disabled=not(ready and confirm), key='v23_receive_'+o['id']):
                    token_key = 'v23_receipt_token_'+o['id']
                    receipt_id = st.session_state.setdefault(token_key, str(uuid4()))
                    try:
                        db.rpc('receive_purchase_partial_v23', dict(p_purchase_id=o['id'], p_receipt_id=receipt_id, p_lines=pending)).execute()
                        st.session_state.pop(token_key, None)
                        st.session_state['_executive_notice'] = 'Selected inventory received.'
                        st.rerun()
                    except Exception as exc:
                        st.error(f'Receipt not confirmed: {exc}')
