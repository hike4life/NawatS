import io
import re
from uuid import uuid4
import pandas as pd
import streamlit as st
from invoice_parser import parse_owen
import hashlib

COLS=['code','description','quantity','unit_cost','resale']
def extract_pdf(data):
    import pymupdf
    with pymupdf.open(stream=data,filetype='pdf') as doc:
        text='\n'.join(p.get_text(sort=True) for p in doc)
    return text

def render(db):
    st.header('📥 Purchasing Center')
    st.caption('USD only · Review every line · Stock changes only on receipt')
    try:
        orders=db.table('purchase_orders_v21').select('*').order('created_at',desc=True).execute().data or []
        products=db.table('inventory').select('id,name').order('name').execute().data or []
    except Exception:
        st.info('Purchasing migration is required before using this module.'); return
    upload=st.file_uploader('Supplier invoice',type=['pdf','xlsx','csv'],key='purchase_upload')
    rows=pd.DataFrame([['','',1,0.,1]],columns=COLS)
    supplier_default=''; invoice_default=''; shipping_default=0.; upload_key='manual'
    if upload:
        upload_key=hashlib.sha256(upload.getvalue()).hexdigest()[:16]
        try:
            if upload.name.lower().endswith('.pdf'):
                raw=extract_pdf(upload.getvalue())
                try:
                    parsed,invoice_default,shipping_default=parse_owen(raw)
                    rows=pd.DataFrame(parsed,columns=COLS); supplier_default='Shenzhen Homesee Technology Co., Ltd.'
                    st.success('Invoice reconciled. Review quantities and inventory mappings before saving.')
                except Exception:
                    st.warning('Unrecognized invoice format or totals mismatch. Enter lines manually.')
                with st.expander('Extracted merchandise text'):
                    st.text_area('Invoice text',raw.split('Bank Information:')[0],height=220,disabled=True)
            else:
                source=pd.read_csv(upload) if upload.name.lower().endswith('.csv') else pd.read_excel(upload)
                source.columns=[str(c).strip().lower() for c in source.columns]
                if not set(COLS[:4]).issubset(source.columns): raise ValueError('Required columns: code, description, quantity, unit_cost')
                if 'resale' not in source: source['resale']=source['quantity']
                rows=source[COLS].fillna('')
        except Exception as e: st.error(str(e)); return
    supplier=st.text_input('Supplier',value=supplier_default,key='purchase_supplier'+upload_key).strip()
    invoice=st.text_input('Invoice number',value=invoice_default,key='purchase_invoice'+upload_key).strip()
    shipping=st.number_input('Shipping / duties / other landed charges (USD)',min_value=0.,step=1.,value=shipping_default,key='purchase_shipping'+upload_key)
    edited=st.data_editor(rows,num_rows='dynamic',hide_index=True,key='purchase_lines'+upload_key)
    mapping={p['id']:p['name'] for p in products}
    saved=db.table("supplier_mapping_v21").select("*").eq("supplier",supplier).execute().data or []
    remembered={x["code"]:x["product_id"] for x in saved}
    lines=[]; valid=True
    for i,r in edited.iterrows():
        try:
            q=int(r.quantity); n=int(r.resale); c=float(r.unit_cost)
            if q!=float(r.quantity) or n!=float(r.resale) or not 0<=n<=q or q<=0 or not 0<=c<1e8 or not str(r.description).strip(): raise ValueError()
        except Exception: valid=False; continue
        pid=st.selectbox(f'{r.description} — inventory item', [None]+list(mapping),format_func=lambda x:mapping.get(x,'Not mapped'),index=([None]+list(mapping)).index(remembered.get(str(r.code))) if remembered.get(str(r.code)) in mapping else 0,key=f'purchase_map_{upload_key}_{supplier}_{i}') if n else None
        if n and pid is None: valid=False
        lines.append(dict(code=str(r.code),description=str(r.description),quantity=q,resale=n,unit_cost=c,product_id=pid))
    total=sum(l['quantity']*l['unit_cost'] for l in lines)
    st.metric('Invoice total',f'${total+shipping:,.2f}')
    if total>0:
        st.dataframe(pd.DataFrame([{**l,'landed_unit':round(l['unit_cost']*(1+shipping/total),4)} for l in lines]),hide_index=True)
    if st.button('Save incoming purchase',disabled=not(valid and supplier and invoice and total>0 and lines),key='purchase_save'):
        try:
            db.table('purchase_orders_v21').insert(dict(id=str(uuid4()),supplier=supplier,invoice=invoice,shipping=shipping,lines=lines)).execute()
            for l in lines:
                if l['code'] and l['product_id'] is not None: db.table('supplier_mapping_v21').upsert(dict(supplier=supplier,code=l['code'],product_id=l['product_id'])).execute()
            st.session_state["_executive_notice"]="Incoming purchase saved."; st.rerun()
        except Exception as e: st.error(f'Purchase not confirmed: {e}')
    st.divider(); st.subheader('Purchase history')
    for o in orders:
        with st.expander(f"{o['supplier']} · {o['invoice']} · {'Received' if o['received_at'] else 'Incoming'}"):
            st.dataframe(pd.DataFrame(o['lines']),hide_index=True)
            st.write('Shipping:',o['shipping'])
            if not o['received_at']:
                confirm=st.checkbox('All merchandise physically received; resale quantities verified',key='confirm_'+o['id'])
                if st.button('Receive inventory',disabled=not confirm,key='receive_'+o['id']):
                    try: db.rpc('receive_purchase_v21',{'p_id':o['id']}).execute(); st.session_state['_executive_notice']='Inventory received.'; st.rerun()
                    except Exception as e: st.error(f'Receipt not confirmed: {e}')
