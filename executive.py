from compact_ui import metrics
import streamlit as st
import pandas as pd
import plotly.express as px
from upgrade import rows
COLORS=['#2563EB','#059669','#D97706','#64748B','#7C3AED','#0891B2']
def notify(message):
    st.session_state['_executive_notice']=message
    st.rerun()
def show_notice():
    msg=st.session_state.pop('_executive_notice',None)
    if msg: st.toast(msg,icon='✅')
def trend(df,key):
    interval=st.selectbox('Chart interval',['Daily','Weekly','Monthly','Yearly'],index=2,key=key+'interval')
    d=df.copy(); dates=pd.to_datetime(d.sale_date.astype(str).str[:10],errors='coerce'); d['Period']=dates.dt.to_period({'Daily':'D','Weekly':'W-SUN','Monthly':'M','Yearly':'Y'}[interval]).dt.start_time
    d=d.groupby('Period',as_index=False)[['gross_total','net_profit']].sum().rename(columns={'gross_total':'Revenue','net_profit':'Profit'})
    fig=px.bar(d,x='Period',y=['Revenue','Profit'],barmode='group',color_discrete_sequence=COLORS,labels={'value':'USD','variable':''},title='Revenue & profit');fig.update_yaxes(tickprefix='$');fig.update_xaxes(tickformat='%Y' if interval=='Yearly' else '%b %Y' if interval=='Monthly' else '%b %d, %Y');st.plotly_chart(fig.update_layout(height=250,margin=dict(l=5,r=5,t=35,b=5)),use_container_width=True,config={"displayModeBar":False})
def history(db):
    from rc1_ui import classify
    st.header('Customer purchase history')
    products={p['id']:classify(p) for p in rows(db,'inventory')}; raw=rows(db,'sales'); profiles=rows(db,'customers_v21')
    if not raw: st.info('No completed purchases yet.');return
    d=pd.DataFrame(raw)
    for f in ['customer_name','customer_phone','customer_address','sale_type','payment_method','notes']:
        d[f]=d.get(f,pd.Series('',index=d.index)).fillna('').astype(str)
    d['Customer']=d.customer_name.str.strip().replace('','Anonymous'); d['Identity']=d.Customer.str.casefold()+' | '+d.customer_phone.str.replace(r'\D','',regex=True)
    for f in ['name','sku','category','machine','color','style']:
        d['Product' if f=='name' else f.title()]=d.product_id.map(lambda x:products.get(x,{}).get(f) or (str(x) if f=='name' else 'Unclassified'))
    d['Date']=pd.to_datetime(d.sale_date.astype(str).str[:10],errors='coerce');d['Transaction']=d.apply(lambda r:str(r.get('order_id')) if pd.notna(r.get('order_id')) else 'Legacy-'+str(r.id),axis=1)
    for f in ['quantity','gross_total','net_profit']:d[f]=pd.to_numeric(d[f],errors='coerce').fillna(0)
    labels={k:f"{g.Customer.iloc[0]} · {g.customer_phone.iloc[0] or 'No phone'}" for k,g in d.groupby('Identity')}; selected=st.multiselect('Customer (all time by default)',sorted(labels,key=lambda k:labels[k].lower()),format_func=labels.get,help='Select multiple matching identities to view historical spelling or phone variants together.')
    if selected:d=d[d.Identity.isin(selected)]
    q=st.text_input('Search purchase history',placeholder='Customer, phone, product, SKU, date, quantity…');d=d[d.astype(str).apply(lambda s:s.str.contains(q,case=False,regex=False)).any(axis=1)]
    with st.expander('Advanced filters'):
        a,b=st.columns(2)
        for i,f in enumerate(['Product','Category','Machine','Color','Style','sale_type','payment_method']):
            opts=sorted(d[f].unique());v=(a if i%2==0 else b).multiselect({'sale_type':'Channel','payment_method':'Payment'}.get(f,f),opts,key='hist_'+f)
            if v:d=d[d[f].isin(v)]
        typ=st.selectbox('Customer type',['All','General buyer','Roastery customer']);
        if typ!='All':
            field='general' if typ=='General buyer' else 'roastery'; keys={(str(p.get('name') or '').strip().casefold(),''.join(c for c in str(p.get('phone') or '') if c.isdigit())) for p in profiles if p.get(field)};d=d[d.Identity.isin({n+' | '+ph for n,ph in keys})]
        start=a.date_input('From',value=None);end=b.date_input('To',value=None)
        if start:d=d[d.Date>=pd.Timestamp(start)]
        if end:d=d[d.Date<=pd.Timestamp(end)]
        qty=a.number_input('Minimum units',min_value=0,value=0); val=b.number_input('Minimum line value ($)',min_value=0.,value=0.);d=d[(d.quantity>=qty)&(d.gross_total>=val)]
    metrics([('Customers',d.Identity.nunique()),('Units',int(d.quantity.sum())),('Spending',f'${d.gross_total.sum():,.2f}'),('Profit',f'${d.net_profit.sum():,.2f}')])
    if d.empty:st.info('No matching purchases.');return
    with st.expander('Customer analytics',expanded=bool(selected)):
        n=d.Transaction.nunique();a,b,c=st.columns(3);a.metric('Transactions',n);b.metric('Average order',f'${d.gross_total.sum()/n:,.2f}');c.metric('Last purchase',str(d.Date.max())[:10]);st.caption('First matching purchase: '+str(d.Date.min())[:10]);st.plotly_chart(px.bar(d.groupby('Product',as_index=False).quantity.sum().sort_values('quantity'),x='quantity',y='Product',orientation='h',title='Favorite products',color_discrete_sequence=COLORS),use_container_width=True)
        if len(selected)==1:
            dates=d.groupby('Transaction').Date.min().dropna().sort_values(); gaps=dates.diff().dropna().dt.days;st.caption(f'Average days between purchases: {gaps.mean():.1f}' if len(gaps) else 'Not enough purchases to estimate frequency.')
    d=d.sort_values(['Date','id'],ascending=False);st.download_button('Export matching history',d.to_csv(index=False),'customer_history.csv');size=st.selectbox('Rows per page',[25,50,100]);page=st.number_input('Page',1,max(1,(len(d)+size-1)//size));st.dataframe(d.assign(Date=d.Date.dt.strftime('%Y-%m-%d')).iloc[(page-1)*size:page*size][['Date','Customer','Product','quantity','gross_total','net_profit','sale_type','payment_method','customer_phone','customer_address']].rename(columns={'quantity':'Units','gross_total':'Revenue','net_profit':'Profit','sale_type':'Channel','payment_method':'Payment','customer_phone':'Phone','customer_address':'Address'}),hide_index=True,use_container_width=True,column_config={'Revenue':st.column_config.NumberColumn(format='$%.2f'),'Profit':st.column_config.NumberColumn(format='$%.2f')})
