"""Streamlit document processing UI."""
import streamlit as st, sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

st.set_page_config("Doc Processor", "📄", layout="wide")
st.title("📄 Multimodal Document Processor")

mode = st.radio("Input Mode", ["Upload File", "Paste Text"])

if mode == "Paste Text":
    text = st.text_area("Paste document text", height=200,
                        value=(Path(__file__).parent.parent/"sample_docs/sample_invoice.txt").read_text())
    if st.button("Process"):
        with st.spinner("Extracting..."):
            from extractor import extract; from validator import validate
            extracted, conf = extract(text)
            validation = validate(extracted.get("data",{}), extracted.get("type","invoice"))
        
        c1, c2 = st.columns([2,1])
        with c1:
            st.subheader(f"📋 Extracted Data ({extracted.get('type','?').upper()})")
            st.json(extracted.get("data",{}))
        with c2:
            st.metric("Confidence", f"{conf:.0%}")
            st.metric("Review Required", "Yes" if conf < 0.8 or not validation["passed"] else "No")
            if not validation["passed"]:
                for issue in validation["issues"]:
                    st.error(f"❌ {issue}")
            else:
                st.success("✅ All validation rules passed")
else:
    uploaded = st.file_uploader("Upload invoice or contract", type=["txt","pdf","png","jpg"])
    if uploaded and st.button("Process"):
        import tempfile, os, requests
        with tempfile.NamedTemporaryFile(delete=False, suffix="."+uploaded.name.split(".")[-1]) as tmp:
            tmp.write(uploaded.read()); tmp_path = tmp.name
        with st.spinner("Processing..."):
            from ocr import extract_text; from extractor import extract; from validator import validate
            text, method = extract_text(tmp_path)
            extracted, conf = extract(text)
            validation = validate(extracted.get("data",{}))
        os.unlink(tmp_path)
        st.info(f"OCR Method: {method}")
        st.json(extracted)
        if not validation["passed"]:
            for issue in validation["issues"]: st.error(f"❌ {issue}")
        else: st.success("✅ Validation passed")
