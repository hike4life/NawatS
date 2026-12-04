import html
import streamlit as st
def metrics(items):
    cells=[]
    for label,value in items:
        color=('#15803D' if not str(value).startswith(('-', '$-')) else '#DC2626') if any(x in label.lower() for x in ('profit','margin')) and str(value)!='—' else '#132238'
        cells.append(f'<div style="background:#F5F5F5;border:1px solid #E2E8F0;border-radius:8px;padding:6px;min-width:0"><div style="font-size:11px;color:#475569">{html.escape(str(label))}</div><div style="font-size:clamp(13px,3.6vw,28px);font-weight:650;color:{color};overflow-wrap:anywhere">{html.escape(str(value))}</div></div>')
    st.markdown('<style>.nc-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:5px}@media(max-width:768px){.nc-kpis{grid-template-columns:repeat(3,minmax(0,1fr))}.nc-kpis-4{grid-template-columns:repeat(2,minmax(0,1fr))}}</style><div class="nc-kpis nc-kpis-'+str(len(items))+'">'+''.join(cells)+'</div>',unsafe_allow_html=True)
