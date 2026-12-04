import coffee_v22
from coffee_links import resolve
from datetime import date, datetime
from pathlib import Path
from io import BytesIO
from uuid import uuid4
import json
import re
import unicodedata
import streamlit as st
from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.lib.utils import ImageReader
import pymupdf as fitz


# ============================================================
# NAWATCORE V2.0 - ROASTERY & LABEL STUDIO
# ============================================================

LEVELS = [
    'Light',
    'Light-Medium',
    'Medium',
    'Medium-Dark',
    'Dark'
]

TEMPS = [198, 202, 205, 208, 211]


# ============================================================
# DEFAULT COFFEE CATALOG
# Suggested tasting profiles, not verified cupping results.
# ============================================================

CATALOG = {
    'Guatemala – Los Huipiles': [
        'Guatemala',
        'Huehuetenango',
        'Washed',
        'SHG',
        [
            'Lemon • Lime • Hazelnut',
            'Citrus • Cocoa Nib • Hazelnut',
            'Chocolate • Hazelnut • Sweet Citrus',
            'Dark Cocoa • Toasted Hazelnut • Caramel',
            'Bittersweet Chocolate • Roasted Nuts'
        ]
    ],

    'El Salvador – Santa Ana': [
        'El Salvador',
        'Santa Ana',
        'Natural',
        '',
        [
            'Red Berries • Orange • Floral',
            'Ripe Cherry • Honey • Citrus',
            'Milk Chocolate • Toasted Almond • Brown Sugar',
            'Dark Chocolate • Raisin • Brown Sugar',
            'Bittersweet Chocolate • Molasses'
        ]
    ],

    'El Salvador – Apaneca Pacas': [
        'El Salvador',
        'Apaneca – Pacas',
        'Natural',
        '',
        [
            'Strawberry • Red Cherry • Floral',
            'Ripe Berries • Honey • Stone Fruit',
            'Milk Chocolate • Cherry • Brown Sugar',
            'Dark Chocolate • Raisin • Caramel',
            'Bittersweet Chocolate • Dried Fruit • Molasses'
        ]
    ],

    'El Salvador – Puerto Arturo Pacamara': [
        'El Salvador',
        'Puerto Arturo – Pacamara',
        'Anaerobic Natural',
        '',
        [
            'Ripe Cherry • Peach • Honey',
            'Sweet Cherry • Stone Fruit • Floral',
            'Cherry Jam • Milk Chocolate • Toasted Nuts',
            'Dark Chocolate • Molasses • Ripe Fruit',
            'Semisweet Chocolate • Molasses • Lingering Fruit'
        ]
    ],

    'Brazil – Sul de Minas': [
        'Brazil',
        'Sul de Minas',
        'Natural',
        '17/18 FC SS',
        [
            'Orange Zest • Mild Nuts • Sweet Citrus',
            'Orange Zest • Peanut • Cocoa',
            'Peanut Butter • Chocolate • Sweet Nuts',
            'Baker’s Chocolate • Roasted Peanut • Cocoa',
            'Bittersweet Chocolate • Deep Toasted Nuts'
        ]
    ],

    'Colombia – Supremo BCT Select': [
        'Colombia',
        'Supremo BCT Select',
        'Washed',
        'Supremo 17/18',
        [
            'Citrus • Floral • Soft Fruit',
            'Walnut • Gentle Spice • Citrus',
            'Toasted Walnut • Chocolate • Caramel',
            'Semisweet Chocolate • Roasted Walnut • Spice',
            'Bittersweet Chocolate • Dark Fruit • Smoky Finish'
        ]
    ],

    'Nicaragua – Selva Negra': [
        'Nicaragua',
        'Matagalpa – Selva Negra',
        'Honey',
        '',
        [
            'Soft Fruit • Sweet Malt • Bright Acidity',
            'Gentle Fruit • Sweet Malt • Balanced Sweetness',
            'Rich Malt • Soft Fruit • Smooth Sweetness',
            'Toasted Malt • Rich Sweetness • Mild Smoke',
            'Deep Malt • Smoky Finish • Bold Body'
        ]
    ]
}


# ============================================================
# PDF LABEL GENERATOR - ORIGINAL V0.4 DESIGN
# ============================================================

DISPLAY_FIELDS={'brand':'NawatCORE logo','signature':'Crafted by Don Fredy','art':'Origin artwork','single_origin':'Single origin','grade':'Grade','country':'Country','region':'Region / variety','process':'Processing method','roast':'Roast level','notes':'Tasting notes','date':'Roast date','temp':'Drop temperature','contact':'Contact information'}
def label_filename(d):
    def clean(x):return re.sub(r'[^A-Za-z0-9-]+','',unicodedata.normalize('NFKD',str(x)).encode('ascii','ignore').decode())
    names=str(d.get('customer') or 'Stock').split(); customer=clean(names[0]+(names[-1][0] if len(names)>1 else '')) or 'Stock'
    country=str(d.get('country') or ''); code={'guatemala':'GTM','el salvador':'SLV','colombia':'COL','brazil':'BRA','honduras':'HND','costa rica':'CRI','mexico':'MEX'}.get(country.casefold(),clean(country)[:3].upper() or 'COF')
    region=str(d.get('region') or d.get('coffee') or 'Coffee'); region='Hueh' if 'huehuetenango' in region.lower() else clean(region)[:18]
    return f"{customer}_{code}_{region}_{float(d.get('drop_temp') or 0):g}C_{clean(str(d.get('roast_date') or '')[:10]).replace('-','')}.pdf"

def make_pdf(d, qty=1):

    out = BytesIO()

    c = canvas.Canvas(
        out,
        pagesize=(144, 216)
    )

    art = ImageReader(
        str(Path(__file__).with_name('label_artwork_v222.png' if d.get('artwork_version')==222 else ('label_artwork_v22.png' if d.get('artwork_version')==22 else 'label_artwork.png')))
    )

    def txt(
        value,
        x,
        y,
        size,
        width=128,
        font='Helvetica-Bold',
        white=False
    ):

        value = str(value)

        size = min(
            size,
            width / max(
                stringWidth(value, font, size),
                .01
            ) * size
        )

        c.setFillColorRGB(
            *((1, 1, 1) if white else (0, 0, 0))
        )

        c.setFont(font, size)
        c.drawCentredString(x, y, value)

    for _ in range(qty):

        c.drawImage(art, 0, 0, 144, 216)
        display=d.get('display_options') or {}
        if d.get('artwork_version')==222:
            def hide(key,x,y,w,h):
                if not display.get(key,True):
                    c.setFillColorRGB(1,1,1);c.rect(x,y,w,h,stroke=0,fill=1)
            hide('brand',0,188,144,28);hide('signature',0,149,144,39);hide('art',0,119,144,30);hide('roast',0,71,144,15)
            hide('date',9,22,62,26);hide('temp',73,22,62,26)
        def shown(key):return display.get(key,True)


        txt(
            ('100% SINGLE ORIGIN' if d['single_origin'] and shown('single_origin') else '')
            + (' • ' if d['single_origin'] and shown('single_origin') and d['grade'] and shown('grade') else '')
            + (d['grade'] if shown('grade') else ''),
            72, 112, 8
        )

        txt(
            ' – '.join(d[k] for k in ('country','region') if shown(k) and d[k]),
            72, 99, 9.28815
        )

        txt(
            d['process'] if shown('process') else '',
            72, 89, 8,
            font='Helvetica-BoldOblique'
        )

        txt(
            d['roast'].upper() + ' ROAST' if shown('roast') else '',
            72, 75.5, 10, 96,
            white=True
        )

        if d.get("artwork_version") == 222:
            txt("Tasting Notes:" if shown("notes") else "",72,65,7,font="Helvetica-BoldOblique")
            notes=str(d["notes"]) if shown("notes") else ""
            parts=notes.split(" • ")
            if len(parts)>1 and stringWidth(notes,"Helvetica-Bold",7.2)>128:
                split=min(range(1,len(parts)),key=lambda i:abs(len(" • ".join(parts[:i]))-len(" • ".join(parts[i:]))))
                txt(" • ".join(parts[:split]),72,56,7.2)
                txt(" • ".join(parts[split:]),72,48,7.2)
            else:
                txt(notes,72,55,7.2)
            txt(datetime.fromisoformat(str(d["roast_date"])).strftime("%m/%d/%y") if shown("date") else "",40,27,9,60)
            txt(f"{d['drop_temp']:g}°C" if shown("temp") else "",104,27,9,60)
            c.setFillColorRGB(0,0,0)
            if shown("contact"):
                c.roundRect(8,8,128,11,5,stroke=0,fill=1)
                txt("Orders & Reorders: (323) 384-4077",72,11,7.1,123,white=True)
            c.showPage()
            continue

        # Five-bean roast intensity indicator

        for i in range(5):

            c.saveState()
            c.translate(56 + i * 8, 67.8)
            c.rotate(-30)

            c.setStrokeColorRGB(0, 0, 0)
            c.setFillColorRGB(0, 0, 0)
            c.setLineWidth(.55)

            filled = i <= LEVELS.index(d['roast'])

            c.ellipse(
                -2.4, -3.2, 2.4, 3.2,
                stroke=1,
                fill=int(filled)
            )

            c.setStrokeColorRGB(
                *((1, 1, 1) if filled else (0, 0, 0))
            )

            path = c.beginPath()
            path.moveTo(0, -2.5)
            path.curveTo(-1.5, -1, 1.5, 1, 0, 2.5)

            c.drawPath(path)
            c.restoreState()

        txt(
            'Flavor Profile:',
            72, 58.5, 6.5,
            font='Helvetica-BoldOblique'
        )

        txt(d['notes'], 72, 52, 5.58)

        txt(
            datetime.fromisoformat(
                str(d['roast_date'])
            ).strftime('%m/%d/%y'),
            40, 27, 10, 60
        )

        txt(
            f"{d['drop_temp']:g}°C",
            104, 27, 10, 60
        )

        c.showPage()

    c.save()

    return out.getvalue()


# ============================================================
# ROASTERY APPLICATION
# ============================================================

def render(supabase, sales, page="labels"):

    st.header('Roastery')

    st.caption(
        'Refined NawatCORE artwork · 2 × 3 inch thermal labels'
    )

    catalog = dict(CATALOG)
    history = []

    catalog_ready = True
    history_ready = True

    # --------------------------------------------------------
    # LOAD COFFEE CATALOG
    # --------------------------------------------------------

    try:

        response = supabase.table(
            'coffee_catalog_v2'
        ).select('*').execute()

        for r in response.data or []:
            if isinstance(r['profile'], list): catalog[r['name']] = r['profile']

    except Exception as e:

        catalog_ready = False

        st.warning(
            'Unable to load custom coffee presets. '
            'Built-in presets remain available.'
        )

        st.error(f'Coffee catalog error: {e}')

    # --------------------------------------------------------
    # LOAD ROAST HISTORY
    # --------------------------------------------------------

    try:

        response = supabase.table(
            'roast_batches_v2'
        ).select('*').order(
            'created_at',
            desc=True
        ).limit(500).execute()

        history = response.data or []

    except Exception as e:

        history_ready = False

        st.error(
            f'Unable to load roast history: {e}'
        )

    # Display confirmed save message after refresh

    saved_message = st.session_state.pop(
        'ls_saved_message',
        None
    )

    if saved_message:
        st.toast(saved_message, icon="✅")

    # ========================================================
    # ROAST HISTORY TAB
    # ========================================================

    if page == "history":

        st.subheader('Saved Roast Profiles')

        if not history_ready:

            st.warning(
                'Roast history is currently unavailable.'
            )

        elif history:

            st.caption(
                f'{len(history)} saved roast records loaded'
            )

            for r in history:

                profile = r.get('profile', {})

                if not isinstance(profile, dict):
                    continue

                required_fields = {
                    'roast_date',
                    'country',
                    'region',
                    'roast',
                    'process',
                    'grade',
                    'single_origin',
                    'notes',
                    'drop_temp'
                }

                if not required_fields.issubset(profile):
                    continue

                label = (
                    f"{profile['roast_date']} · "
                    f"{profile.get('customer') or 'Unassigned'} · "
                    f"{profile['country']} "
                    f"{profile['region']} · "
                    f"{profile['roast']}"
                )

                with st.expander(label):

                    st.json(profile)

                    try:

                        st.download_button(
                            'Reprint PDF',
                            make_pdf(profile),
                            file_name=label_filename(profile),
                            mime='application/pdf',
                            key='reprint' + r['id']
                        )

                    except Exception as e:

                        st.error(
                            f'Unable to generate saved label: {e}'
                        )

                    if st.button(
                        'Repeat roast',
                        key='repeat' + r['id']
                    ):

                        st.session_state[
                            'repeat_roast'
                        ] = profile

                        st.rerun()

        else:

            st.info('No saved roasts yet.')

    # ========================================================
    # COFFEE CATALOG TAB
    # ========================================================

    if page == "catalog":

        st.subheader('Coffee Catalog')
        with st.expander('Legacy coffee links (existing records only)',expanded=False):
            ps=coffee_v22.products(supabase)
            if ps:
                product=st.selectbox('Inventory coffee',ps,format_func=lambda p:p['name'],key='catalog_link_product')
                options=['']+list(catalog)
                existing=product.get('coffee_catalog_key') or resolve(product,catalog) or ''
                target=st.selectbox('Catalog coffee',options,index=options.index(existing) if existing in options else 0,format_func=lambda x:x or 'Not linked',key='catalog_link_'+str(product['id']))
                if st.button('Save coffee link',disabled=not catalog_ready):
                    try:
                        supabase.table('inventory').update({'coffee_catalog_key':target or None}).eq('id',product['id']).execute()
                        st.session_state.pop('ls_order_marker',None)
                        st.toast('Coffee link saved');st.rerun()
                    except Exception as e: st.error(str(e))
            else: st.info('No coffee inventory products.')

        catalog_products=coffee_v22.products(supabase)
        st.dataframe(
            [
                {
                    'Coffee': k,
                    'Country': v[0],
                    'Region': v[1],
                    'Process': v[2],
                    'Grade': v[3],
                    'Collection': next(((p.get('attributes') or {}).get('collection','Artisan') for p in catalog_products if resolve(p,catalog)==k),'Unassigned')
                }
                for k, v in catalog.items()
            ],
            hide_index=True
        )

        st.caption(
            'Includes built-in coffee presets and '
            'custom presets saved to Supabase.'
        )

        from full_features import catalog_edit
        catalog_edit(supabase,catalog)
        with st.container():

            st.subheader('Register New Coffee')
            st.caption('Register once to create the catalog profile and linked sellable inventory product. Stock is roasted bags, not green coffee weight.')

            from full_features import importer, lots
            importer()
            name = st.text_input('Coffee name',key='catalog_name')
            collection = st.selectbox('Collection', ['Artisan','Reserve'])
            a,b,c = st.columns(3)
            price = a.number_input('Selling price per bag ($)',min_value=0.0,value=15.0,format='%.2f')
            cost = b.number_input('Cost per roasted bag ($)',min_value=0.0,value=7.0,format='%.2f')
            stock = c.number_input('Initial roasted bags',min_value=0,value=0)
            country = st.text_input('Country',key='catalog_country')
            region = st.text_input('Region / variety',key='catalog_region')
            process = st.text_input('Process',key='catalog_process')
            grade = st.text_input('Grade (optional)',key='catalog_grade')

            supplier=st.text_input('Original supplier tasting notes',key='catalog_supplier')
            if st.button('Suggest roast variations'):
                for i,level in enumerate(LEVELS):
                    st.session_state['catalog_note_'+str(i)]=(supplier.strip() or 'Supplier notes not provided')[:100]
                st.info('Supplier notes copied as starting points. Edit each roast level based on your tasting; roast-specific flavors are not verified.')
            notes=[st.text_input(x+' tasting notes',key='catalog_note_'+str(i)) for i,x in enumerate(LEVELS)]

            if st.button(
                'Register coffee',
                disabled=not catalog_ready
            ):

                if (
                    name.strip()
                    and country.strip()
                    and process.strip()
                ):

                    try:

                        if any(k.strip().casefold()==name.strip().casefold() for k in catalog):
                            raise ValueError('Coffee already exists in the catalog. Use the existing record.')
                        result = supabase.rpc('register_coffee_v2252', {
                            'p_name':name.strip(), 'p_profile':[country.strip(),region.strip(),process.strip(),grade.strip(),notes,supplier,st.session_state.get('supplier_source',{})],
                            'p_price':price,'p_cost':cost,'p_stock':stock,'p_collection':collection
                        }).execute()

                        if result.data:

                            st.session_state[
                                'ls_saved_message'
                            ] = (
                                'Coffee registered with linked inventory.'
                            )

                            st.rerun()

                        else:

                            st.error(
                                'Database did not confirm '
                                'the coffee preset save.'
                            )

                    except Exception as e:

                        st.error(
                            f'Unable to save coffee preset: {e}'
                        )

                else:

                    st.error(
                        'Name, country and process are required.'
                    )

    # ========================================================
    # LABEL STUDIO TAB
    # ========================================================

    if page == "catalog":
        from full_features import lots
        lots(supabase,catalog)
    if page in ("labels", "roast"):
        if page == "labels" and st.session_state.get("ls_mode") not in ("Pending Order", "Standalone", None):
            st.session_state["ls_mode"] = "Standalone"
        mode= "Standalone" if page == "roast" else st.segmented_control('Label mode',['Pending Order','Standalone'],default='Standalone',key='ls_mode') or 'Standalone'
        last=st.session_state.get('ls_last_order_id')
        if last:
            saved=next((o for o in coffee_v22.orders(supabase) if o['id']==last),None)
            if saved and coffee_v22.status(saved)=='Ready':
                with st.expander('Complete last prepared order',expanded=True): coffee_v22.completion(supabase,saved,'label')
            elif saved and saved['status']=='completed': st.success('Last prepared order completed.')
        if mode=='Standalone': st.session_state.pop('ls_order_marker',None)
        order=None; line_index=0; new_contact=None; new_lines=[]
        if mode=='Pending Order':
            pending=sorted([o for o in coffee_v22.orders(supabase) if o['status']=='pending' and coffee_v22.status(o)!='Ready'],key=lambda o:o.get('created_at') or '',reverse=True)
            if not pending:
                st.info('No coffee orders awaiting preparation.')
                if 'ls_last_prepared_pdf' in st.session_state:st.download_button('Reprint last prepared label',st.session_state['ls_last_prepared_pdf'],st.session_state.get('ls_last_prepared_filename','prepared_labels.pdf'))
                return
            ids=[o['id'] for o in pending]; lookup={o['id']:o for o in pending}
            if st.session_state.get('ls_order') not in ids: st.session_state['ls_order']=ids[0]
            oid=st.selectbox('Order',ids,format_func=lambda k:f"{coffee_v22.order_ref(lookup[k])} · {lookup[k].get('customer') or 'Anonymous'}",key='ls_order');order=lookup[oid]
            line_index=st.selectbox('Coffee line',[i for i in range(len(order['lines'])) if coffee_v22.remaining(order,i)>0],format_func=lambda i:order['lines'][i]['name'],key='ls_line_'+oid)
            line=order['lines'][line_index]; prepared_qty=st.number_input('Packages prepared',1,coffee_v22.remaining(order,line_index),1,key='ls_bags_'+oid+str(line_index)+'_'+str(coffee_v22.remaining(order,line_index)));st.caption('Requested: '+str(line.get('roast',''))+' · '+str(line.get('requested_temp') or 'roaster discretion'))
            marker=(oid,line_index)
            if st.session_state.get('ls_order_marker')!=marker:
                st.session_state.update(ls_order_marker=marker,ls_customer=order.get('customer') or '',ls_phone=order.get('phone') or '')
                st.session_state['ls_roast']=line.get('roast') if line.get('roast') in LEVELS else 'Medium'
                st.session_state['ls_roast_date']=date.today()
                product=next((p for p in coffee_v22.products(supabase) if p['id']==line['product_id']),{'name':line['name']})
                current=product['name']
                match=resolve(product,catalog)
                st.session_state['ls_coffee']=match or ''
                st.session_state['ls_drop_temp']=float(TEMPS[LEVELS.index(st.session_state.get('ls_roast','Medium'))])
                if match:
                    st.session_state['ls_coffee']=match
                    for k,v in zip(['country','region','process','grade'],catalog[match]):st.session_state['ls_'+k]=v
                    st.session_state['ls_notes']=catalog[match][4][LEVELS.index(st.session_state.get('ls_roast','Medium'))]
                if line.get('requested_temp') is not None:st.session_state['ls_drop_temp']=float(line['requested_temp'])
        elif mode=='Create Order':
            new_contact=coffee_v22.contact(supabase,'lsnew'); ps=coffee_v22.products(supabase)
            if not ps:st.info('Add a coffee inventory product first.');return
            product=st.selectbox('Coffee inventory product',ps,format_func=lambda p:p['name']);prepared_qty=st.number_input('12 oz bags prepared',1,value=1);price=st.number_input('Price per bag',0.,value=float(product.get('default_price') or 0));payment=st.selectbox('Payment method',['Zelle','Venmo','Cash','Other'],key='ls_pay');st.session_state.update(ls_customer=new_contact[0],ls_phone=new_contact[1])

        repeat = st.session_state.pop(
            'repeat_roast',
            None
        )

        if repeat:

            for k, v in repeat.items():

                if k == 'display_options':
                    for field, enabled in v.items():st.session_state['ls_display_'+field]=enabled
                elif k in ('coffee','customer','phone','country','region','process','grade','single_origin','roast','notes','drop_temp','charge_temp','batch_g','first_crack','duration','feedback'):
                    st.session_state['ls_' + k] = v

            st.session_state['ls_customer_pick']=repeat.get('customer','')
            st.session_state.pop('last_roast_saved',None)
            st.session_state[
                'ls_roast_date'
            ] = date.today()

        # ----------------------------------------------------
        # PRESET CALLBACKS
        # ----------------------------------------------------

        def roast_change():

            i = LEVELS.index(
                st.session_state.get(
                    'ls_roast',
                    'Medium'
                )
            )

            st.session_state['ls_notes'] = catalog[
                st.session_state['ls_coffee']
            ][4][i]

            st.session_state[
                'ls_drop_temp'
            ] = float(TEMPS[i])

        def preset():

            v = catalog[
                st.session_state['ls_coffee']
            ]

            for k, x in zip(
                ['country', 'region', 'process', 'grade'],
                v
            ):

                st.session_state['ls_' + k] = x

            roast_change()

        if mode=='Pending Order':
            product=next((p for p in coffee_v22.products(supabase) if p['id']==line['product_id']),{'name':line['name']})
            current=product['name']
            match=resolve(product,catalog)
            if not match:
                st.warning('No matching catalog preset for '+current+'. Link the inventory product in Catalog before preparing a label. Direct sale completion remains available.')
                return
            st.session_state['ls_coffee']=match
        if 'ls_coffee' not in st.session_state:

            st.session_state['ls_coffee'] = next(
                iter(catalog)
            )

            preset()

        if st.session_state['ls_coffee'] not in catalog:

            st.session_state['ls_coffee'] = next(
                iter(catalog)
            )

            preset()

        left, right = st.columns([3, 2])
        display_panel=st.container()

        # ----------------------------------------------------
        # LABEL CONFIGURATION
        # ----------------------------------------------------

        with left:

            coffee = st.selectbox(
                'Coffee preset',
                list(catalog),
                key='ls_coffee',
                on_change=preset, disabled=mode=='Pending Order'
            )

            customers = (
                sorted(
                    set(
                        sales['customer_name']
                        .dropna()
                        .astype(str)
                        .str.strip()
                    ) - {''}
                )
                if 'customer_name' in sales
                else []
            )

            if mode != 'Pending Order': st.selectbox(
                'Existing customer (optional)',
                [''] + customers,
                key='ls_customer_pick',
                disabled=mode=='Pending Order',
                on_change=lambda: st.session_state.update(ls_customer=st.session_state['ls_customer_pick'],ls_phone=next((str(r.get('customer_phone') or '') for r in reversed(sales.to_dict('records')) if r.get('customer_name')==st.session_state['ls_customer_pick'] and r.get('customer_phone') and str(r.get('customer_phone'))!='nan'),''))
            )

            with st.expander('Customer details'):
                customer = st.text_input(
                    'Customer name',
                    key='ls_customer', disabled=mode=='Pending Order'
                )
    
                phone = st.text_input(
                    'Customer phone (optional)',
                    key='ls_phone', disabled=mode=='Pending Order'
                )
    
            with st.expander('Customize coffee details'):
                country = st.text_input(
                    'Country',
                    key='ls_country', disabled=mode=='Pending Order'
                )
    
                region = st.text_input(
                    'Region / variety',
                    key='ls_region', disabled=mode=='Pending Order'
                )
    
                process = st.text_input(
                    'Process',
                    key='ls_process', disabled=mode=='Pending Order'
                )
    
                grade = st.text_input(
                    'Grade',
                    key='ls_grade', disabled=mode=='Pending Order'
                )
    
                single_origin = st.checkbox(
                    '100% single origin',
                    value=True,
                    key='ls_single_origin'
                )
    
            roast = st.selectbox(
                'Roast level',
                LEVELS,
                index=2,
                key='ls_roast',
                on_change=roast_change, disabled=mode=='Pending Order'
            )

            with st.expander('Customize tasting notes'):
                notes = st.text_area(
                    'Tasting notes (editable suggestions)',
                    key='ls_notes',
                    max_chars=100
                )
    
            if coffee.endswith('Apaneca Pacas'):

                st.caption(
                    'Confirm the processing method '
                    'before printing.'
                )

            roast_date = st.date_input(
                'Roast date',
                key='ls_roast_date'
            )

            drop_temp = st.number_input(
                'Actual drop temperature °C',
                min_value=0.,
                max_value=300.,
                key='ls_drop_temp'
            )

            qty = st.number_input(
                'Number of labels',
                1, 100, 1
            )

            with st.expander(
                'Optional roast measurements'
            ):

                charge_temp = st.number_input(
                    'Charge °C',
                    0., 300., 196.,
                    key='ls_charge_temp'
                )

                batch_g = st.number_input(
                    'Green batch weight (g)',
                    0., 10000., 400.,
                    key='ls_batch_g'
                )

                first_crack = st.text_input(
                    'First crack time / temperature',
                    key='ls_first_crack'
                )

                duration = st.text_input(
                    'Total roast time',
                    key='ls_duration'
                )

                feedback = st.text_area(
                    'Roast notes / customer feedback',
                    key='ls_feedback'
                )

        # ----------------------------------------------------
        # BUILD ROAST PROFILE
        # ----------------------------------------------------

        with display_panel:
            with st.expander('Label Display Options'):
                display_options={k:st.checkbox(label,value=True,key='ls_display_'+k) for k,label in DISPLAY_FIELDS.items()}
        d = dict(
            display_options=display_options,
            artwork_version=222,
            label_qty=int(qty),
            coffee=coffee,
            customer=customer,
            phone=phone,
            country=country,
            region=region,
            process=process,
            grade=grade,
            single_origin=single_origin,
            roast=roast,
            notes=notes,
            roast_date=str(roast_date),
            drop_temp=drop_temp,
            charge_temp=charge_temp,
            batch_g=batch_g,
            first_crack=first_crack,
            duration=duration,
            feedback=feedback
        )

        # ----------------------------------------------------
        # LABEL PREVIEW AND PRINTING
        # ----------------------------------------------------

        with right:

            pdf = make_pdf(d)

            doc = fitz.open(
                stream=pdf,
                filetype='pdf'
            )

            st.image(
                doc[0].get_pixmap(
                    matrix=fitz.Matrix(3, 3)
                ).tobytes('png'),
                width=288
            )

            doc.close()

            st.download_button(
                'Download print-ready PDF',
                make_pdf(d, int(qty)),
                file_name=label_filename(d),
                mime='application/pdf',
                type='primary'
            )

            st.caption(
                'FlashLabel Pro → PDF Print → '
                '2 × 3 in → 1:1. '
                'Printing does not record a sale.'
            )

            st.divider()

            # ------------------------------------------------
            # SAVE ROAST HISTORY TO SUPABASE
            # ------------------------------------------------

            if mode=='Pending Order':
                methods=['Pickup','Delivery','Shipping']
                previous=order['coffee_meta'].get('fulfillment','Pickup')
                fulfillment=st.radio('Fulfillment method',methods,index=methods.index(previous) if previous in methods else 0,horizontal=True,key='fulfill_'+order['id'])
                d['fulfillment']=fulfillment
                d['package_oz']=line.get('package_oz',12)
                if order['coffee_meta'].get('bulk_v2255'):
                    d['green_consumed_g']=st.number_input('Green coffee consumed (g)',1,value=int(line.get('green_g',401))*prepared_qty,key='green_used_'+oid+str(line_index)+str(prepared_qty))
                d['order_id']=order['id']; d['order_line']=line_index; d['prepared_qty']=prepared_qty
            signature=json.dumps([mode,order['id'] if order else None,line_index,d,prepared_qty if mode!='Standalone' else 0,price if mode=='Create Order' else None],sort_keys=True)
            if mode!='Standalone' and st.button('Confirm preparation & save order',type='primary',disabled=st.session_state.get('ls_saved_signature')==signature):
                try:
                    token=st.session_state.setdefault('ls_prepare_token',str(uuid4()))
                    if mode=='Create Order':
                        new_lines=[dict(product_id=product['id'],name=product['name'],quantity=prepared_qty,price=price,roast=roast)]
                        oid=st.session_state.setdefault('ls_create_token',str(uuid4()))
                        supabase.rpc('coffee_create_prepared_v22',dict(p_id=oid,p_lines=new_lines,p_customer=new_contact[0],p_phone=new_contact[1],p_address=new_contact[2],p_payment=payment,p_batch=token,p_qty=prepared_qty,p_profile=d)).execute()
                    else:
                        oid=order['id']
                        supabase.rpc('coffee_prepare_bulk_v2255',dict(p_order=oid,p_line=line_index,p_batch=token,p_qty=prepared_qty,p_profile=d,p_fulfillment=fulfillment)).execute()
                    st.session_state['ls_last_order_id']=oid
                    st.session_state['ls_saved_signature']=signature
                    st.session_state['ls_last_prepared_pdf']=make_pdf(d,int(qty))
                    st.session_state['ls_last_prepared_filename']=label_filename(d)
                    st.session_state.pop('ls_prepare_token',None);st.session_state.pop('ls_create_token',None)
                    st.session_state['ls_saved_message']='Preparation saved. Reprint or finalize the order. No sale recorded.'
                    st.rerun()
                except Exception as e:st.error(str(e))
            if 'ls_last_prepared_pdf' in st.session_state:
                st.download_button('Reprint last prepared label',st.session_state['ls_last_prepared_pdf'],st.session_state.get('ls_last_prepared_filename','prepared_labels.pdf'),key='last_prepared')
            if st.button(
                'Save roast history',
                disabled=not history_ready or mode!='Standalone',
                use_container_width=True
            ):

                fingerprint = json.dumps(
                    d,
                    sort_keys=True
                )

                if st.session_state.get(
                    'last_roast_saved'
                ) == fingerprint:

                    st.warning(
                        'This exact roast was already '
                        'saved in this session.'
                    )

                else:

                    try:

                        record_id = str(uuid4())

                        result = supabase.table(
                            'roast_batches_v2'
                        ).insert({
                            'id': record_id,
                            'profile': d
                        }).execute()

                        if not result.data:

                            st.error(
                                'Supabase did not confirm '
                                'the roast save.'
                            )

                        else:

                            # Verify the saved record exists

                            verification = supabase.table(
                                'roast_batches_v2'
                            ).select(
                                'id'
                            ).eq(
                                'id',
                                record_id
                            ).execute()

                            if verification.data:

                                st.session_state[
                                    'last_roast_saved'
                                ] = fingerprint

                                st.session_state[
                                    'ls_saved_message'
                                ] = (
                                    'Roast successfully saved '
                                    'and verified in Supabase. '
                                    'No inventory or sales changed.'
                                )

                                st.rerun()

                            else:

                                st.warning(
                                    'Insert returned a record, '
                                    'but verification failed. '
                                    'Check Supabase before retrying.'
                                )

                    except Exception as e:

                        st.error(
                            f'Unable to save or verify roast: {e}'
                        )