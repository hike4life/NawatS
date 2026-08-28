import os
import streamlit as st
from google import genai
from PIL import Image

# Page configuration
st.set_page_config(
    page_title="NawatCORE - Roast Curve Evaluator",
    page_icon="☕",
    layout="centered"
)

# Initialize Gemini Client
@st.cache_resource
def init_genai_client():
    try:
        api_key = st.secrets.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY")
        if api_key:
            return genai.Client(api_key=api_key)
        return genai.Client()
    except Exception:
        return None

genai_client = init_genai_client()

st.title("☕ NawatCORE Roast Curve Evaluator")
st.caption("Upload or take a photo of a coffee roast graph (Artisan, Cropster, etc.) for instant AI quality feedback.")

if genai_client is None:
    st.warning("⚠️ Gemini API key not detected. Ensure GEMINI_API_KEY is configured in your Streamlit secrets.")

st.markdown("---")

col1, col2 = st.columns([1, 1])

with col1:
    st.subheader("1. Roast Input")
    input_method = st.radio("Choose Source:", ["File Upload", "Camera Capture"], horizontal=True)

    roast_image = None
    if input_method == "File Upload":
        img_file = st.file_uploader("Upload Roast Graph (PNG, JPG)", type=["png", "jpg", "jpeg"])
        if img_file:
            roast_image = Image.open(img_file)
    else:
        img_photo = st.camera_input("Capture Roast Graph")
        if img_photo:
            roast_image = Image.open(img_photo)

    with st.expander("Optional Batch Details", expanded=False):
        bean_origin = st.text_input("Bean Origin / Process", placeholder="e.g. Ethiopian Yirgacheffe Washed")
        target_level = st.selectbox("Target Roast Profile", ["Light / Filter", "Medium / Omniroast", "Dark / Espresso"])
        user_notes = st.text_area("Observations", placeholder="e.g. Stalled near first crack.")

with col2:
    st.subheader("2. AI Analysis & Feedback")
    if roast_image is not None:
        st.image(roast_image, caption="Uploaded Roast Profile", use_container_width=True)
        
        if st.button("Evaluate Roast Curve", type="primary", use_container_width=True, disabled=(genai_client is None)):
            with st.spinner("Analyzing thermal curves and RoR dynamics..."):
                prompt = f"""
                You are a master coffee roaster and coffee quality control expert for NawatCORE.
                Analyze the attached image of a coffee roasting graph profile.

                **Batch Context:**
                - Origin / Bean: {bean_origin if bean_origin else 'Not specified'}
                - Target Profile: {target_level}
                - Roaster Notes: {user_notes if user_notes else 'None provided'}

                **Provide a structured breakdown covering:**
                1. **Phase Milestones:** Estimate Drying Phase duration, First Crack (FC) timing, and Development Time Ratio (DTR %).
                2. **Rate of Rise (RoR) Dynamics:** Identify any RoR crash (abrupt post-FC drop), flick (end-of-roast thermal surge), or flatlining.
                3. **Heat Control & Delta:** Evaluate Bean Temp (BT) vs Environmental Temp (ET) progression.
                4. **Flavor & Defect Prediction:** Expected cup characteristics and potential roast defects.
                5. **Actionable Tweaks:** 2-3 precise control adjustments (gas/airflow changes) for the next roast batch.
                """

                try:
                    response = genai_client.models.generate_content(
                        model='gemini-2.5-flash',
                        contents=[roast_image, prompt]
                    )
                    st.markdown("---")
                    st.markdown("### 📊 Evaluation Report")
                    st.markdown(response.text)
                except Exception as e:
                    st.error(f"Analysis failed: {e}")
    else:
        st.info("Upload or capture an image on the left to see the evaluation report.")