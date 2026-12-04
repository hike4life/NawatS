import streamlit as st
from upgrade import rows
from coffee_v22 import products, orders, create, LEVELS
from compact_ui import metrics
from coffee_links import verified_roast
import html

def render(db):
    st.header('Cafeteros')
    ps={p['id']:p for p in products(db)}
    sales=[s for s in rows(db,'sales') if s.get('product_id') in ps and str(s.get('customer_name') or '').strip()]
    groups={}
    for s in sales:
        name=s['customer_name'].strip(); phone=str(s.get('customer_phone') or '').strip()
        groups.setdefault((name.casefold(),phone),[]).append(s)
    if not groups: st.info('No named coffee purchases found.'); return
    search=st.text_input('Search Cafeteros').casefold()
    keys=[k for k in sorted(groups) if search in ' '.join(k)]
    if not keys: st.info('No matching customers.'); return
    k=st.selectbox('Customer',keys,format_func=lambda k:groups[k][0]['customer_name']+(' · '+k[1] if k[1] else ' · no phone recorded'))
    history=sorted(groups[k],key=lambda s:(str(s.get('sale_date') or ''),s['id']),reverse=True)
    bags=sum(int(s.get('quantity') or 0) for s in history); gross=sum(float(s.get('gross_total') or 0) for s in history)
    metrics([('Lifetime bags',bags),('Coffee spending',f'${gross:,.2f}'),('Transactions',len({s.get('order_id') or s['id'] for s in history}))])
    settings=db.table('coffee_catalog_v2').select('profile').eq('name','__nawat_settings__').execute().data
    threshold=int(settings[0]['profile'].get('threshold',10)) if settings else 10
    progress=bags%threshold
    st.subheader('Coffee Loyalty Rewards')
    metrics([('Purchased',progress),('Remaining',threshold-progress),('Free bags earned',bags//threshold)])
    cup='<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8h14v7a5 5 0 0 1-5 5H8a5 5 0 0 1-5-5zM17 9h2a3 3 0 0 1 0 6h-2M7 2v3m5-3v3"/></svg>'
    cells=''.join(f'<div style="flex:1;min-width:0;text-align:center;border-radius:6px;padding:6px 0;background:{"#dcebdc" if i<progress else "#eeeeee"};color:{"#278348" if i<progress else "#999999"}">{cup}</div>' for i in range(threshold))
    st.markdown('<div style="display:flex;gap:3px;margin:12px 0">'+cells+'</div>',unsafe_allow_html=True)
    st.caption(f'{progress} of {threshold} bags purchased · {progress/threshold:.0%} toward next reward. Lifetime estimate; redemptions not tracked yet.')
    from label_studio import CATALOG
    catalog=dict(CATALOG)
    for r in db.table('coffee_catalog_v2').select('*').execute().data or []:
        if isinstance(r['profile'],list): catalog[r['name']]=r['profile']
    os={o['id']:o for o in orders(db)}; batches={r['id']:r['profile'] for r in rows(db,'roast_batches_v2')}
    for s in history:
        p=ps[s['product_id']]; o=os.get(s.get('order_id')); key='caf'+str(s['id']); matches=[]
        if o:
            indices=[i for i,l in enumerate(o['lines']) if l['product_id']==p['id']]
            if len(indices)==1: matches=[batches[a['batch']] for a in o['coffee_meta'].get('allocations',[]) if a['line']==indices[0] and a['batch'] in batches]
        with st.expander(f"{p['name']} · {s['quantity']} bag(s) · ${float(s.get('gross_total') or 0):.2f} · {str(s.get('sale_date') or '')[:10]}"):
            if any(not verified_roast(p,b,catalog) for b in matches): st.warning('Existing roast association does not match a verified coffee link. Review before using.')
            matches=[b for b in matches if verified_roast(p,b,catalog)]
            for b in matches: st.write(f"Recorded roast: {b.get('coffee','')} · {b.get('roast','')} · {b.get('drop_temp','?')}°C");st.caption(str(b.get('notes') or ''))
            if not matches: st.caption('Roast details not linked to this purchase.')
            q=st.number_input('Reorder bags',1,value=int(s['quantity']),key=key+'q'); price=st.number_input('Price per bag',0.,value=float(p.get('default_price') or 0),format='%.2f',key=key+'p'); roast=st.selectbox('Requested roast',LEVELS,index=LEVELS.index(matches[0]['roast']) if matches and matches[0].get('roast') in LEVELS else 2,key=key+'r')
            if st.button('Create pending reorder',key=key+'go'):
                try:
                    create(db,[dict(product_id=p['id'],name=p['name'],quantity=q,price=price,roast=roast,requested_temp=None)],(s['customer_name'],s.get('customer_phone') or '',s.get('customer_address') or ''),s.get('payment_method') or 'Cash','Reorder from sale '+str(s['id']),key+'token');st.session_state.pop(key+'token',None);st.toast('Pending reorder created');st.rerun()
                except Exception as e: st.error(str(e))
    st.subheader('Customer roast records (not additional purchases)')
    for b in batches.values():
        if str(b.get('customer') or '').strip().casefold()==k[0]: st.write(f"{b.get('roast_date','')} · {b.get('coffee','')} · {b.get('roast','')} · {b.get('drop_temp','?')}°C")
    st.caption('Customer roast records match by name only. Purchases with different recorded phone numbers are kept separate to avoid merging different customers.')
