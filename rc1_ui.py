from compact_ui import metrics
import streamlit as st
import pandas as pd
import plotly.express as px
import re
from upgrade import rows
from uuid import uuid4
from bundles import add_bundle, expand_cart
from executive import trend, COLORS, notify

def classify(p):
    p=dict(p); n=p['name'].lower()
    for field,patterns in {'machine':[('breville|sage','Breville'),('e61','E61'),('gaggia','Gaggia'),('marzocco','La Marzocco'),('nuova simonelli','Nuova Simonelli')],'color':[('rosewood','Rosewood'),('black','Black'),('white','White')],'style':[('curved','A – Curved'),('straight','B – Straight')]}.items():
        if not p.get(field):p[field]=next((v for pattern,v in patterns if re.search(pattern,n)),None)
    return p

def dashboard(db):
    st.header('Business overview'); products=pd.DataFrame(rows(db,'inventory')); sales=pd.DataFrame(rows(db,'sales'))
    capital=(products.stock.fillna(0)*products.landed_cost.fillna(0)).sum() if not products.empty else 0
    retail=(products.stock.fillna(0)*products.default_price.fillna(0)).sum() if not products.empty else 0
    metrics([('Revenue',f"${sales.get('gross_total',pd.Series(dtype=float)).sum():,.2f}"),('Profit',f"${sales.get('net_profit',pd.Series(dtype=float)).sum():,.2f}"),('Products',len(products)),('Inventory capital',f'${capital:,.2f}'),('Retail value',f'${retail:,.2f}'),('Units in stock',int(products.get('stock',pd.Series(dtype=float)).sum()))])
    if not products.empty:
        products['Capital']=products.stock.fillna(0)*products.landed_cost.fillna(0); products['Category']=products.category.fillna('Unclassified')
        a,b=st.columns(2); fig=px.bar(products.groupby('Category',as_index=False).Capital.sum().sort_values('Capital'),y='Category',x='Capital',orientation='h',title='Capital by category');fig.update_layout(showlegend=False,height=280,margin=dict(l=5,r=5,t=35,b=5));a.plotly_chart(fig,use_container_width=True,config={'displayModeBar':False}); b.plotly_chart(px.pie(products,names='Category',values='stock',hole=.55,title='Stock distribution',color_discrete_sequence=COLORS).update_layout(height=260,margin=dict(l=5,r=5,t=35,b=5)),use_container_width=True,config={'displayModeBar':False})
    if not sales.empty:
        a,b=st.columns(2)
        with a: trend(sales,'overview')
        b.plotly_chart(px.pie(sales,names='sale_type',values='gross_total',hole=.55,title='Sales channels',color_discrete_sequence=COLORS),use_container_width=True)
        st.subheader('Recent transactions'); st.dataframe(sales.sort_values('id',ascending=False).head(10)[['sale_date','customer_name','quantity','gross_total','net_profit']],hide_index=True)
    else:st.info('Sales analytics will populate after the first sale.')
    if not products.empty:
        with st.expander('Low stock alerts'):st.dataframe(products.loc[products.stock<=2,['name','stock']],hide_index=True)

def checkout(db):
    st.header('New Sale');
    if st.session_state.pop('pos_success',False):st.toast('Sale completed.',icon='✅')
    if st.session_state.get('pos_notes_warning'):
        st.warning(st.session_state.pop('pos_notes_warning'))
    products=[classify(p) for p in rows(db,'inventory')]; lookup={p['id']:p for p in products}; cart=st.session_state.setdefault('cart_v21',[]); left,right=st.columns([1.2,1]);
    def add(p):
        line=next((x for x in cart if x.get('product_id')==p['id']),None)
        if line:
            if line['quantity']<p['stock']:line['quantity']+=1
        else:cart.append(dict(product_id=p['id'],name=p['name'],quantity=1,price=float(p.get('default_price') or 0)))
        st.session_state['pos_rev']=st.session_state.get('pos_rev',0)+1;st.rerun()
    with left:
        q=st.text_input('Search products',placeholder='Breville, SKU, coffee…'); matches=[p for p in products if (p.get('stock') or 0)>0 and q.lower() in str(p).lower()]
        with st.expander('Product filters'):
            for field in ['category','machine','color','style']:
                opts=sorted({p.get(field) or 'Unclassified' for p in matches}); v=st.selectbox(field.title(),['All']+opts,key='pos_'+field)
                if v!='All':matches=[p for p in matches if (p.get(field) or 'Unclassified')==v]
            period=st.selectbox('Best seller period',['Last 30 days','Last 7 days','Last 90 days','All time'])
        counts={}
        history=rows(db,'sales'); days={'Last 30 days':30,'Last 7 days':7,'Last 90 days':90}.get(period); recent=[s for s in history if not days or str(s.get('sale_date') or '')[:10]>=(pd.Timestamp.now()-pd.Timedelta(days=days-1)).strftime('%Y-%m-%d')]
        for s in recent or history:counts[s['product_id']]=counts.get(s['product_id'],0)+(s.get('quantity') or 0)
        matches.sort(key=lambda p:(-counts.get(p['id'],0),p['name']))
        st.subheader('Search results' if q.strip() else '⚡ Best sellers')
        for p in (matches if q.strip() else matches[:8]):
            with st.container(key='quickrow_'+str(p['id']),border=True):
                a,b=st.columns([3,1]);a.markdown('**'+p['name']+'**');a.caption(f"${p.get('default_price') or 0:.2f} · {p['stock']} in stock")
                if b.button('＋ Add',key='quick'+str(p['id']),use_container_width=True):add(p)
        p=st.selectbox('All matching products',[None]+matches,format_func=lambda p:p['name'] if p else 'Select product')
        if p and st.button('Add selected product'):add(p)
        add_bundle(db,lookup,cart)
    with right:
        st.subheader('Current sale');
        if not cart:st.info('Select products to begin.');return
        for i,l in enumerate(cart):
            p=lookup.get(l.get('product_id'),{}); linekey=str(l.get('bundle_id',l.get('product_id'))); st.markdown('**'+l['name']+'**');a,b,c=st.columns([1,1,0.6]); l['quantity']=a.number_input('Qty',1,max(1,int(p.get('stock') or 0),int(l['quantity'])) if 'parts' not in l else 1000,int(l['quantity']),key='posqty'+linekey+'_'+str(st.session_state.get('pos_rev',0)));l['price']=b.number_input('Price',0.,value=float(l['price']),key='posprice'+linekey+'_'+str(st.session_state.get('pos_rev',0)))
            if c.button('🗑',help='Remove item',key='remove'+str(i)):cart.pop(i);st.session_state['pos_rev']=st.session_state.get('pos_rev',0)+1;st.rerun()
        profiles=rows(db,'customers_v21'); profile=st.selectbox('Customer profile',[None]+profiles,format_func=lambda p:p['name'] if p else 'Anonymous / new customer') or {}; customer=st.text_input('Customer name',profile.get('name') or '',key='poscust'+str(profile.get('id','new')));phone=st.text_input('Phone',profile.get('phone') or '',key='posphone'+str(profile.get('id','new')));address=st.text_input('Address',profile.get('address') or '',key='posaddr'+str(profile.get('id','new')));a,b=st.columns(2);channel=a.selectbox('Channel',['Local','Direct','Facebook Marketplace','eBay','Amazon','Other'],key='poschannel');payment=b.selectbox('Payment',['Cash','Zelle','Venmo','Apple Pay','Online','Other'],key='pospayment');shipping=a.number_input('Shipping',0.);fees=b.number_input('Fees',0.);gross=sum(l['quantity']*l['price'] for l in cart);expanded=expand_cart(cart,lookup);cost=sum(l['quantity']*(lookup.get(l['product_id'],{}).get('landed_cost') or 0) for l in expanded);a.metric('Total',f'${gross:,.2f}');b.metric('Profit',f'${gross-cost-shipping-fees:,.2f}')
        notes = st.text_area('Sale notes (optional)', key='pos_sale_notes_'+str(st.session_state.get('pos_rev',0)),
                             placeholder='Customer requests, delivery details, or other transaction notes')
        if st.button('Complete sale',type='primary',use_container_width=True):
            token = st.session_state.setdefault('cart_token', str(uuid4()))
            try:
                db.rpc('checkout_v21', dict(
                    p_id=token, p_lines=expanded, p_customer=customer, p_phone=phone,
                    p_address=address, p_channel=channel, p_payment=payment,
                    p_shipping=shipping, p_fees=fees, p_status='completed'
                )).execute()
            except Exception as e:
                st.error(f'Sale could not be confirmed: {e}')
            else:
                # checkout_v21 does not expose a notes parameter. Attach notes to
                # the completed sales rows using the same transaction UUID.
                note_error = None
                if notes.strip():
                    try:
                        matching = db.table('sales').select('id').eq('order_id', token).execute().data or []
                        if not matching:
                            raise RuntimeError('No matching sales rows found for this transaction ID.')
                        db.table('sales').update({'notes': notes.strip()}).eq('order_id', token).execute()
                    except Exception as e:
                        note_error = str(e)
                cart.clear()
                st.session_state.pop('cart_token', None)
                st.session_state['pos_rev'] = st.session_state.get('pos_rev', 0) + 1
                if note_error:
                    st.session_state['pos_notes_warning'] = (
                        f'Sale completed, but its notes could not be saved automatically '
                        f'(transaction {token}): {note_error}. Do NOT submit the sale again. '
                        'Use Sales Ledger → Edit sale to add the notes.'
                    )
                st.session_state['pos_success'] = True
                st.rerun()

def sale_actions(db,oid,original,products,compact=False):
    first=original[0]; key='edit_'+oid
    from contextlib import nullcontext
    action=st.radio('Transaction action',['Details','Edit sale','Cancel sale'],horizontal=True,key='action_'+oid) if compact else None
    if not compact or action=='Edit sale':
     with (nullcontext() if compact else st.expander('Edit sale')):
        ids=list(products); names=lambda x:products[x]['name']; lines=[]
        with st.form(key):
            for i,r in enumerate(original):
                a,b,c=st.columns([3,1,1]); pid=a.selectbox('Product',ids,index=ids.index(r['product_id']),format_func=names,key=key+'p'+str(i)); qty=b.number_input('Quantity',1,value=int(r['quantity']),key=key+'q'+str(i)); price=c.number_input('Unit price',0.,value=float(r['unit_sale_price']),key=key+'v'+str(i));lines.append(dict(product_id=pid,name=names(pid),quantity=qty,price=price))
            a,b=st.columns(2);meta=dict(customer=a.text_input('Customer',first.get('customer_name') or ''),phone=b.text_input('Phone',first.get('customer_phone') or ''),address=st.text_input('Address',first.get('customer_address') or ''),channel=a.text_input('Channel',first.get('sale_type') or ''),payment=b.text_input('Payment',first.get('payment_method') or ''),date=a.text_input('Sale date (YYYY-MM-DD or timestamp)',first.get('sale_date') or ''),notes=b.text_input('Notes',first.get('notes') or ''),shipping=a.number_input('Shipping',0.,value=float(sum(r.get('shipping_cost') or 0 for r in original))),fees=b.number_input('Fees',0.,value=float(sum(r.get('fees') or 0 for r in original))))
            if st.form_submit_button('Save changes',type='primary'):
                try:
                    pd.Timestamp(meta['date']);db.rpc('modify_sale_rc1',dict(p_key=oid,p_expected=original,p_lines=lines,p_meta=meta,p_cancel=False,p_return=True)).execute();notify('Sale updated and inventory reconciled.')
                except Exception as e:st.error(str(e))
    if not compact or action=='Cancel sale':
     with (nullcontext() if compact else st.expander('Cancel sale')):
        returned=st.checkbox('Return merchandise to stock',value=True,key='return'+oid);confirm=st.checkbox('Confirm cancellation',key='confirm'+oid)
        if st.button('Cancel transaction',disabled=not confirm,key='cancelrc'+oid):
            try:db.rpc('modify_sale_rc1',dict(p_key=oid,p_expected=original,p_lines=[],p_meta={},p_cancel=True,p_return=returned)).execute();notify('Sale canceled successfully.')
            except Exception as e:st.error(str(e))

def archived(db):
    with st.expander('Canceled transactions'):
        data=rows(db,'sale_archive_rc1');q=st.text_input('Search canceled sales')
        for r in reversed(data):
            if q.lower() in str(r).lower():
                st.caption(f"{r['transaction_key']} · {r['created_at']} · Returned: {r['returned']}");st.dataframe(r['snapshot'],hide_index=True)
    pending=[o for o in rows(db,'orders_v21') if o['status']=='pending' and o.get('coffee_meta') is None]
    if pending:
        with st.expander('Previously pending orders'):
            for o in pending:
                st.write(o['id'],o['customer']);a,b=st.columns(2)
                for col,label,cancel in [(a,'Complete',False),(b,'Cancel and restore',True)]:
                    if col.button(label,key=label+o['id']):
                        from upgrade import rpc
                        rpc(db,'finish_order_v21',dict(p_id=o['id'],p_cancel=cancel))
