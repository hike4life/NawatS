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
def order_ref(o):
    return f"#{o['order_number']:05d}" if o.get('order_number') is not None else '#'+o['id'][:8]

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
    db.rpc('coffee_create_bulk_v2255',dict(p_id=token,p_lines=lines,p_customer=contact[0],p_phone=contact[1],p_address=contact[2],p_payment=payment,p_notes=notes)).execute()
    return token
def render(db):
    st.header('Coffee orders')
    with st.expander('＋ New order'):
        c=contact(db,'ord'); ps=[p for p in products(db) if (p.get('attributes') or {}).get('availability')!='sold_out']; selected=st.multiselect('Coffee products',ps,format_func=lambda p:p['name']); lines=[]
        for p in selected:
            from bulk_coffee import package_fields
            st.markdown('**'+p['name']+'**'); k='ord'+str(p['id'])
            line=package_fields(p,k); line.update(roast=st.selectbox('Requested roast',LEVELS,index=2,key=k+'r'),requested_temp=st.number_input('Requested drop °C (optional)',0.,300.,value=None,key=k+'t')); lines.append(line)
        payment=st.selectbox('Payment method',['Zelle','Venmo','Cash','Other']); notes=st.text_area('Instructions'); st.write('Total: $%.2f'%sum(l['quantity']*l['price'] for l in lines))
        if st.button('Save pending order',disabled=not lines):
            try: create(db,lines,c,payment,notes,'new_order_token');st.session_state.pop('new_order_token',None);st.toast('Order saved');st.rerun()
            except Exception as e:st.error(str(e))
    filt=st.radio('Status',['All','Pending','Partially Prepared','Ready','Completed','Canceled'],horizontal=True);
    for o in sorted(orders(db),key=lambda o:o.get('created_at') or '',reverse=True):
        s=status(o)
        if filt!='All' and filt!=s:continue
        with st.expander(f"{order_ref(o)} · {s if s!='Ready' else 'Ready for '+o['coffee_meta'].get('fulfillment','Pickup')} · {o.get('customer') or 'Anonymous'} · {', '.join(l['name'] for l in o['lines'])} · ${sum(l['quantity']*l['price'] for l in o['lines']):.2f}"):
            for i,l in enumerate(o['lines']):st.write(f"{l['name']} · {l['quantity']-remaining(o,i)}/{l['quantity']} prepared · {l.get('package_oz',12):g} oz each · {l.get('roast','')}")
            st.caption(o['coffee_meta'].get('notes','')); k=o['id']; opts=['Unpaid','Paid','Refunded']; current=o['coffee_meta'].get('payment_status','Unpaid'); pay=st.radio('Payment status',opts,index=opts.index(current),key=k+'pay',horizontal=True)
            if st.button('Save payment status',key=k+'savepay'):
                db.rpc('coffee_payment_v22',dict(p_id=k,p_status=pay)).execute();st.rerun()
            if o['status']=='pending':
                if st.button('Prepare in Label Studio',key=k+'prep',disabled=s=='Ready'):st.session_state.update(nav_jump=k);st.rerun()
                completion(db,o,'orders')
                if st.checkbox('Confirm cancellation',key=k+'confirm') and st.button('Cancel order',key=k+'cancel'):
                    try:db.rpc('coffee_cancel_bulk_v2255',dict(p_id=k,p_cancel=True)).execute();st.rerun()
                    except Exception as e:st.error(str(e))
def show_profile(p):
    for field,label in [('coffee','Coffee'),('customer','Customer'),('roast_date','Roast date'),('roast','Roast level'),('drop_temp','Drop °C'),('process','Process'),('notes','Tasting notes')]:
        if p.get(field) not in (None,''): st.write(f"{label}: {p[field]}")

def history(db):
    from label_studio import make_pdf, label_filename
    from full_features import roast_edit
    st.subheader('Roast history'); q=st.text_input('Search customer or roast',key='roast_search').casefold()
    batches={r['id']:r for r in rows(db,'roast_batches_v2')}; links={}
    for o in orders(db):
        for a in o['coffee_meta'].get('allocations',[]): links.setdefault(a['batch'],[]).append((o,a))
    for k,r in sorted(batches.items(),key=lambda kv:(str(kv[1]['profile'].get('roast_date','')),str(kv[1].get('created_at',''))),reverse=True):
        p=r['profile']; linked=links.get(k,[]); customer=p.get('customer') or 'Stock roast'
        if len(linked)==1: customer=linked[0][0].get('customer') or 'Anonymous'
        qty=sum(a['qty'] for o,a in linked) if linked else p.get('prepared_qty')
        label=f"{p.get('roast_date','')} · {customer} · {p.get('coffee','')} · {p.get('drop_temp','?')}°C"+(f" · {qty} bag(s)" if qty else '')
        if q not in (label+str(p)).casefold(): continue
        with st.expander(label):
            show_profile(p)
            for o,a in linked: st.caption(f"Order {order_ref(o)} · {status(o)}")
            try: st.download_button('Reprint label',make_pdf(p),label_filename(p),key='rh'+k)
            except Exception as e: st.warning(f'Label unavailable: {e}')
            st.button('Repeat roast',key='repeat'+k,on_click=lambda profile=p: st.session_state.update(repeat_roast={x:y for x,y in profile.items() if x not in ('order_id','order_line','prepared_qty','fulfillment')},section_Roastery=7,ls_mode='Standalone'))
            roast_edit(db,k,p)
def recent(db):
    st.header('Recent sales'); ps={p['id']:p['name'] for p in rows(db,'inventory')}; groups={}
    for r in sorted(rows(db,'sales'),key=lambda r:(str(r.get('sale_date') or ''),r['id']),reverse=True):groups.setdefault(r.get('order_id') or str(r['id']),[]).append(r)
    limit_choice = st.segmented_control(
        'Show recent sales', ['20', '50', 'All'], default='20',
        key='overview_recent_sales_limit',
    )
    transactions = list(groups.values())
    visible_transactions = transactions if limit_choice == 'All' else transactions[:int(limit_choice or '20')]
    st.caption(f'Transaction / Date · Sale · Profit · Showing {len(visible_transactions)} of {len(transactions)} transactions')
    for g in visible_transactions:
        names=[ps.get(r['product_id'],'Unknown product') for r in g]; first=g[0]
        import html
        extra=len(g)-1; profit=sum(r['net_profit'] or 0 for r in g); gross=sum(r['gross_total'] or 0 for r in g)
        name=html.escape(names[0]+(f' + {extra} items' if extra else '')); customer=html.escape(str(first.get('customer_name') or 'Anonymous')); day=html.escape(str(first.get('sale_date') or '')[:10]); color='#15803D' if profit>=0 else '#DC2626'
        st.markdown(f'<div style="display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:8px;align-items:center;border-bottom:1px solid #E2E8F0;padding:5px 0;font-size:13px"><div><b>{name}</b><div style="font-size:11px;color:#64748B">{customer} · {day}</div></div><div>${gross:,.2f}</div><div style="color:{color}">${profit:,.2f}</div></div>',unsafe_allow_html=True)
        notes = list(dict.fromkeys(str(r.get('notes') or '').strip() for r in g if str(r.get('notes') or '').strip()))
        if extra:
            with st.expander(f'Items ({len(g)})'):
                detail = []
                for n, r in zip(names, g):
                    detail.append({
                        'Product': n,
                        'Qty': int(r.get('quantity') or 0),
                        'Unit price': float(r.get('unit_sale_price') or 0),
                        'Sale': float(r.get('gross_total') or 0),
                        'Cost': float(r.get('landed_cost_total') or 0),
                        'Profit': float(r.get('net_profit') or 0),
                    })
                st.dataframe(
                    pd.DataFrame(detail), hide_index=True, use_container_width=True,
                    column_config={
                        'Unit price': st.column_config.NumberColumn(format='$%.2f'),
                        'Sale': st.column_config.NumberColumn(format='$%.2f'),
                        'Cost': st.column_config.NumberColumn(format='$%.2f'),
                        'Profit': st.column_config.NumberColumn(format='$%.2f'),
                    },
                )
                st.caption(f'Transaction total: ${gross:,.2f} sale · ${profit:,.2f} profit')
                notes = list(dict.fromkeys(str(r.get('notes') or '').strip() for r in g if str(r.get('notes') or '').strip()))
                if notes:
                    st.markdown('**Notes**')
                    for note in notes:
                        st.write(note)
        elif notes:
            with st.popover('📝 Notes'):
                for note in notes:
                    st.write(note)



def completion(db,o,context):
    k=context+o['id']; state=status(o)
    if o['status']!='pending': return
    if state!='Ready': st.caption('A roast label is optional. Confirm physical preparation before completing.')
    with st.container(border=True):
        st.markdown('**Finalize sale**')
        prices=[]; original=sum(l['quantity']*l['price'] for l in o['lines'])
        discount=st.number_input('Discount ($)',0.,float(original),0.,step=0.01,format='%.2f',key=k+'discount_dollars')
        factor=(original-discount)/original if original else 1.0
        for i,l in enumerate(o['lines']):
            prices.append(st.number_input(f"{l['name']} × {l['quantity']} — final price per package ($)",0.,value=round(float(l['price'])*factor,6),step=0.01,format='%.2f',key=k+'price_dollars'+str(i)+str(discount)))
        methods=list(dict.fromkeys([o.get('payment') or 'Cash','Zelle','Venmo','Cash','Card','Other']))
        payment=st.selectbox('Payment method',methods,key=k+'method')
        a,b=st.columns(2); shipping=a.number_input('Shipping ($)',0.,value=float(o.get('shipping') or 0),key=k+'shipping'); fees=b.number_input('Fees ($)',0.,value=float(o.get('fees') or 0),key=k+'fees')
        total=sum(l['quantity']*p for l,p in zip(o['lines'],prices)); cost=sum(l['quantity']*float(l.get('cost') or 0) for l in o['lines'])
        st.caption(f'Original: ${original:,.2f} · Discount: ${original-total:,.2f}')
        if abs((original-total)-discount)>0.005: st.caption('Manual price adjustments changed the effective discount.')
        a,b=st.columns(2); a.metric('Revenue',f'${total:,.2f}'); b.metric('Profit',f'${total-cost-shipping-fees:,.2f}')
        confirmed=st.checkbox('Confirm payment and fulfillment',key=k+'confirmed')
        if st.button('Complete Order & Record Sale',icon=':material/check_circle:',type='primary',disabled=not confirmed,key=k+'complete'):
            try:
                db.rpc('coffee_complete_bulk_v2255',dict(p_id=o['id'],p_prices=prices,p_payment=payment,p_shipping=shipping,p_fees=fees)).execute()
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


def dashboard(db):
    from compact_ui import metrics
    st.header('Roastery dashboard')
    ps=products(db); ids={p['id'] for p in ps}; sales=[r for r in rows(db,'sales') if r.get('product_id') in ids]; os=orders(db)
    money=lambda x:f'${x:,.2f}'
    metrics([('Coffee revenue',money(sum(float(r.get('gross_total') or 0) for r in sales))),('Coffee profit',money(sum(float(r.get('net_profit') or 0) for r in sales))),('Units sold',sum(int(r.get('quantity') or 0) for r in sales)),('Coffee varieties',len(ps))])
    metrics([('Recorded stock capital',money(sum(float(p.get('stock') or 0)*float(p.get('landed_cost') or 0) for p in ps))),('Recorded retail value',money(sum(float(p.get('stock') or 0)*float(p.get('default_price') or 0) for p in ps))),('Pending orders',sum(o['status']=='pending' for o in os)),('Ready orders',sum(status(o)=='Ready' for o in os))])
    st.caption('All-time sales. Stock values use existing inventory units; green lots are shown separately to avoid assuming they are additional capital.')
    st.subheader('Green coffee lots')
    lots=[l for l in rows(db,'green_coffee_v21') if l.get('coffee_product_id') in ids]
    if lots:
        st.dataframe([{'Coffee':l['name'],'Remaining lb':round(l['grams']/453.59237,2),'Recorded cost':round(l['grams']*float(l.get('cost_per_g') or 0),2)} for l in lots],hide_index=True)
    else: st.caption('No linked green lots.')
    st.subheader('Coffee sales by product')
    if sales:
        df=pd.DataFrame(sales); df['Coffee']=df.product_id.map({p['id']:p['name'] for p in ps}); st.dataframe(df.groupby('Coffee',as_index=False)[['quantity','gross_total','net_profit']].sum(),hide_index=True)
