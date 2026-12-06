import cafeteros
import coffee_v22
from datetime import datetime, timedelta
import io
import os
import urllib.parse
import pandas as pd
import streamlit as st
import plotly.express as px
import purchasing
import upgrade
import redesign
import executive
import backup_restore
from label_studio import render as render_roastery
import streamlit_authenticator as stauth
from supabase import create_client, Client

# --- LOGO FILE PATH CHECK ---
LOGO_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sidebar_logo.png")
has_logo = os.path.exists(LOGO_FILE)

# --- STREAMLIT PAGE CONFIG ---
st.set_page_config(
    page_title="NawatCore - Inventory & Sales Hub",
    layout="wide",
    initial_sidebar_state="collapsed",
    page_icon=LOGO_FILE if has_logo else "🏢",
)

# --- MOBILE ADAPTABILITY & DARK MODE CSS INJECTION ---
st.markdown("""
<style>
[data-testid="stSidebar"] {background:#142338;}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"], [data-testid="stSidebar"] label, [data-testid="stSidebar"] p {color:#E2E8F0;}
[data-testid="stSidebar"] button p {color:#142338;}
.block-container {padding-top: 2rem !important;}
[data-testid="stMetric"] {background:white;border:1px solid #E2E8F0;border-radius:12px;padding:14px;}
[data-testid="stMetric"]:has([data-testid="stMetricLabel"] p) {box-shadow:0 2px 5px #14233808;}
[data-testid="stMetricValue"] {font-weight:650;}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius:12px;}

    @media (max-width: 768px) {
        .main .block-container {
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
            padding-top: 1rem !important;
            padding-bottom: 2rem !important;
        }
        .stButton > button, div[data-baseweb="select"] {
            width: 100% !important;
        }
        div.block-container {padding-top: 2rem !important;}
[data-testid="stMetric"] {
            background-color: rgba(128, 128, 128, 0.08) !important;
            border: 1px solid rgba(128, 128, 128, 0.2) !important;
            padding: 12px 14px !important;
            border-radius: 8px !important;
            margin-bottom: 8px !important;
        }
        button[data-baseweb="tab"] {
            font-size: 0.8em !important;
            padding: 6px 6px !important;
        }
    }

 .st-key-nav_primary {background:#FFFFFF;border-radius:12px;padding:8px;}
.st-key-nav_secondary {background:#FFFFFF;padding:4px 12px 8px;}
.st-key-nav_primary button {min-height:72px;border:0;border-radius:8px;background:#132238;color:white;}
.st-key-nav_primary button[kind="primary"] {background:#1D4ED8;color:white;}
.st-key-nav_primary button[kind="secondary"] {color:white;background:#132238;}
.st-key-nav_secondary button {min-height:50px;border:0;border-radius:8px;font-size:0.85rem;background:#D1D5DB;color:#132238;}
.st-key-nav_secondary button[kind="primary"] {background:#60A5FA;color:#132238;}
.st-key-nav_secondary button[kind="secondary"] {background:#D1D5DB;color:#132238;}
.st-key-nav_primary [data-testid="stHorizontalBlock"], .st-key-nav_secondary [data-testid="stHorizontalBlock"] {flex-wrap:nowrap!important;gap:4px!important;}
.st-key-nav_primary [data-testid="stColumn"], .st-key-nav_secondary [data-testid="stColumn"] {min-width:0!important;flex:1 1 0!important;width:0!important;}
@media(max-width:768px){
.st-key-nav_primary button, .st-key-nav_secondary button {padding:5px 2px!important;min-height:48px;}
.st-key-nav_primary button {min-height:60px;}
.st-key-nav_primary button p, .st-key-nav_secondary button p {font-size:10px!important;}
.st-key-nav_primary button, .st-key-nav_secondary button {flex-direction:column;gap:2px!important;}
.st-key-nav_primary button > div, .st-key-nav_secondary button > div {min-width:0;}
}

/* Visible form controls: target widgets directly, independent of app root. */
:is(.stTextInput,.stNumberInput,.stDateInput,.stTimeInput,.stTextArea,.stSelectbox,.stMultiSelect) :is([data-baseweb="input"],[data-baseweb="textarea"],[data-baseweb="select"] > div) {
    background-color:#F5F7FA !important;
    border:1px solid #CBD5E1 !important;
    border-radius:8px !important;
}
:is(.stTextInput,.stNumberInput,.stDateInput,.stTimeInput,.stTextArea,.stSelectbox,.stMultiSelect) :is([data-baseweb="base-input"],input,textarea) {
    background-color:transparent !important;
}
:is(.stTextInput,.stNumberInput,.stDateInput,.stTimeInput,.stTextArea,.stSelectbox,.stMultiSelect) :is([data-baseweb="input"],[data-baseweb="textarea"],[data-baseweb="select"] > div):focus-within {
    border-color:#2563EB !important;
    box-shadow:0 0 0 1px #2563EB !important;
}

.st-key-nav_primary,.st-key-nav_secondary {padding:2px!important;}
[data-testid="stMetric"] {padding:7px!important;margin:0!important;}
[data-testid="stMetricValue"] {font-size:clamp(14px,3.8vw,24px)!important;}
[data-testid="stMetricLabel"] p {font-size:12px!important;}
@media(max-width:768px){
.block-container {padding:1rem .65rem 2rem!important;}
[data-testid="stVerticalBlock"] {gap:.45rem!important;}
[data-testid="stHorizontalBlock"] {gap:.35rem!important;}
h1,h2,h3 {font-size:1.2rem!important;padding:.2rem 0!important;}
[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stMetric"]) {display:grid!important;grid-template-columns:repeat(3,minmax(0,1fr));}
[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stMetric"]) > [data-testid="stColumn"] {width:100%!important;min-width:0!important;}
.st-key-nav_secondary:has(button:nth-child(1)) button {min-height:34px!important;}
.st-key-nav_primary button {min-height:44px!important;}
.st-key-nav_secondary [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:nth-child(6)) {display:grid!important;grid-template-columns:repeat(3,minmax(0,1fr));}
.st-key-nav_secondary [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:nth-child(6)) > [data-testid="stColumn"] {width:100%!important;}
.st-key-nav_secondary button p {white-space:normal!important;overflow:visible!important;text-overflow:clip!important;}
[class*="st-key-quickrow_"] [data-testid="stHorizontalBlock"] {flex-wrap:nowrap!important;}
[class*="st-key-quickrow_"] [data-testid="stColumn"] {min-width:0!important;}
[class*="st-key-quickrow_"] [data-testid="stColumn"]:first-child {flex:1 1 75%!important;}
[class*="st-key-quickrow_"] [data-testid="stColumn"]:last-child {flex:0 0 24%!important;}
[data-testid="stVerticalBlockBorderWrapper"] {padding:5px!important;}
}

.st-key-nav_primary button {min-height:48px!important;}
.st-key-nav_secondary button {min-height:36px!important;}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {gap:.65rem;}
@media(max-width:768px){
.st-key-nav_secondary [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:nth-child(6)) > [data-testid="stColumn"] {flex:auto!important;width:100%!important;}
.st-key-nav_secondary button {flex-direction:row!important;min-height:40px!important;}
.st-key-nav_secondary button p {font-size:11px!important;}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {gap:.4rem!important;}
}

/* V2.2.5.4.1: mobile-only spacing and navigation overrides. */
@media(max-width:768px){
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {gap:.85rem!important;}
[data-testid="stMainBlockContainer"] :is(h1,h2,h3) {line-height:1.3!important;padding:.35rem 0 .5rem!important;margin:0!important;}
.st-key-nav_primary button,.st-key-nav_secondary button {height:48px!important;min-height:48px!important;padding:4px 2px!important;flex-direction:column!important;gap:2px!important;}
.st-key-nav_primary button p,.st-key-nav_secondary button p {font-size:clamp(9px,2.65vw,12px)!important;white-space:nowrap!important;overflow-wrap:normal!important;word-break:normal!important;line-height:1.15!important;}
.st-key-nav_primary button [data-testid="stMarkdownContainer"],.st-key-nav_secondary button [data-testid="stMarkdownContainer"] {min-width:0!important;}
.st-key-nav_primary [data-testid="stVerticalBlock"],.st-key-nav_secondary [data-testid="stVerticalBlock"] {gap:.25rem!important;}
.nc-kpis {margin:4px 0 10px!important;}
.nc-kpis.nc-kpis-4 {grid-template-columns:repeat(2,minmax(0,1fr))!important;}
}
</style>
""", unsafe_allow_html=True)

# --- SUPABASE DATABASE CONNECTION ---
@st.cache_resource
def init_supabase() -> Client:
    url = st.secrets["supabase"]["SUPABASE_URL"]
    key = st.secrets["supabase"]["SUPABASE_KEY"]
    return create_client(url, key)

try:
    supabase = init_supabase()
except Exception as e:
    st.error(f"⚠️ Supabase connection error: {e}")
    st.stop()

# --- DATABASE HELPERS ---
def load_products_df():
    df = pd.DataFrame(upgrade.rows(supabase,"inventory"))
    if df.empty:
        return pd.DataFrame(columns=["id", "name", "sku", "category", "landed_cost", "default_price", "stock"])
    
    numeric_cols = ["landed_cost", "default_price", "stock"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
    return df

def load_sales_df():
    df = pd.DataFrame(upgrade.rows(supabase,"sales"))
    if df.empty:
        return pd.DataFrame(columns=[
            "id", "product_id", "quantity", "unit_sale_price", "gross_total", 
            "sale_type", "shipping_cost", "net_total", "landed_cost_total", 
            "net_profit", "payment_method", "sale_date", "notes",
            "customer_name", "customer_phone", "customer_address"
        ])
    
    numeric_cols = ["quantity", "unit_sale_price", "gross_total", "shipping_cost", "net_total", "landed_cost_total", "net_profit"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    for col in ["customer_name", "customer_phone", "customer_address"]:
        if col not in df.columns:
            df[col] = ""
        else:
            df[col] = df[col].fillna("").astype(str)
    return df

def import_excel_to_supabase(file):
    xls = pd.ExcelFile(file)
    inv_records = []
    sales_records = []

    for sheet in xls.sheet_names:
        if sheet.lower() == "inventory":
            df_inv = pd.read_excel(file, sheet_name=sheet).fillna("")
            inv_records = df_inv.to_dict(orient="records")
        elif sheet.lower() == "sales":
            df_sales = pd.read_excel(file, sheet_name=sheet).fillna("")
            sales_records = df_sales.to_dict(orient="records")

    raise RuntimeError("Destructive replacement disabled in V2.0. Existing records are protected; use a validated database restore procedure.")
    
    if inv_records:
        supabase.table("inventory").insert(inv_records).execute()
    if sales_records:
        supabase.table("sales").insert(sales_records).execute()

def execute_quick_sale(product_row, qty=1, payment_method="Cash", channel="Local", notes="Quick Express Log", c_name="", c_phone="", c_address=""):
    if qty > int(product_row["stock"]):
        st.error("Insufficient stock."); st.stop()
    p_id = int(product_row["id"])
    unit_price = float(product_row["default_price"])
    landed_unit = float(product_row["landed_cost"])
    
    gross = qty * unit_price
    shipping = 0.0
    net = gross - shipping
    landed_tot = qty * landed_unit
    profit = net - landed_tot
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    supabase.table("sales").insert({
        "product_id": p_id,
        "quantity": qty,
        "unit_sale_price": unit_price,
        "gross_total": gross,
        "sale_type": channel,
        "shipping_cost": shipping,
        "net_total": net,
        "landed_cost_total": landed_tot,
        "net_profit": profit,
        "payment_method": payment_method,
        "sale_date": now_str,
        "notes": notes,
        "customer_name": c_name.strip(),
        "customer_phone": c_phone.strip(),
        "customer_address": c_address.strip()
    }).execute()

    new_stock = max(0, int(product_row["stock"]) - qty)
    supabase.table("inventory").update({"stock": new_stock}).eq("id", p_id).execute()

    st.session_state["sale_success_banner"] = f"✅ Sale Successfully Submitted! Recorded {qty}x {product_row['name']} for ${gross:,.2f} ({payment_method})."
    st.toast(f"Logged Sale: {qty}x {product_row['name']} (${gross:,.2f})", icon="🎉")

# --- MAP LINK HELPER ---
def get_google_maps_link(address):
    if not address or not str(address).strip():
        return None
    encoded_addr = urllib.parse.quote(address.strip())
    return f"https://www.google.com/maps/search/?api=1&query={encoded_addr}"

# --- VISUAL COLOR THEME ENGINE ---
def get_product_theme(product_name):
    n = str(product_name).lower()
    if any(w in n for w in ["rosewood", "walnut", "wood", "brown", "oak", "mahogany"]):
        return "🪵", "#8B4513", "#FDF6E2", "#4A2306"
    elif any(w in n for w in ["coffee", "bean", "roast", "espresso", "blend"]):
        return "☕", "#6F4E37", "#F5EBE6", "#3E2723"
    elif any(w in n for w in ["black", "dark", "matte", "obsidian", "night"]):
        return "⚫", "#333333", "#F2F2F2", "#111111"
    elif any(w in n for w in ["silver", "steel", "stainless", "chrome", "grey", "gray", "metal"]):
        return "⚙️", "#718096", "#EDF2F7", "#1A202C"
    elif any(w in n for w in ["white", "cream", "ivory"]):
        return "⚪", "#CBD5E0", "#F7FAFC", "#2D3748"
    elif any(w in n for w in ["duster", "air", "blower"]):
        return "💨", "#319795", "#E6FFFA", "#234E52"
    else:
        return "📦", "#4A5568", "#F7FAFC", "#1A202C"

def render_product_card(row, subtitle="Product Overview"):
    icon, border_col, bg_col, text_col = get_product_theme(row['name'])
    cat = row.get('category', 'General')
    price = float(row.get('default_price', 0.0))
    stock = int(row.get('stock', 0))
    landed = float(row.get('landed_cost', 0.0))
    sku = row.get('sku', 'N/A')
    
    card_html = f"""
    <div style="border-left: 6px solid {border_col}; background-color: {bg_col}; color: {text_col}; padding: 12px 16px; border-radius: 8px; margin-top: 10px; margin-bottom: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
        <div style="font-size: 0.8em; font-weight: bold; text-transform: uppercase; opacity: 0.75; letter-spacing: 0.5px;">{subtitle}</div>
        <div style="font-size: 1.1em; font-weight: bold; margin-top: 2px;">{icon} {row['name']} <span style="font-size: 0.85em; font-weight: normal; opacity: 0.85;">({cat} | SKU: {sku})</span></div>
        <div style="font-size: 0.9em; display: flex; gap: 16px; flex-wrap: wrap; margin-top: 6px;">
            <span>📦 <b>In Stock:</b> {stock} units</span>
            <span>🏷️ <b>Set Price:</b> ${price:.2f}</span>
            <span>💵 <b>Landed Cost:</b> ${landed:.2f}</span>
        </div>
    </div>
    """
    st.markdown(card_html, unsafe_allow_html=True)

def generate_excel_bytes():
    inv_df = load_products_df()
    sales_df = load_sales_df()
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        inv_df.to_excel(writer, sheet_name="Inventory", index=False)
        sales_df.to_excel(writer, sheet_name="Sales", index=False)
    return output.getvalue()

def secrets_to_dict(obj):
    if hasattr(obj, "items"):
        return {k: secrets_to_dict(v) for k, v in obj.items()}
    return obj

try:
    credentials = secrets_to_dict(st.secrets["credentials"])
    stauth.Hasher.hash_passwords(credentials)
except Exception as e:
    st.error(f"⚠️ Secrets configuration error: {e}")
    st.stop()

import time

authenticator = stauth.Authenticate(
    credentials=credentials,
    cookie_name="nawatcore_sales_cookie",
    key=st.secrets["auth_cookie_key"],
    cookie_expiry_days=30,
)
# Allow time for authentication cookie initialization
if st.session_state.get("authentication_status") is None:
    time.sleep(2)

authenticator.login()

if st.session_state.get("authentication_status") is False:
    st.error("Username or password is incorrect.")
elif st.session_state.get("authentication_status") is None:
    st.warning("Please enter your credentials to log in to NawatCore.")
elif st.session_state.get("authentication_status"):

    executive.show_notice()
    if has_logo:
        st.sidebar.image(LOGO_FILE, width=125)
    st.sidebar.caption("Business Hub · V2.2.5.5 Preview")
    st.sidebar.write(f"Logged in as: **{st.session_state['name']}**")
    
    if st.session_state.get('nav_jump'):
        st.session_state.update(workspace_v22='Roastery',section_Roastery=7,ls_mode='Pending Order',ls_order=st.session_state.pop('nav_jump'))
    def nav_buttons(items, key, primary=False):
        if st.session_state.get(key) not in items:
            st.session_state[key] = next(iter(items))
        with st.container(key='nav_primary' if primary else 'nav_secondary'):
            entries = list(items.items())
            groups = [entries[:3], entries[3:]] if key == 'section_Roastery' else [entries]
            for group in groups:
                cols = st.columns(len(group), gap='small')
                for col, (value, (label, icon)) in zip(cols, group):
                    col.button(label, icon=f':material/{icon}:', key=f'navbtn_{key}_{value}', type='primary' if st.session_state[key]==value else 'secondary', use_container_width=True, on_click=lambda k=key,v=value: st.session_state.update({k:v, **({'section_Roastery':20} if k=='workspace_v22' and v=='Roastery' else {})}))
        return st.session_state[key]
    area = nav_buttons({'Overview':('Overview','dashboard'),'Sales':('Sales','shopping_cart'),'Roastery':('Roastery','coffee'),'Management':('Admin','settings')}, 'workspace_v22', True)
    st.sidebar.subheader("💾 Export Backup")
    excel_data_side = generate_excel_bytes()
    st.sidebar.download_button(
        label="Download Backup (.xlsx)",
        data=excel_data_side,
        file_name=f"NawatCore_Backup_{datetime.now().strftime('%Y%m%d')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True
    )

    authenticator.logout("Log Out", "sidebar")




    sections = {"Overview": [(18,"Recent"),(0,"Charts"),(19,"Alerts")], "Sales": [(8,"New Sale"),(14,"Ledger"),(21,"Analytics")], "Roastery": [(20,"Orders"),(7,"Labels"),(23,"Cafeteros"),(25,"Dashboard"),(22,"Roasts"),(12,"Catalog")], "Management": [(15,"Stock"),(16,"Bundles"),(9,"Buying"),(4,"History"),(11,"Clients"),(17,"Backup"),(24,"Rewards")]}
    options = dict(sections[area])
    nav_icons = {25:'dashboard',24:'settings',23:'group',18:'schedule',0:'bar_chart',19:'notifications',8:'add_shopping_cart',20:'assignment',14:'receipt_long',21:'analytics',22:'coffee',7:'print',3:'repeat',12:'menu_book',15:'inventory',16:'package_2',9:'local_shipping',4:'history',11:'group',17:'backup'}
    active = nav_buttons({v:(label,nav_icons[v]) for v,label in options.items()}, 'section_'+area)
    if active == 24:
        from full_features import settings
        settings(supabase)
    if active == 25: coffee_v22.dashboard(supabase)
    if active == 23: cafeteros.render(supabase)
    if active == 18: coffee_v22.recent(supabase)
    if active == 19: st.dataframe([p for p in upgrade.rows(supabase,'inventory') if (p.get('stock') or 0)<=2],hide_index=True)
    if active == 20: coffee_v22.render(supabase)
    if active == 21: redesign.ledger(supabase, analytics=True)
    if active == 22:
        st.header("Roastery · Roasts")
        coffee_v22.history(supabase)
        if st.toggle("Record roast", key="show_record_roast"):
            render_roastery(supabase, load_sales_df(), page="roast")

    # -------------------------------------------------------------------
    # TAB 1: DASHBOARD
    # -------------------------------------------------------------------
    if active == 0: redesign.dashboard(supabase)

    # -------------------------------------------------------------------
    # TAB 2: ⚡ EXPRESS SALE
    # -------------------------------------------------------------------
    if active == 1:
        st.header("⚡ Express Checkout (1-Tap Fast Log)")
        
        if "sale_success_banner" in st.session_state:
            st.success(st.session_state["sale_success_banner"], icon="🎉")
            del st.session_state["sale_success_banner"]

        st.caption("Tap any product button below to instantly record a sale in your database.")
        products_df = load_products_df()

        if not products_df.empty:
            quick_pay = st.radio("Payment Method for Express Log", ["Cash", "Venmo", "Zelle", "Apple Pay", "Amazon", "Ebay", "MP"], horizontal=True)
            st.markdown("---")

            st.subheader("🔥 Quick Tap Best Sellers")
            in_stock_df = products_df[products_df["stock"] > 0]

            if not in_stock_df.empty:
                cols = st.columns(2)
                for idx, (_, row) in enumerate(in_stock_df.iterrows()):
                    col_target = cols[idx % 2]
                    icon, _, _, _ = get_product_theme(row["name"])
                    btn_label = f"{icon} Sell 1x {row['name']} (${row['default_price']:.2f}) | Stock: {row['stock']}"
                    
                    if col_target.button(btn_label, key=f"quick_btn_{row['id']}", use_container_width=True):
                        execute_quick_sale(row, qty=1, payment_method=quick_pay)
                        st.rerun()
            else:
                st.warning("All inventory items currently show 0 stock.")

            st.markdown("---")
            st.subheader("🚀 Fast Quantity Log")
            with st.form("express_custom_form"):
                ex_item_options = {
                    f"{get_product_theme(r['name'])[0]} {r['name']} (Stock: {r['stock']} | ${r['default_price']:.2f})": r
                    for _, r in products_df.iterrows()
                }
                sel_ex_label = st.selectbox("Select Product", list(ex_item_options.keys()))
                ex_item = ex_item_options[sel_ex_label]

                fc1, fc2 = st.columns(2)
                ex_qty = fc1.number_input("Quantity", min_value=1, max_value=int(ex_item['stock']) if ex_item['stock'] > 0 else 1, value=1, step=1)
                ex_price = fc2.number_input("Unit Price ($)", min_value=0.0, value=float(ex_item['default_price']), step=0.50)

                st.markdown("##### 👤 Optional Customer Contact Info")
                cc1, cc2, cc3 = st.columns(3)
                ex_cname = cc1.text_input("Customer Name", key="ex_cn")
                ex_cphone = cc2.text_input("Telephone / Mobile Number", key="ex_cp")
                ex_caddr = cc3.text_input("Address", key="ex_ca")

                btn_ex_submit = st.form_submit_button("⚡ Instant Log Sale", type="primary", use_container_width=True)
                if btn_ex_submit:
                    ex_item_copy = ex_item.copy()
                    ex_item_copy["default_price"] = ex_price
                    execute_quick_sale(
                        ex_item_copy, qty=ex_qty, payment_method=quick_pay, notes="Express Form Log",
                        c_name=ex_cname, c_phone=ex_cphone, c_address=ex_caddr
                    )
                    st.rerun()

    # -------------------------------------------------------------------
    # TAB 3: DETAILED SALE (WITH EXISTING CUSTOMER AUTO-FILL)
    # -------------------------------------------------------------------
    if active == 2:
        st.header("Record Detailed Transaction")

        if "sale_success_banner" in st.session_state:
            st.success(st.session_state["sale_success_banner"], icon="🎉")
            del st.session_state["sale_success_banner"]

        products_df = load_products_df()
        sales_raw_df = load_sales_df()

        if not products_df.empty:
            st.subheader("🔍 Narrow Search by Category")
            avail_cats = ["All Categories"] + sorted(list(products_df["category"].dropna().unique()))
            selected_sale_cat = st.selectbox("Filter Product List by Category", avail_cats)

            if selected_sale_cat != "All Categories":
                filtered_sale_prods = products_df[products_df["category"] == selected_sale_cat]
            else:
                filtered_sale_prods = products_df

            if not filtered_sale_prods.empty:
                product_options = {
                    f"{get_product_theme(row['name'])[0]} [{row['category']}] {row['name']} (Stock: {row['stock']} | ${row['default_price']:.2f})": row
                    for _, row in filtered_sale_prods.iterrows()
                }
                selected_option = st.selectbox("Select Item to Sell", list(product_options.keys()))
                item = product_options[selected_option]

                render_product_card(item, subtitle="Selected Sale Details")

                col1, col2 = st.columns(2)
                sale_qty = col1.number_input("Quantity Sold", min_value=1, max_value=int(item["stock"]) if item["stock"] > 0 else 1, step=1)
                actual_unit_price = col1.number_input("Sale Price per Unit ($)", min_value=0.0, value=float(item["default_price"]), step=0.50)
                sale_type = col1.radio("Sale Channel", ["Local", "Online"], horizontal=True)
                shipping_cost = col1.number_input("Shipping Paid ($)", min_value=0.0, value=0.0, step=0.50) if sale_type == "Online" else 0.0

                payment_method = col2.selectbox("Payment Method", ["Cash", "Venmo", "Zelle", "Apple Pay", "Cash App", "Amazon", "Ebay", "MP", "Other"])
                transaction_date = col2.date_input("Transaction Date", datetime.now())
                sale_timestamp = transaction_date.strftime("%Y-%m-%d %H:%M:%S")

                st.markdown("---")
                st.subheader("👤 Customer Details")

                # Extract existing unique customer profiles
                existing_customers = {}
                if not sales_raw_df.empty:
                    valid_cust_records = sales_raw_df[
                        (sales_raw_df["customer_name"].str.strip() != "") | 
                        (sales_raw_df["customer_phone"].str.strip() != "")
                    ].copy()

                    for _, r in valid_cust_records.iterrows():
                        c_n = r["customer_name"].strip()
                        c_p = r["customer_phone"].strip()
                        c_a = r["customer_address"].strip()
                        label = f"👤 {c_n if c_n else 'Unnamed'} ({c_p if c_p else 'No Phone'})"
                        existing_customers[label] = {"name": c_n, "phone": c_p, "address": c_a}

                cust_dropdown_options = ["➕ New Customer (Type Below)"] + sorted(list(existing_customers.keys()))
                selected_cust_preset = st.selectbox("Select Existing Saved Customer or Add New", cust_dropdown_options)

                # Pre-fill defaults if an existing customer was chosen
                default_name = ""
                default_phone = ""
                default_address = ""

                if selected_cust_preset != "➕ New Customer (Type Below)":
                    preset_data = existing_customers[selected_cust_preset]
                    default_name = preset_data["name"]
                    default_phone = preset_data["phone"]
                    default_address = preset_data["address"]

                cust_col1, cust_col2, cust_col3 = st.columns(3)
                c_name = cust_col1.text_input("Customer Name", value=default_name, placeholder="e.g. John Doe")
                c_phone = cust_col2.text_input("Telephone Number", value=default_phone, placeholder="e.g. (323) 555-0199")
                c_address = cust_col3.text_input("Delivery / Shipping Address", value=default_address, placeholder="e.g. 123 Main St, Los Angeles, CA")

                sale_notes = st.text_input("Order Notes (Optional)", placeholder="Pickup info, roast preference, etc.")

                gross_total = sale_qty * actual_unit_price
                net_total = gross_total - shipping_cost
                total_landed_cost = sale_qty * float(item["landed_cost"])
                net_profit = net_total - total_landed_cost

                if st.button("Complete Detailed Sale", type="primary", use_container_width=True):
                    if sale_qty > int(item["stock"]):
                        st.error("Insufficient stock."); st.stop()
                    supabase.table("sales").insert({
                        "product_id": int(item["id"]),
                        "quantity": sale_qty,
                        "unit_sale_price": actual_unit_price,
                        "gross_total": gross_total,
                        "sale_type": sale_type,
                        "shipping_cost": shipping_cost,
                        "net_total": net_total,
                        "landed_cost_total": total_landed_cost,
                        "net_profit": net_profit,
                        "payment_method": payment_method,
                        "sale_date": sale_timestamp,
                        "notes": sale_notes.strip(),
                        "customer_name": c_name.strip(),
                        "customer_phone": c_phone.strip(),
                        "customer_address": c_address.strip()
                    }).execute()

                    new_stock = max(0, int(item["stock"]) - sale_qty)
                    supabase.table("inventory").update({"stock": new_stock}).eq("id", int(item["id"])).execute()

                    st.session_state["sale_success_banner"] = f"✅ Detailed Sale Logged! Recorded {sale_qty}x {item['name']} for ${gross_total:,.2f} ({payment_method})."
                    st.toast(f"Logged Sale: {sale_qty}x {item['name']} (${gross_total:,.2f})", icon="🎉")
                    st.rerun()

    # -------------------------------------------------------------------
    # TAB 4: ☕ COFFEE REORDER REMINDERS (BEAN SALES ONLY)
    # -------------------------------------------------------------------
    if active == 20:
        with st.expander("Reorder suggestions"):
            st.subheader("Coffee Bean Reorder Suggestions")
            st.caption("Automatically suggests customers to reach out to for coffee bean refills based on 30+ day purchase history.")

            sales_raw_df = load_sales_df()
            products_df = load_products_df()

            if not sales_raw_df.empty and not products_df.empty:
                sales_merged = sales_raw_df.merge(
                    products_df[["id", "name", "category"]], 
                    left_on="product_id", 
                    right_on="id", 
                    how="left",
                    suffixes=("", "_prod")
                ).rename(columns={"name": "Product Name"})

                # Filter EXCLUSIVELY for roasted coffee beans and exclude ALL espresso equipment/tools
                equipment_keywords = [
                    "grinder", "portafilter", "funnel", "scale", "duster", 
                    "tamper", "dosing", "puck", "screen", "basket", "needle", "distributor", "roaster", "skywalker"
                ]
            
                coffee_mask = (
                    (sales_merged["category"].str.contains("coffee|bean|roast", case=False, na=False) |
                     sales_merged["Product Name"].str.contains("coffee|bean|roast", case=False, na=False)) &
                    ~sales_merged["Product Name"].str.contains("|".join(equipment_keywords), case=False, na=False) &
                    ~sales_merged["category"].str.contains("|".join(equipment_keywords), case=False, na=False)
                )
                coffee_sales = sales_merged[coffee_mask].copy()

                if not coffee_sales.empty:
                    coffee_sales["sale_dt"] = pd.to_datetime(coffee_sales["sale_date"], errors="coerce")
                    cutoff_date = datetime.now() - timedelta(days=30)
                    phone=coffee_sales["customer_phone"].str.replace(r"\D", "", regex=True).str.replace(r"^1(?=\d{10}$)", "", regex=True)
                    name=coffee_sales["customer_name"].str.strip().str.casefold()
                    coffee_sales["customer_key"]=phone.where(phone.ne(""),name)
                    latest=coffee_sales[coffee_sales["customer_key"].ne("")].sort_values("sale_dt").drop_duplicates("customer_key",keep="last")
                    reorder_due = latest[latest["sale_dt"] <= cutoff_date].sort_values(by="sale_dt", ascending=True)

                    if not reorder_due.empty:
                        st.subheader(f"🔔 {len(reorder_due)} Customers Due for Refill (Purchased >30 Days Ago)")
                    
                        for idx, row in reorder_due.iterrows():
                            c_name = row["customer_name"] if pd.notna(row["customer_name"]) and str(row["customer_name"]).strip() else "Valued Customer"
                            c_phone = row["customer_phone"] if pd.notna(row["customer_phone"]) else "N/A"
                            c_addr = row["customer_address"] if pd.notna(row["customer_address"]) else "N/A"
                            p_name = row["Product Name"]
                            p_date = row["sale_dt"].strftime("%Y-%m-%d") if pd.notna(row["sale_dt"]) else row["sale_date"]
                            days_ago = (datetime.now() - row["sale_dt"]).days if pd.notna(row["sale_dt"]) else 30

                            with st.expander(f"☕ {c_name} — Bought {p_name} ({days_ago} days ago on {p_date})"):
                                rc1, rc2 = st.columns(2)
                                rc1.write(f"📞 **Phone:** {c_phone}")
                                rc1.write(f"📍 **Address:** {c_addr}")
                                rc2.write(f"📦 **Last Product:** {p_name} ({row['quantity']} units)")
                                rc2.write(f"💵 **Total Paid:** ${row['gross_total']:.2f} via {row['payment_method']}")

                                clean_phone = "".join(filter(str.isdigit, str(c_phone)))
                                msg = f"Hi {c_name}, checking in from NawatCORE! It's been about a month since your last purchase of {p_name}. Let us know if you'd like a refill!"
                                encoded_msg = urllib.parse.quote(msg)
                            
                                m_col1, m_col2 = st.columns(2)
                                if clean_phone:
                                    wa_url = f"https://wa.me/{clean_phone}?text={encoded_msg}"
                                    m_col1.markdown(f"[💬 Send WhatsApp Reminder to {c_name}]({wa_url})", unsafe_allow_html=True)
                                else:
                                    m_col1.info("Add telephone number in Sales Ledger to enable 1-click messaging.")
                            
                                map_url = get_google_maps_link(c_addr)
                                if map_url:
                                    m_col2.markdown(f"[🗺️ Open Navigation Map for {c_name}]({map_url})", unsafe_allow_html=True)
                    else:
                        st.success("🎉 All coffee bean customers bought within the last 30 days! No follow-ups needed today.")
                else:
                    st.info("No coffee bean sales recorded yet.")
            else:
                st.info("No sales history available.")

    # -------------------------------------------------------------------
    # TAB 5: 👥 CUSTOMER DIRECTORY & MAP LOCATIONS
    # -------------------------------------------------------------------
    if active == 4:
        executive.history(supabase)
        with st.expander("Linked roast history"): coffee_v22.history(supabase)

    if active == 5:
        st.header("Inventory Management & Capital Valuation")
        inv_df = load_products_df()

        if not inv_df.empty:
            inv_df["Landed_Valuation"] = inv_df["stock"] * inv_df["landed_cost"]
            inv_df["Retail_Valuation"] = inv_df["stock"] * inv_df["default_price"]

            st.subheader("💰 Inventory Capital Valuation")
            
            all_products = list(inv_df["name"].unique())
            default_exclude = [p for p in all_products if "coffee" in str(p).lower() or "bean" in str(p).lower()]

            excluded_items_tab = st.multiselect(
                "🛒 Select items to EXCLUDE from Business Valuation (e.g., Personal Coffee Beans):",
                options=all_products,
                default=default_exclude,
                key="inv_tab_exclude",
                help="Excluded items will be highlighted as personal and removed from business metrics."
            )

            inv_df["Status"] = inv_df["name"].apply(lambda n: "🏠 Personal (Excluded)" if n in excluded_items_tab else "💼 Business Inventory")

            fc1, fc2 = st.columns(2)
            avail_inv_cats = ["All Categories"] + sorted(list(inv_df["category"].dropna().unique()))
            selected_inv_cat = fc1.selectbox("Filter Inventory Table by Category", avail_inv_cats)

            show_only_active = fc2.checkbox("Show Business Inventory Only (Hide Personal Excluded Items)", value=False)

            working_inv_df = inv_df.copy()
            if selected_inv_cat != "All Categories":
                working_inv_df = working_inv_df[working_inv_df["category"] == selected_inv_cat]

            if show_only_active:
                working_inv_df = working_inv_df[~working_inv_df["name"].isin(excluded_items_tab)]

            active_business_df = working_inv_df[~working_inv_df["name"].isin(excluded_items_tab)]
            personal_df = working_inv_df[working_inv_df["name"].isin(excluded_items_tab)]

            v_col1, v_col2, v_col3 = st.columns(3)
            v_col1.metric("Business Cost Capital (Landed)", f"${active_business_df['Landed_Valuation'].sum():,.2f}")
            v_col2.metric("Potential Retail Revenue", f"${active_business_df['Retail_Valuation'].sum():,.2f}")
            v_col3.metric("Excluded Personal Capital", f"${personal_df['Landed_Valuation'].sum():,.2f}")

            st.markdown("---")
            st.subheader("✏️ Edit Product Details & Stock Count")
            if not working_inv_df.empty:
                edit_item_options = {
                    f"{get_product_theme(row['name'])[0]} [{row['category']}] {row['name']} (Stock: {row['stock']} | Price: ${row['default_price']:.2f})": row
                    for _, row in working_inv_df.iterrows()
                }
                selected_edit_label = st.selectbox("Select Item to Update", list(edit_item_options.keys()))
                p_edit = edit_item_options[selected_edit_label]

                render_product_card(p_edit, subtitle="Selected Item for Edit")

                existing_cats = sorted([c for c in inv_df["category"].dropna().unique() if c])
                edit_cat_options = existing_cats + ["➕ Add New Category..."]
                curr_cat_idx = existing_cats.index(p_edit["category"]) if p_edit["category"] in existing_cats else 0

                with st.form("edit_product_form"):
                    ec1, ec2 = st.columns(2)
                    ep_name = ec1.text_input("Product Name", value=str(p_edit["name"]))
                    ep_sku = ec2.text_input("SKU / Item Code", value=str(p_edit["sku"]))
                    
                    sel_edit_cat = ec1.selectbox("Category", edit_cat_options, index=curr_cat_idx)
                    new_edit_cat = ""
                    if sel_edit_cat == "➕ Add New Category...":
                        new_edit_cat = ec1.text_input("Type New Category Name (e.g. Coffee Beans)")

                    ep_landed_cost = ec2.number_input("Landed Cost ($)", min_value=0.0, value=float(p_edit["landed_cost"]), step=0.50)
                    ep_default_price = ec1.number_input("Selling Price ($)", min_value=0.0, value=float(p_edit["default_price"]), step=0.50)
                    ep_stock = ec2.number_input("Stock Count", min_value=-9999, value=int(p_edit["stock"]), step=1)

                    btn_save_prod = st.form_submit_button("💾 Save Product Details", type="primary", use_container_width=True)
                    if btn_save_prod:
                        final_edit_cat = new_edit_cat.strip() if sel_edit_cat == "➕ Add New Category..." else sel_edit_cat
                        if not final_edit_cat:
                            final_edit_cat = "General Accessories"

                        supabase.table("inventory").update({
                            "name": ep_name.strip(),
                            "sku": ep_sku.strip(),
                            "category": final_edit_cat,
                            "landed_cost": ep_landed_cost,
                            "default_price": ep_default_price,
                            "stock": ep_stock
                        }).eq("id", int(p_edit["id"])).execute()

                        st.toast(f"Saved {ep_name} in category '{final_edit_cat}'!", icon="✏️")
                        st.rerun()

        st.markdown("---")
        st.subheader("➕ Add Brand New Product")
        
        existing_cats_add = sorted([c for c in inv_df["category"].dropna().unique()]) if not inv_df.empty else []
        add_cat_options = existing_cats_add + ["➕ Add New Category..."] if existing_cats_add else ["➕ Add New Category..."]

        with st.form("add_product_form", clear_on_submit=True):
            col_a, col_b = st.columns(2)
            p_name = col_a.text_input("Product Name")
            p_sku = col_b.text_input("SKU / Item Code")
            
            p_cat_sel = col_a.selectbox("Category Option", add_cat_options)
            p_cat_custom = ""
            if p_cat_sel == "➕ Add New Category...":
                p_cat_custom = col_a.text_input("Type New Category Name (e.g. Coffee Beans)")

            p_landed_cost = col_b.number_input("Landed Cost ($)", min_value=0.0, step=0.50)
            p_default_price = col_a.number_input("Selling Price ($)", min_value=0.0, step=0.50)
            p_stock = col_b.number_input("Initial Stock", min_value=0, step=1)

            submit = st.form_submit_button("Add New Product", use_container_width=True)
            if submit and p_name.strip():
                final_add_cat = p_cat_custom.strip() if p_cat_sel == "➕ Add New Category..." else p_cat_sel
                if not final_add_cat:
                    final_add_cat = "General Accessories"

                try:
                    supabase.table("inventory").insert({
                        "name": p_name.strip(),
                        "sku": p_sku.strip(),
                        "category": final_add_cat,
                        "landed_cost": p_landed_cost,
                        "default_price": p_default_price,
                        "stock": p_stock
                    }).execute()
                    st.toast(f"Added {p_name} to category '{final_add_cat}'!", icon="🎉")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error adding product: {e}")

        if not inv_df.empty:
            st.markdown("---")
            st.subheader("📋 Current Stock Overview & Valuation")
            
            display_inv_table = working_inv_df.copy()
            display_inv_table["Product Name"] = display_inv_table["name"].apply(
                lambda name: f"{get_product_theme(name)[0]} {name}"
            )
            display_inv_table["Total Cost Value ($)"] = display_inv_table["stock"] * display_inv_table["landed_cost"]

            total_units = display_inv_table["stock"].sum()
            total_val = display_inv_table["Total Cost Value ($)"].sum()
            
            st.dataframe(
                display_inv_table[["id", "Status", "Product Name", "sku", "category", "landed_cost", "default_price", "stock", "Total Cost Value ($)"]].rename(columns={
                    "id": "ID", "sku": "SKU", "category": "Category", "landed_cost": "Landed Cost ($)",
                    "default_price": "Selling Price ($)", "stock": "Current Stock"
                }),
                width="stretch"
            )

            st.info(f"📊 **Table Totals:** Showing **{len(display_inv_table)}** items | Total Stock: **{int(total_units):,}** units | Total Value: **${total_val:,.2f}**")

    # -------------------------------------------------------------------
    # TAB 7: SALES LEDGER
    # -------------------------------------------------------------------
    if active == 6:
        st.header("NawatCore Sales Ledger & Order Editing")
        sales_raw_df = load_sales_df()
        products_df = load_products_df()

        if not sales_raw_df.empty and not products_df.empty:
            sales_merged = sales_raw_df.merge(
                products_df[["id", "name", "category", "landed_cost"]], 
                left_on="product_id", 
                right_on="id", 
                how="left", 
                suffixes=("", "_prod")
            ).rename(columns={"name": "Product Name", "category": "Category", "landed_cost": "prod_landed_cost"})
            
            sales_merged["Product Display"] = sales_merged["Product Name"].apply(
                lambda name: f"{get_product_theme(name)[0]} {name}" if pd.notna(name) else "📦 General Product"
            )

            st.subheader("🔍 Filter Sales Ledger")
            fc1, fc2, fc3, fc4 = st.columns(4)

            all_cats = ["All Categories"] + sorted(list(sales_merged["Category"].dropna().unique()))
            selected_cat = fc1.selectbox("Filter by Category", all_cats)

            if selected_cat != "All Categories":
                cat_filtered_sales = sales_merged[sales_merged["Category"] == selected_cat]
            else:
                cat_filtered_sales = sales_merged

            all_prods = ["All Products"] + sorted(list(cat_filtered_sales["Product Display"].dropna().unique()))
            selected_prod = fc2.selectbox("Filter by Product", all_prods)

            all_pay = ["All Payment Methods"] + sorted(list(sales_merged["payment_method"].dropna().unique()))
            selected_pay = fc3.selectbox("Filter by Payment Method", all_pay)

            selected_channel = fc4.selectbox("Filter by Channel", ["All Channels", "Local", "Online"])

            filtered_ledger = sales_merged.copy()

            if selected_cat != "All Categories":
                filtered_ledger = filtered_ledger[filtered_ledger["Category"] == selected_cat]
            if selected_prod != "All Products":
                filtered_ledger = filtered_ledger[filtered_ledger["Product Display"] == selected_prod]
            if selected_pay != "All Payment Methods":
                filtered_ledger = filtered_ledger[filtered_ledger["payment_method"] == selected_pay]
            if selected_channel != "All Channels":
                filtered_ledger = filtered_ledger[filtered_ledger["sale_type"] == selected_channel]

            f_rev = filtered_ledger["gross_total"].sum() if not filtered_ledger.empty else 0.0
            f_profit = filtered_ledger["net_profit"].sum() if not filtered_ledger.empty else 0.0
            f_units = filtered_ledger["quantity"].sum() if not filtered_ledger.empty else 0

            st.info(
                f"Showing **{len(filtered_ledger)}** matching sales | **{f_units}** Units Sold | **${f_rev:,.2f}** Revenue | **${f_profit:,.2f}** Profit"
            )

            display_cols = [
                "id", "sale_date", "Category", "Product Display", "quantity", 
                "unit_sale_price", "gross_total", "net_profit", "payment_method", 
                "sale_type", "customer_name", "customer_phone", "customer_address", "notes"
            ]
            
            valid_cols = [c for c in display_cols if c in filtered_ledger.columns]

            st.dataframe(
                filtered_ledger[valid_cols].rename(columns={
                    "id": "Sale ID", "sale_date": "Date", "quantity": "Qty",
                    "unit_sale_price": "Price/Unit", "gross_total": "Gross Rev",
                    "net_profit": "Net Profit", "payment_method": "Payment", 
                    "sale_type": "Channel", "customer_name": "Customer", 
                    "customer_phone": "Phone", "customer_address": "Address", "notes": "Notes"
                }),
                width="stretch"
            )

            st.markdown("---")

            st.subheader("✏️ Modify or Delete Existing Sale Record")
            st.caption("The list below automatically filters to show only the matching sales from the table above.")

            if not filtered_ledger.empty:
                sale_list = {
                    f"Sale #{row['id']} - {row['Product Display']} (Qty: {row['quantity']} | ${row['gross_total']:.2f} on {row['sale_date']})": row
                    for _, row in filtered_ledger.iterrows()
                }
                selected_sale_label = st.selectbox("Select Sale Record to Modify or Delete", list(sale_list.keys()))
                s_edit = sale_list[selected_sale_label]

                with st.form("edit_sale_form"):
                    ec1, ec2 = st.columns(2)

                    with ec1:
                        e_qty = ec1.number_input("Quantity Sold", min_value=1, value=int(s_edit["quantity"]), step=1)
                        e_unit_price = ec1.number_input("Sale Price per Unit ($)", min_value=0.0, value=float(s_edit["unit_sale_price"]), step=0.50)
                        e_type = ec1.radio("Sale Channel", ["Local", "Online"], index=0 if s_edit["sale_type"] == "Local" else 1, horizontal=True)
                        
                        e_shipping = 0.0
                        if e_type == "Online":
                            e_shipping = ec1.number_input("Shipping Paid ($)", min_value=0.0, value=float(s_edit["shipping_cost"]), step=0.50)

                    with ec2:
                        pay_options = ["Cash", "Venmo", "Zelle", "Apple Pay", "Cash App", "Amazon", "Ebay", "MP", "Other"]
                        default_pay_idx = pay_options.index(s_edit["payment_method"]) if s_edit["payment_method"] in pay_options else 0
                        e_payment = ec2.selectbox("Payment Method", pay_options, index=default_pay_idx)
                        
                        parsed_dt = pd.to_datetime(s_edit["sale_date"], errors='coerce')
                        if pd.isna(parsed_dt):
                            parsed_dt = datetime.now()

                        e_date = ec2.date_input("Transaction Date", parsed_dt.date())
                        e_timestamp = e_date.strftime("%Y-%m-%d %H:%M:%S")

                    st.markdown("##### 👤 Customer Info")
                    c1, c2, c3 = st.columns(3)
                    e_cname = c1.text_input("Customer Name", value=str(s_edit["customer_name"]) if pd.notna(s_edit["customer_name"]) else "")
                    e_cphone = c2.text_input("Telephone Number", value=str(s_edit["customer_phone"]) if pd.notna(s_edit["customer_phone"]) else "")
                    e_caddr = c3.text_input("Address", value=str(s_edit["customer_address"]) if pd.notna(s_edit["customer_address"]) else "")

                    e_notes = st.text_input("Comments / Notes", value=str(s_edit["notes"]) if pd.notna(s_edit["notes"]) else "")

                    e_gross = e_qty * e_unit_price
                    e_net = e_gross - e_shipping
                    item_landed = float(s_edit["landed_cost_total"]) / max(1,int(s_edit["quantity"]))
                    e_landed_total = e_qty * item_landed
                    e_profit = e_net - e_landed_total
                    qty_difference = e_qty - int(s_edit["quantity"])

                    btn_col1, btn_col2 = st.columns(2)
                    btn_edit = btn_col1.form_submit_button("💾 Save Updated Sale Record", type="primary", use_container_width=True)
                    btn_delete = btn_col2.form_submit_button("🗑️ Fully Delete Sale Record", type="secondary", use_container_width=True)

                    if btn_edit:
                        supabase.table("sales").update({
                            "quantity": e_qty,
                            "unit_sale_price": e_unit_price,
                            "gross_total": e_gross,
                            "sale_type": e_type,
                            "shipping_cost": e_shipping,
                            "net_total": e_net,
                            "landed_cost_total": e_landed_total,
                            "net_profit": e_profit,
                            "payment_method": e_payment,
                            "sale_date": e_timestamp,
                            "notes": e_notes.strip(),
                            "customer_name": e_cname.strip(),
                            "customer_phone": e_cphone.strip(),
                            "customer_address": e_caddr.strip()
                        }).eq("id", int(s_edit["id"])).execute()

                        if qty_difference != 0:
                            p_curr = supabase.table("inventory").select("stock").eq("id", int(s_edit["product_id"])).execute()
                            if p_curr.data:
                                curr_stk = p_curr.data[0]["stock"]
                                supabase.table("inventory").update({"stock": max(0, curr_stk - qty_difference)}).eq("id", int(s_edit["product_id"])).execute()

                        st.toast(f"Updated Sale #{s_edit['id']}!", icon="✏️")
                        st.rerun()

                    if btn_delete:
                        supabase.table("sales").delete().eq("id", int(s_edit["id"])).execute()
                        p_curr = supabase.table("inventory").select("stock").eq("id", int(s_edit["product_id"])).execute()
                        if p_curr.data:
                            curr_stk = p_curr.data[0]["stock"]
                            supabase.table("inventory").update({"stock": curr_stk + int(s_edit["quantity"])}).eq("id", int(s_edit["product_id"])).execute()

                        st.toast(f"Deleted Sale #{s_edit['id']} and restored stock!", icon="🗑️")
                        st.rerun()
            else:
                st.warning("No sales match the active filters above.")
        else:
            st.info("No sales recorded yet.")
    if active == 7:
        render_roastery(supabase, load_sales_df(), page="labels")

    if active == 8:
        if not coffee_v22.existing_sale(supabase): redesign.checkout(supabase)
    if active == 13: redesign.orders(supabase)
    if active == 14: redesign.ledger(supabase)
    if active == 15: redesign.inventory(supabase)
    if active == 17: backup_restore.render(supabase)
    if active == 9: purchasing.render(supabase)
    if active == 10: upgrade.variants(supabase)
    if active == 11: upgrade.customers(supabase)
    if active == 12:
        render_roastery(supabase, load_sales_df(), page="catalog")
        # Green inventory managed in Roastery Catalog.
    if active == 16:
        from bundles import builder
        builder(supabase)
