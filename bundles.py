import streamlit as st
from compact_ui import metrics
from uuid import uuid4
from upgrade import rows
from executive import notify
from decimal import Decimal, ROUND_HALF_UP

def builder(db):
    st.header('Bundle Builder')
    products={p['id']:p for p in rows(db,'inventory')}
    templates=rows(db,'bundle_templates_v21')
    st.dataframe([{'Bundle':t['name'],'Price':t['price'],'Components':len(t['components'])} for t in templates],hide_index=True)
    t=st.selectbox('Template',[None]+templates,format_func=lambda x:x['name'] if x else 'Create new') or {}
    name=st.text_input('Bundle name',t.get('name',''),key='bn'+str(t.get('id')))
    mode=st.radio('Type',['Custom / configurable','Assemble fixed stock'])
    ids=st.multiselect('Accessory components',list(products),default=[x['product_id'] for x in t.get('components',[]) if x['product_id'] in products],format_func=lambda i:products[i]['name'])
    components=[dict(product_id=i,quantity=st.number_input('Units per set · '+products[i]['name'],1,value=next((x['quantity'] for x in t.get('components',[]) if x['product_id']==i),1),key='bq'+str(i))) for i in ids]
    price=st.number_input('Selling price',0.,value=float(t.get('price',0)))
    allowed=[]
    if mode=='Custom / configurable':
        allowed=st.multiselect('Compatible optional portafilters (verify fit)',[i for i in products if i not in ids and 'portafilter' in str(products[i].get('category','')).lower()],default=[i for i in t.get('portafilter_ids',[]) if i in products and i not in ids],format_func=lambda i:products[i]['name'])
    cost=sum(float(products[x['product_id']].get('landed_cost') or 0)*x['quantity'] for x in components)
    available=min((int(products[x['product_id']].get('stock') or 0)//x['quantity'] for x in components),default=0)
    metrics([('Accessory cost',f'${cost:.2f}'),('Available sets',available),('Accessory profit',f'${price-cost:.2f}')])
    if mode=='Assemble fixed stock':
        qty=st.number_input('Sets to assemble',1);sku=st.text_input('Fixed bundle SKU')
        if st.button('Assemble fixed stock',disabled=not name.strip() or not components or qty>available):
            try:db.rpc('assemble_bundle_final',dict(p_name=name.strip(),p_sku=sku,p_price=price,p_qty=qty,p_components=components)).execute();notify('Fixed bundles assembled.')
            except Exception as e:st.error(str(e))
    elif st.button('Save template',disabled=not name.strip() or not components):
        try:db.table('bundle_templates_v21').upsert(dict(id=t.get('id',str(uuid4())),name=name.strip(),components=components,portafilter_ids=allowed,price=price)).execute();notify('Bundle template saved.')
        except Exception as e:st.error(str(e))

def add_bundle(db,products,cart):
    with st.expander('Add a barista bundle'):
        templates=rows(db,'bundle_templates_v21'); t=st.selectbox('Bundle',[None]+templates,format_func=lambda x:x['name'] if x else 'Select bundle')
        if not t:return
        ids=[i for i in t['portafilter_ids'] if i in products]; pid=st.selectbox('Optional compatible portafilter',[None]+ids,format_func=lambda i:products[i]['name'] if i else 'Accessories only')
        parts=[dict(x) for x in t['components']]+([dict(product_id=pid,quantity=1)] if pid else [])
        price=st.number_input('Complete set price',0.,value=float(t['price'])+(float(products[pid].get('default_price') or 0) if pid else 0),key='bundleprice'+t['id']+str(pid))
        if any(x['product_id'] not in products for x in parts):st.error('Missing component');return
        cost=sum(float(products[x['product_id']].get('landed_cost') or 0)*x['quantity'] for x in parts);st.caption(f'Cost ${cost:.2f} · Profit before fees ${price-cost:.2f}')
        if st.button('Add complete set'):
            # Store one cart group; expand into actual stock lines only at checkout.
            cart.append(dict(bundle_id=str(uuid4()),name=t['name']+(' · '+products[pid]['name'] if pid else ''),quantity=1,price=price,parts=parts));st.rerun()

def expand_cart(cart,products):
    result=[]
    for l in cart:
        if 'parts' not in l:result.append(dict(l));continue
        parts=l['parts']; weights=[Decimal(str(products[x['product_id']].get('landed_cost') or 0))*x['quantity'] for x in parts]; total=sum(weights); gross=Decimal(str(l['price'])); remaining=gross
        for i,x in enumerate(parts):
            amount=remaining if i==len(parts)-1 else min(remaining,(gross*(weights[i]/total if total else Decimal(1)/len(parts))).quantize(Decimal('.01'),rounding=ROUND_HALF_UP));remaining-=amount
            result.append(dict(product_id=x['product_id'],name=products[x['product_id']]['name'],quantity=x['quantity']*l['quantity'],price=float(amount/x['quantity']),bundle_name=l['name']))
    return result
