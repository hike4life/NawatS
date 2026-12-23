from compact_ui import metrics
import io
from executive import trend, COLORS, notify
import plotly.express as px
from rc1_ui import checkout, dashboard, sale_actions, archived, classify
from uuid import uuid4
import pandas as pd
import streamlit as st
from upgrade import rows, rpc

def inventory(db):
    st.header('Merchandise Inventory')
    products=[classify(p) for p in rows(db,'inventory') if str(p.get('category') or '').strip().lower() not in ('coffee','coffee beans','roasted coffee','roasted coffee beans')]; df=pd.DataFrame(products)
    metrics([('Products',len(products)),('Units',sum(p.get('stock') or 0 for p in products)),('Capital',f"${sum((p.get('stock') or 0)*(p.get('landed_cost') or 0) for p in products):,.2f}"),('Retail value',f"${sum((p.get('stock') or 0)*(p.get('default_price') or 0) for p in products):,.2f}")])
    if df.empty: df=pd.DataFrame(columns=['name','sku','category','stock','landed_cost','default_price','machine','color','style'])
    q=st.text_input('Search inventory',placeholder='Name, SKU, machine…')
    with st.expander("Inventory filters", expanded=False):
        for field,col in zip(['category','machine','color','style'],st.columns(4)):
            opts=sorted({str(p.get(field) or 'Unclassified') for p in products}); v=col.selectbox(field.title(),['All']+opts,key='inv_'+field)
            if v!='All': df=df[df[field].fillna('Unclassified').replace('','Unclassified')==v]
    if not df.empty:
        df=df[df.astype(str).apply(lambda x:x.str.contains(q,case=False,regex=False)).any(axis=1)]
        st.dataframe(df[['name','sku','category','stock','landed_cost','default_price','machine','color','style']].rename(columns={'name':'Product','sku':'SKU','category':'Category','stock':'Stock','landed_cost':'Unit Cost','default_price':'Retail Price','machine':'Machine','color':'Color','style':'Style'}),hide_index=True,use_container_width=True,column_config={'Unit Cost':st.column_config.NumberColumn(format='$%.2f'),'Retail Price':st.column_config.NumberColumn(format='$%.2f')})
    else: st.info('No matching products.')
    mode=st.radio('Inventory actions',['Browse','Add product','Edit product'],horizontal=True)
    if mode=='Browse':return
    p={} if mode=='Add product' else st.selectbox('Product to edit',[None]+products,format_func=lambda x:x['name'] if x else 'Choose product')
    if p is None:return
    with st.form('inventory_edit_'+str(p.get('id','new'))):
        a,b=st.columns(2); name=a.text_input('Name',p.get('name') or ''); sku=b.text_input('SKU',p.get('sku') or ''); category=a.text_input('Category',p.get('category') or ''); machine=b.text_input('Machine / compatibility',p.get('machine') or ''); color=a.text_input('Color',p.get('color') or ''); styles=['','A – Curved','B – Straight']; style=b.selectbox('Style',styles,index=styles.index(p.get('style')) if p.get('style') in styles else 0); price=a.number_input('Retail price',0.,value=float(p.get('default_price') or 0)); cost=b.number_input('Landed cost',0.,value=float(p.get('landed_cost') or 0),disabled=bool(p)); stock=a.number_input('Initial stock',0,value=int(p.get('stock') or 0),disabled=bool(p)); diameter=b.text_input('Diameter / size',str((p.get('attributes') or {}).get('diameter','')))
        if st.form_submit_button('Save product',type='primary'):
            if not name.strip() or (color.lower()=='white' and style==styles[2]):st.error('Check name and style. White portafilters are curved only.');return
            data=dict(name=name.strip(),sku=sku,category=category,machine=machine,color=color,style=style,default_price=price,attributes={**(p.get('attributes') or {}),'diameter':diameter})
            try:
                if p:db.table('inventory').update(data).eq('id',p['id']).execute()
                else:db.table('inventory').insert({**data,'stock':stock,'landed_cost':cost}).execute()
                notify("Product saved.")
            except Exception as e:st.error(str(e))

def orders(db):
    st.header('Orders'); status=st.radio('Status',['All','Pending','Completed','Canceled'],horizontal=True)
    for o in sorted(rows(db,'orders_v21'),key=lambda x:x['created_at'],reverse=True):
        if status!='All' and o['status']!=status.lower():continue
        with st.expander(f"{o['created_at'][:10]} · {o['customer'] or 'Anonymous'} · {o['status'].title()} · {o['id'][:8]}"):
            st.dataframe(o['lines'],hide_index=True);st.write(o['channel'],o['payment'])
            if o['status']=='pending':
                a,b=st.columns(2)
                if a.button('Complete',key='complete'+o['id']):rpc(db,'finish_order_v21',{'p_id':o['id'],'p_cancel':False})
                if b.button('Cancel and restore stock',key='cancel'+o['id']):rpc(db,'finish_order_v21',{'p_id':o['id'],'p_cancel':True})

def ledger(db, analytics=False):
    st.header('Sales Analytics' if analytics else 'Sales Ledger'); sales=rows(db,'sales'); products={p['id']:p for p in rows(db,'inventory')}
    if not sales:st.info('No completed sales yet.');archived(db);return
    df=pd.DataFrame(sales);df['Product']=df.product_id.map(lambda x:products.get(x,{}).get('name',str(x)));df['Category']=df.product_id.map(lambda x:products.get(x,{}).get('category') or 'Unclassified');df['Date']=pd.to_datetime(df.sale_date,errors='coerce');df['Order']=df.apply(lambda r:str(r.get('order_id')) if pd.notna(r.get('order_id')) else 'Legacy-'+str(r.id),axis=1)
    all_df=df.copy(); q=st.text_input('Search transactions');df=df[df.astype(str).apply(lambda x:x.str.contains(q,case=False,regex=False)).any(axis=1)]
    with st.expander('Transaction filters'):
        a,b,c=st.columns(3)
        for field,col in [('Category',a),('sale_type',b),('payment_method',c)]:
            v=col.selectbox({'sale_type':'Channel','payment_method':'Payment'}.get(field,field),['All']+sorted(df[field].dropna().astype(str).unique()),key='ledger_'+field)
            if v!='All':df=df[df[field]==v]
        period=st.selectbox('Reporting period',['All Time','Today','Yesterday','This Week','Last Week','Last 7 Days','This Month','Last Month','Last 30 Days','Last 90 Days','This Quarter','This Year','Last Year','Custom Date Range']); today=pd.Timestamp.now().normalize(); week=today-pd.Timedelta(days=today.weekday()); month=today.replace(day=1); year=today.replace(month=1,day=1); quarter=today.replace(month=((today.month-1)//3)*3+1,day=1); day=pd.Timedelta(days=1)
        ranges={'Today':(today,today+day),'Yesterday':(today-day,today),'This Week':(week,today+day),'Last Week':(week-7*day,week),'Last 7 Days':(today-6*day,today+day),'This Month':(month,today+day),'Last Month':(month-pd.DateOffset(months=1),month),'Last 30 Days':(today-29*day,today+day),'Last 90 Days':(today-89*day,today+day),'This Quarter':(quarter,today+day),'This Year':(year,today+day),'Last Year':(year-pd.DateOffset(years=1),year)}
        if period in ranges:
            start,end=ranges[period];df=df[(df.Date>=start)&(df.Date<end)]
        elif period=='Custom Date Range':
            dates=st.date_input('Date range',(today.date(),today.date()))
            if len(dates)==2:df=df[(df.Date>=pd.Timestamp(dates[0]))&(df.Date<pd.Timestamp(dates[1])+day)]
    for field in ['gross_total','net_profit','quantity','landed_cost_total','shipping_cost','fees']:
        df[field]=pd.to_numeric(df[field],errors='coerce').fillna(0) if field in df else 0
    gross=df.gross_total.sum(); profit=df.net_profit.sum(); count=df.Order.nunique()
    metrics([('Revenue',f'${gross:,.2f}'),('Profit',f'${profit:,.2f}'),('Margin',f'{profit/gross:.1%}' if gross else '—'),('Transactions',count),('Units',int(df.quantity.sum())),('Avg order',f'${gross/count:,.2f}' if count else '—')])
    if analytics:
        if not df.empty:
            trend(df,'ledger');a,b=st.columns(2);a.plotly_chart(px.bar(df.groupby('Category',as_index=False).net_profit.sum(),x='Category',y='net_profit',color='Category',color_discrete_sequence=COLORS),use_container_width=True);b.plotly_chart(px.pie(df,names='sale_type',values='gross_total',hole=.55,color_discrete_sequence=COLORS),use_container_width=True);st.write('Product cost, shipping, fees');st.dataframe(df[['landed_cost_total','shipping_cost','fees']].sum().to_frame('USD'))
        return
    df=df.sort_values(['Date','id'],ascending=False)
    with st.expander('Export transactions'):
        export_scope=st.selectbox('Export scope',['Filtered transactions','All completed transactions'])
        export_df=df if export_scope=='Filtered transactions' else all_df
        a,b=st.columns(2);a.download_button('Export CSV',export_df.to_csv(index=False),'sales.csv')
        buf=io.BytesIO();export_df.to_excel(buf,index=False);b.download_button('Export Excel',buf.getvalue(),'sales.xlsx')
    a,b,c=st.columns([2,1,1]);mode=a.radio('View',['Transactions','Table'],horizontal=True)
    size=b.selectbox('Orders per page',[25,15,50,100]);ids=df.Order.unique()
    page=c.number_input('Page',1,max(1,(len(ids)+size-1)//size),1)
    shown=df[df.Order.isin(ids[(page-1)*size:page*size])]
    st.caption(f'{count} orders · {len(df)} line items')
    money=lambda x:f'${x:,.2f}'
    def clean(v, fallback='—'):
        return str(v) if pd.notna(v) and str(v).strip() else fallback
    def safe(v):
        import re
        return re.sub(r'([\\`*_{}\[\]()#+.!$<>|~])',r'\\\1',str(v)).replace('\n',' ')
    detail_cols={'Product':'Product','quantity':'Qty','gross_total':'Sale','landed_cost_total':'Cost','shipping_cost':'Shipping','fees':'Fees','net_profit':'Profit'}
    def detail_table(g):
        t=g[list(detail_cols)].rename(columns=detail_cols).copy()
        for col in ['Sale','Cost','Shipping','Fees','Profit']:t[col]=t[col].map(money)
        st.dataframe(t,hide_index=True,use_container_width=True)
    if mode=='Table':
        t=shown[['Date','Product','quantity','gross_total','net_profit','sale_type','customer_name']].rename(columns={'quantity':'Qty','gross_total':'Sale','net_profit':'Profit','sale_type':'Channel','customer_name':'Customer'}).copy()
        for col in ['Sale','Profit']:t[col]=t[col].map(money)
        st.dataframe(t,hide_index=True,use_container_width=True);archived(db);return
    order_lookup={str(o['id']):o for o in rows(db,'orders_v21')}
    originals={}
    for r in sales:
        key=str(r.get('order_id')) if r.get('order_id') else 'Legacy-'+str(r['id'])
        originals.setdefault(key,[]).append(r)
    for oid,g in shown.groupby('Order',sort=False):
        first=g.iloc[0];original=sorted(originals[oid],key=lambda r:r['id'])
        customer=clean(first.get('customer_name'),'Anonymous');product=clean(first.Product)
        if len(g)>1:product+=f' +{len(g)-1} lines'
        partial=len(g)!=len(original)
        profit_color='green' if g.net_profit.sum()>=0 else 'red'
        title=f"{safe(str(first.sale_date)[:10])} · **{safe(customer)}** · {safe(product)} · {safe(money(g.gross_total.sum()))} · :{profit_color}[Profit {safe(money(g.net_profit.sum()))}]"
        if partial:title+=' · Filtered'
        with st.expander(title,expanded=False):
            if partial:st.caption('Summary shows matching lines only. Editing or cancellation affects the entire transaction.')
            detail_table(g)
            st.write('Payment:',clean(first.get('payment_method')),'· Channel:',clean(first.get('sale_type')))
            notes=list(dict.fromkeys(str(r.get('notes') or '').strip() for r in original if str(r.get('notes') or '').strip()))
            if notes:
                st.markdown('**Sale notes**')
                for note in notes:st.write(note)
            order=order_lookup.get(oid,{})
            bundle_names=sorted({l['bundle_name'] for l in order.get('lines',[]) if l.get('bundle_name')})
            if bundle_names:st.caption('Bundle: '+', '.join(bundle_names))
            st.caption('Transaction ID: '+oid)
            sale_actions(db,oid,original,products,compact=True)
    archived(db)
