import streamlit as st
import pandas as pd
from uuid import uuid4
from datetime import datetime
import json

def rows(db,table):
    out=[]
    while True:
        batch=db.table(table).select('*').order('id').range(len(out),len(out)+499).execute().data or []
        out.extend(batch)
        if len(batch)<500:return out

def rpc(db,name,args):
    try:
        db.rpc(name,args).execute(); st.toast('Saved'); st.rerun()
    except Exception as e: st.error(str(e))

def picker(products,key):
    if not products: return None
    for field in ['category','machine','color','style']:
        values=sorted({str(p.get(field) or 'Unclassified') for p in products})
        if len(values)>1:
            v=st.selectbox(field.title(),['All']+values,key=key+field)
            if v!='All': products=[p for p in products if str(p.get(field) or 'Unclassified')==v]
    return st.selectbox('Product',products,format_func=lambda p:f"{p['name']} · {p['stock']} in stock",key=key+'product')

def cart(db):
    st.header('Multi-product checkout')
    products=rows(db,'inventory'); p=picker(products,'cart')
    cart=st.session_state.setdefault('cart_v21',[])
    if p:
        q=st.number_input('Quantity',1,10000,1); price=st.number_input('Unit price',0.,value=float(p['default_price'] or 0),key=f"price_{p['id']}")
        if st.button('Add to cart'): cart.append(dict(product_id=p['id'],name=p['name'],quantity=q,price=price)); st.rerun()
    if cart:
        st.dataframe(cart,hide_index=True); st.metric('Gross',f"${sum(x['quantity']*x['price'] for x in cart):,.2f}")
        if st.button('Clear cart'): cart.clear(); st.rerun()
        customer=st.text_input('Customer (optional)'); phone=st.text_input('Phone'); address=st.text_input('Address'); channel=st.selectbox('Channel',['Local','Online'],key='cart_channel'); payment=st.selectbox('Payment',['Cash','Venmo','Zelle','Apple Pay','Ebay','MP','Other'],key='cart_payment'); shipping=st.number_input('Shipping expense',0.); fees=st.number_input('Fees',0.); status=st.radio('Order status',['Completed','Pending'])
        if st.button('Submit order',type='primary'):
            token=st.session_state.setdefault('cart_token',str(uuid4()))
            try:
                db.rpc('checkout_v21',dict(p_id=token,p_lines=cart,p_customer=customer,p_phone=phone,p_address=address,p_channel=channel,p_payment=payment,p_shipping=shipping,p_fees=fees,p_status=status.lower())).execute(); cart.clear(); st.session_state.pop('cart_token',None); st.rerun()
            except Exception as e: st.error(str(e))
    for o in rows(db,'orders_v21'):
        if o['status']=='pending':
            with st.expander(f"Pending · {o['customer']} · {o['id'][:8]}"):
                st.dataframe(o['lines']); a,b=st.columns(2)
                if a.button('Complete',key='complete'+o['id']): rpc(db,'finish_order_v21',{'p_id':o['id'],'p_cancel':False})
                if b.button('Cancel',key='cancel'+o['id']): rpc(db,'finish_order_v21',{'p_id':o['id'],'p_cancel':True})

def variants(db):
    st.header('Product classification'); p=picker(rows(db,'inventory'),'variant')
    if not p:return
    with st.form('variant'+str(p['id'])):
        machine=st.text_input('Machine / compatibility',p.get('machine') or ''); color=st.selectbox('Color',['','Rosewood','Black','White','Other'],index=['','Rosewood','Black','White','Other'].index(p.get('color') or '') if (p.get('color') or '') in ['','Rosewood','Black','White','Other'] else 4); style=st.selectbox('Style',['','A – Curved','B – Straight'],index=['','A – Curved','B – Straight'].index(p.get('style') or '') if (p.get('style') or '') in ['','A – Curved','B – Straight'] else 0); attributes=st.text_area('Additional attributes (JSON)',json.dumps(p.get('attributes') or {}));
        if st.form_submit_button('Save classification'):
            try:
                if color=='White' and style=='B – Straight': raise ValueError('White is curved only')
                db.table('inventory').update(dict(machine=machine,color=color,style=style,attributes=json.loads(attributes))).eq('id',p['id']).execute(); st.success('Saved')
            except Exception as e: st.error(str(e))

def customers(db):
    st.header('Customer Directory'); existing=rows(db,'customers_v21'); q=st.text_input('Search directory'); kind=st.selectbox('Customer type',['All customers','General buyers','Roastery customers']); visible=[p for p in existing if q.casefold() in str(p).casefold() and (kind=='All customers' or p.get('roastery' if kind=='Roastery customers' else 'general'))]; st.dataframe([{'Customer':p['name'],'Phone':p.get('phone'),'Address':p.get('address'),'Type':'Roastery Customer' if p.get('roastery') else 'General Buyer'} for p in visible],hide_index=True); selected=st.selectbox('Profile',[None]+visible,format_func=lambda x:x['name'] if x else 'New profile'); selected=selected or {}
    with st.form('customer_profile'+str(selected.get('id','new'))):
        name=st.text_input('Name',selected.get('name','')); phone=st.text_input('Phone',selected.get('phone','')); general=st.checkbox('General buyer',selected.get('general',True)); roast=st.checkbox('Roastery customer',selected.get('roastery',False)); notes=st.text_area('Notes',selected.get('notes',''))
        if st.form_submit_button('Save profile') and name.strip():
            db.table('customers_v21').upsert(dict(id=selected.get('id',str(uuid4())),name=name,phone=phone,general=general,roastery=roast,notes=notes)).execute(); st.session_state['_executive_notice']='Customer profile saved.'; st.rerun()

def green(db):
    st.header('Green coffee inventory'); lots=rows(db,'green_coffee_v21'); st.dataframe(lots,hide_index=True)
    with st.form('green_lot'):
        name=st.text_input('Coffee lot'); grams=st.number_input('Green weight (g)',1,1000000,1000); cost=st.number_input('Total landed cost',0.)
        if st.form_submit_button('Add lot') and name.strip(): db.table('green_coffee_v21').insert(dict(id=str(uuid4()),name=name,grams=grams,cost_per_g=cost/grams)).execute(); st.rerun()
    if lots:
        lot=st.selectbox('Lot',lots,format_func=lambda x:x['name']); weight=st.number_input('Green grams used',1,1000000,400); st.metric('Bean cost',f"${weight*float(lot['cost_per_g']):.2f}")
        if st.button('Record consumption'): rpc(db,'consume_green_v21',dict(p_id=lot['id'],p_grams=weight))
