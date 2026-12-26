import streamlit as st
from core import HybridIndex, ask, load_log, load_pdf, chunk_text
from sample_data import PAGES

st.set_page_config(page_title="CiteGuard", layout="wide")
st.title("CiteGuard - Cited Document & Log Triage Assistant")
st.caption("Answers only from your document, with page/line citations. Low-confidence questions are refused.")

uploaded=st.file_uploader("Upload a PDF or log/text file",type=["pdf","log","txt"])
use_sample=st.checkbox("Use built-in sample manual",value=uploaded is None)

if uploaded is not None:
    data=uploaded.getvalue()
    chunks=load_pdf(uploaded.name,data) if uploaded.name.lower().endswith(".pdf") else load_log(uploaded.name,data)
elif use_sample:
    chunks=chunk_text("sample-manual.pdf",PAGES)
else:
    chunks=[]

if chunks:
    st.success(f"Indexed {len(chunks)} chunks.")
    question=st.text_input("Ask a question about the document")
    if st.button("Ask",type="primary") and question.strip():
        result=ask(HybridIndex(chunks),question)
        if result.abstained:
            st.warning(result.answer)
        else:
            st.markdown(result.answer)
            st.subheader("Citations")
            for c in result.citations:
                with st.expander(f"{c.source} - {c.location} (score {c.score})"):
                    st.write(c.text)
        a,b,c,d=st.columns(4)
        a.metric("Confidence",f"{result.confidence:.0%}")
        b.metric("Latency",f"{result.latency_ms} ms")
        c.metric("Est. tokens",result.est_tokens)
        d.metric("Est. cost",f"${result.est_cost_usd:.6f}")
else:
    st.info("Upload a file or enable the sample manual.")
