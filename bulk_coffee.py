import math
import streamlit as st

OZ_G = 28.349523125

def package_fields(p, key):
    size=st.radio('Package size',['12 oz','1 lb','3 lb','5 lb','Custom'],horizontal=True,key=key+'size')
    oz={'12 oz':12,'1 lb':16,'3 lb':48,'5 lb':80}.get(size)
    if oz is None:
        unit=st.radio('Custom unit',['oz','lb'],horizontal=True,key=key+'unit')
        oz=st.number_input('Weight per package',0.01,1000.,1.,key=key+'weight')*(16 if unit=='lb' else 1)
    q=st.number_input('Packages',1,value=1,key=key+'q')
    default=float(p.get('default_price') or 0)*oz/12
    default={'3 lb':50.,'5 lb':85.}.get(size,default)
    price=st.number_input('Price per package ($)',0.,value=round(default,2),key=key+'price'+str(oz))
    loss=st.number_input('Roast weight loss (%)',0.,40.,15.,key=key+'loss')
    grams=math.ceil(oz*OZ_G/(1-loss/100))
    cost=round(float(p.get('landed_cost') or 0)*oz/12,4)
    st.caption(f'{q*oz:g} oz roasted · estimated {q*grams:,} g green · {math.ceil(q*grams/400)} batches · estimated cost ${q*cost:.2f}')
    return dict(product_id=p['id'],name=p['name'],quantity=q,price=price,package_oz=oz,green_g=grams,loss_pct=loss)
