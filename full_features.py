import streamlit as st
from uuid import uuid4
from upgrade import rows
import re

def importer():
    with st.expander('Intelligent Coffee Importer',expanded=True):
        f=st.file_uploader('Supplier PDF, photo or screenshot',type=['pdf','png','jpg','jpeg','webp'])
        url=st.text_input('Supplier URL (reference)')
        raw=st.text_area('Supplier description / copied webpage text')
        if st.button('Extract supplier information'):
            try:
                if f:
                    if f.type=='application/pdf':
                        import pymupdf
                        with pymupdf.open(stream=f.getvalue(),filetype='pdf') as doc: raw+='\n'+'\n'.join(p.get_text() for p in doc)
                    else:
                        from PIL import Image
                        import pytesseract
                        raw+='\n'+pytesseract.image_to_string(Image.open(f))
                fields={}
                for line in raw.splitlines():
                    m=re.match(r'\s*(country|origin|region|variety|process|processing|grade|coffee|name|tasting notes|flavor notes|producer|farm|harvest)\s*[:–-]\s*(.+)',line,re.I)
                    if m: fields[m[1].lower()]=m[2].strip()
                for key,aliases in {'name':['coffee','name'],'country':['country','origin'],'region':['region','variety'],'process':['process','processing'],'grade':['grade'],'supplier':['tasting notes','flavor notes']}.items():
                    value=next((fields[a] for a in aliases if a in fields),'')
                    if value: st.session_state['catalog_'+key]=value
                st.session_state['supplier_source']={'url':url,'text':raw[:20000],'fields':fields}
                st.info('Review extracted fields below. Unrecognized fields remain blank; URL is saved as a reference, not fetched.')
            except Exception as e: st.error(f'Extraction failed: {e}. Paste supplier text instead.')

def lots(db, catalog):
    with st.expander('Green coffee lots and replenishment'):
        ps=[p for p in rows(db,'inventory') if p.get('coffee_catalog_key') in catalog]
        if not ps: return
        p=st.selectbox('Registered coffee',ps,format_func=lambda x:x['name'],key='lot_product')
        attrs=p.get('attributes') or {}; modes=['manual','tracked','sold_out']; current=attrs.get('availability','manual'); mode=st.radio('Availability',modes,index=modes.index(current) if current in modes else 0,key='avail'+str(p['id']))
        if st.button('Save availability'):
            db.table('inventory').update({'attributes':dict(attrs,availability=mode)}).eq('id',p['id']).execute();st.rerun()
        unit=st.selectbox('Purchase unit',['lb','kg','g','400 g batches']); amount=st.number_input('Purchased green quantity',min_value=0.01,value=1.0); grams=max(1,round(amount*{'lb':453.59237,'kg':1000,'g':1,'400 g batches':400}[unit])); cost=st.number_input('Total purchase cost',0.,value=0.)
        if st.button('Add green lot'):
            try:
                db.table('green_coffee_v21').insert(dict(id=str(uuid4()),name=p['coffee_catalog_key'],grams=grams,cost_per_g=cost/grams,coffee_product_id=p['id'])).execute();st.rerun()
            except Exception as e: st.error(str(e))
        for lot in rows(db,'green_coffee_v21'):
            if lot.get('coffee_product_id')==p['id']:
                st.write(f"{lot['id'][:8]} · {lot['grams']} g remaining")
                with st.expander('Adjust lot '+lot['id'][:8]):
                    actual=st.number_input('Actual remaining grams',0,value=int(lot['grams']),key='adj'+lot['id']); reason=st.text_input('Reason',key='reason'+lot['id'])
                    if st.button('Save adjustment',key='save'+lot['id']):
                        db.rpc('coffee_adjust_green_v2255',dict(p_id=lot['id'],p_grams=actual,p_reason=reason)).execute();st.rerun()

def settings(db):
    st.header('Loyalty settings')
    r=db.table('coffee_catalog_v2').select('profile').eq('name','__nawat_settings__').execute().data
    old=r[0]['profile'] if r else {'threshold':10}
    threshold=st.radio('Bags per reward',[10,12],index=0 if old.get('threshold',10)==10 else 1)
    if st.button('Save loyalty settings'):
        db.table('coffee_catalog_v2').upsert({'name':'__nawat_settings__','profile':{'threshold':threshold}}).execute();st.rerun()

def roast_edit(db,k,p):
    from datetime import date, datetime, timezone
    from coffee_v22 import LEVELS
    with st.expander('Correct roast details'):
        notes=st.text_area('Tasting notes',p.get('notes',''),key='editnotes'+k)
        temp=st.number_input('Drop temperature °C',0.,300.,float(p.get('drop_temp') or 0),key='edittemp'+k)
        try: old_date=date.fromisoformat(str(p.get('roast_date'))[:10])
        except ValueError: old_date=date.today()
        day=st.date_input('Roast date',old_date,key='editdate'+k)
        roast=st.selectbox('Actual roast level',LEVELS,index=LEVELS.index(p['roast']) if p.get('roast') in LEVELS else 2,key='editroast'+k)
        if st.button('Save roast corrections',key='editgo'+k):
            fields=dict(notes=notes,drop_temp=temp,roast_date=str(day),roast=roast)
            if all(p.get(x)==y for x,y in fields.items()): st.info('No changes'); return
            revisions=list(p.get('revisions') or [])+[{'at':datetime.now(timezone.utc).isoformat(),'previous':{x:p.get(x) for x in fields}}]
            db.table('roast_batches_v2').update({'profile':dict(p,**fields,revisions=revisions)}).eq('id',k).execute();st.rerun()


def catalog_edit(db,catalog):
    from coffee_v22 import products, LEVELS
    from coffee_links import resolve
    with st.expander('Edit existing coffee'):
        name=st.selectbox('Coffee to edit',list(catalog),key='edit_catalog_pick')
        if not name: return
        profile=list(catalog[name]); matches=[p for p in products(db) if resolve(p,catalog)==name]
        product=matches[0] if len(matches)==1 else None
        with st.form('edit_catalog_'+name):
            country=st.text_input('Country',profile[0]); region=st.text_input('Region / variety',profile[1]); process=st.text_input('Process',profile[2]); grade=st.text_input('Grade',profile[3]); notes=[st.text_input(level+' tasting notes',profile[4][i]) for i,level in enumerate(LEVELS)]
            if product:
                attrs=product.get('attributes') or {}; collection=st.selectbox('Collection',['Artisan','Reserve'],index=1 if attrs.get('collection')=='Reserve' else 0)
                price=st.number_input('Selling price per bag',0.,value=float(product.get('default_price') or 0)); cost=st.number_input('Cost per bag',0.,value=float(product.get('landed_cost') or 0))
            else: st.caption('Link exactly one inventory product to edit pricing and collection.')
            if st.form_submit_button('Save coffee changes'):
                try:
                    if not country.strip() or not process.strip(): raise ValueError('Country and process are required')
                    db.rpc('coffee_catalog_edit_v2254',dict(p_name=name,p_profile=[country,region,process,grade,notes]+profile[5:],p_product=product['id'] if product else None,p_price=price if product else None,p_cost=cost if product else None,p_collection=collection if product else None)).execute()
                    st.session_state.pop('ls_order_marker',None);st.toast('Coffee updated');st.rerun()
                except Exception as e: st.error(str(e))
