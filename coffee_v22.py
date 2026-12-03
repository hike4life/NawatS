import streamlit as st
from uuid import uuid4
from upgrade import rows
from datetime import date
import pandas as pd
LEVELS=['Light','Light-Medium','Medium','Medium-Dark','Dark']
def products(db):
    return [p for p in rows(db,'inventory') if str(p.get('category') or '').strip().lower() in ('coffee','coffee beans','roasted coffee','roasted coffee beans')]
def orders(db):
    return [o for o in rows(db,'orders_v21') if o.get('coffee_meta') is not None]
def remaining(o,i):
    return int(o['lines'][i]['quantity'])-sum(a['qty'] for a in o['coffee_meta'].get('allocations',[]) if a['line']==i)
def status(o):
    if o['status']!='pending': return o['status'].title()
    r=sum(remaining(o,i) for i in range(len(o['lines'])))
    return 'Ready' if r==0 else 'Pending' if r==sum(l['quantity'] for l in o['lines']) else 'Partially Prepared'
def contact(db,key):
    profiles=rows(db,'customers_v21'); p=st.selectbox('Customer',[None]+profiles,format_func=lambda x: (x['name']+' · '+str(x.get('phone') or '')) if x else 'New / anonymous',key=key+'pick') or {}; k=key+str(p.get('id','new'))
    return (st.text_input('Name',p.get('name') or '',key=k+'n'),st.text_input('Phone',p.get('phone') or '',key=k+'p'),st.text_input('Address',p.get('address') or '',key=k+'a'))
def create(db,lines,contact,payment,notes,key):
    token=st.session_state.setdefault(key,str(uuid4()))
    db.rpc('coffee_create_v22',dict(p_id=token,p_lines=lines,p_customer=contact[0],p_phone=contact[1],p_address=contact[2],p_payment=payment,p_notes=notes)).execute()
    return token
def render(db):
    st.header('Coffee orders')
    with st.expander('＋ New order'):
        c=contact(db,'ord'); ps=products(db); selected=st.multiselect('Coffee products',ps,format_func=lambda p:p['name']); lines=[]
        for p in selected:
            st.markdown('**'+p['name']+'**'); k='ord'+str(p['id']); a,b=st.columns(2); q=a.number_input('Bags',1,value=1,key=k+'q'); price=b.number_input('Price per bag',0.,value=float(p.get('default_price') or 0),key=k+'p'); roast=st.selectbox('Requested roast',LEVELS,index=2,key=k+'r'); temp=st.number_input('Requested drop °C (optional)',0.,300.,value=None,key=k+'t'); lines.append(dict(product_id=p['id'],name=p['name'],quantity=q,price=price,roast=roast,requested_temp=temp))
        payment=st.selectbox('Payment method',['Zelle','Venmo','Cash','Other']); notes=st.text_area('Instructions'); st.write('Total: $%.2f'%sum(l['quantity']*l['price'] for l in lines))
        if st.button('Save pending order',disabled=not lines):
            try: create(db,lines,c,payment,notes,'new_order_token');st.session_state.pop('new_order_token',None);st.toast('Order saved');st.rerun()
            except Exception as e:st.error(str(e))
    filt=st.selectbox('Status',['All','Pending','Partially Prepared','Ready','Completed','Canceled']);
    for o in sorted(orders(db),key=lambda o:o.get('created_at') or '',reverse=True):
        s=status(o)
        if filt!='All' and filt!=s:continue
        with st.expander(f"{s} · {o.get('customer') or 'Anonymous'} · ${sum(l['quantity']*l['price'] for l in o['lines']):.2f}"):
            for i,l in enumerate(o['lines']):st.write(f"{l['name']} · {l['quantity']-remaining(o,i)}/{l['quantity']} prepared · {l.get('roast','')}")
            st.caption(o['coffee_meta'].get('notes','')); k=o['id']; opts=['Unpaid','Paid','Refunded']; current=o['coffee_meta'].get('payment_status','Unpaid'); pay=st.selectbox('Payment status',opts,index=opts.index(current),key=k+'pay')
            if st.button('Save payment status',key=k+'savepay'):
                db.rpc('coffee_payment_v22',dict(p_id=k,p_status=pay)).execute();st.rerun()
            if o['status']=='pending':
                if st.button('Prepare in Label Studio',key=k+'prep',disabled=s=='Ready'):st.session_state.update(nav_jump=k);st.rerun()
                completion(db,o,'orders')
                if st.checkbox('Confirm cancellation',key=k+'confirm') and st.button('Cancel order',key=k+'cancel'):
                    try:db.rpc('coffee_finish_v22',dict(p_id=k,p_cancel=True)).execute();st.rerun()
                    except Exception as e:st.error(str(e))
def history(db):
    from label_studio import make_pdf, label_filename
    st.subheader('Roast history'); q=st.text_input('Search customer or roast',key='roast_search'); batches={r['id']:r['profile'] for r in rows(db,'roast_batches_v2')}; linked=set()
    for o in orders(db):
        for a in o['coffee_meta'].get('allocations',[]):
            p=batches.get(a['batch'],{}); linked.add(a['batch']); label=f"{o.get('customer') or 'Anonymous'} · {p.get('coffee','')} · {p.get('drop_temp','?')}°C · {a['qty']} bags"
            if q.lower() in (label+str(p)).lower():
                with st.expander(label):
                    st.write(p);st.caption(status(o))
                    if p:
                        st.download_button('Reprint label',make_pdf(p),label_filename(p),key='rh'+o['id']+str(a['line'])+a['batch'])
                        st.button('Repeat roast',key='repeat'+o['id']+str(a['line'])+a['batch'],on_click=lambda profile=p: st.session_state.update(repeat_roast=profile,section_Roastery=22,show_record_roast=True))
    for k,p in batches.items():
        if k not in linked and q.lower() in str(p).lower():
            with st.expander(f"{p.get('roast_date','')} · {p.get('coffee','')} · {p.get('drop_temp','?')}°C · Unlinked"):
                st.write(p)
                try:
                    st.download_button('Reprint label',make_pdf(p),label_filename(p),key='rh'+k)
                    st.button('Repeat roast',key='repeat'+k,on_click=lambda profile=p: st.session_state.update(repeat_roast=profile,section_Roastery=22,show_record_roast=True))
                except Exception:pass
def recent(db):
    st.header('Recent sales'); ps={p['id']:p['name'] for p in rows(db,'inventory')}; groups={}
    for r in sorted(rows(db,'sales'),key=lambda r:(str(r.get('sale_date') or ''),r['id']),reverse=True):groups.setdefault(r.get('order_id') or str(r['id']),[]).append(r)
    st.caption('Transaction / Date · Sale · Profit')
    for g in list(groups.values())[:10]:
        names=[ps.get(r['product_id'],'Unknown product') for r in g]; first=g[0]
        import html
        extra=len(g)-1; profit=sum(r['net_profit'] or 0 for r in g); gross=sum(r['gross_total'] or 0 for r in g)
        name=html.escape(names[0]+(f' + {extra} items' if extra else '')); customer=html.escape(str(first.get('customer_name') or 'Anonymous')); day=html.escape(str(first.get('sale_date') or '')[:10]); color='#15803D' if profit>=0 else '#DC2626'
        st.markdown(f'<div style="display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:8px;align-items:center;border-bottom:1px solid #E2E8F0;padding:5px 0;font-size:13px"><div><b>{name}</b><div style="font-size:11px;color:#64748B">{customer} · {day}</div></div><div>${gross:,.2f}</div><div style="color:{color}">${profit:,.2f}</div></div>',unsafe_allow_html=True)
        if extra:
            with st.expander('Items'):
                for n,r in zip(names,g):st.write(n,r['quantity'])


def completion(db,o,context):
    k=context+o['id']; state=status(o)
    if state!='Ready':
        st.info('Complete preparation before recording the sale.'); return
    with st.container(border=True):
        st.markdown('**Finalize sale**')
        prices=[]; original=sum(l['quantity']*l['price'] for l in o['lines'])
        discount=st.number_input('Discount ($)',0.,float(original),0.,step=0.01,format='%.2f',key=k+'discount_dollars')
        factor=(original-discount)/original if original else 1.0
        for i,l in enumerate(o['lines']):
            prices.append(st.number_input(f"{l['name']} × {l['quantity']} — final price per bag ($)",0.,value=round(float(l['price'])*factor,6),step=0.01,format='%.6f',key=k+'price_dollars'+str(i)+str(discount)))
        methods=list(dict.fromkeys([o.get('payment') or 'Cash','Zelle','Venmo','Cash','Card','Other']))
        payment=st.selectbox('Payment method',methods,key=k+'method')
        a,b=st.columns(2); shipping=a.number_input('Shipping ($)',0.,value=float(o.get('shipping') or 0),key=k+'shipping'); fees=b.number_input('Fees ($)',0.,value=float(o.get('fees') or 0),key=k+'fees')
        total=sum(l['quantity']*p for l,p in zip(o['lines'],prices)); cost=sum(l['quantity']*float(l.get('cost') or 0) for l in o['lines'])
        st.caption(f'Original: ${original:,.2f} · Discount: ${original-total:,.2f}')
        if abs((original-total)-discount)>0.005: st.caption('Manual price adjustments changed the effective discount.')
        a,b=st.columns(2); a.metric('Revenue',f'${total:,.2f}'); b.metric('Profit',f'${total-cost-shipping-fees:,.2f}')
        confirmed=st.checkbox('Payment received and order picked up or shipped',key=k+'confirmed')
        if st.button('Complete Order & Record Sale',icon=':material/check_circle:',type='primary',disabled=not confirmed,key=k+'complete'):
            try:
                db.rpc('coffee_complete_v221',dict(p_id=o['id'],p_prices=prices,p_payment=payment,p_shipping=shipping,p_fees=fees)).execute()
                st.toast('Sale recorded'); st.rerun()
            except Exception as e: st.error(str(e))

def existing_sale(db):
    mode=st.segmented_control('Transaction',['New transaction','Existing order'],default='New transaction',key='sale_mode_v221')
    if mode!='Existing order': return False
    open_orders=[o for o in orders(db) if o['status']=='pending']
    if not open_orders: st.info('No open coffee orders.'); return True
    o=st.selectbox('Existing order',open_orders,format_func=lambda o:f"{o.get('customer') or 'Anonymous'} · {status(o)} · {o['id'][:8]}")
    for l in o['lines']: st.write(f"{l['name']} × {l['quantity']}")
    completion(db,o,'checkout'); return True
