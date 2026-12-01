from typing import List, Dict, Any
import streamlit as st


def render_pdf_evidence(spans: List[Dict[str, Any]], highlighted_ids: List[str] = None) -> None:
    """Render extracted document spans and highlight cited bounding boxes."""
    if not spans:
        st.info("No document spans extracted yet.")
        return

    highlighted = set(highlighted_ids or [])
    st.subheader("Document Evidence & Bounding Boxes")

    for span in spans:
        span_id = str(span.get("span_id") or span.get("chunk_id") or "")
        page_num = span.get("page_number", 1)
        bbox = span.get("bbox")
        text = span.get("text", "")
        is_cited = span_id in highlighted

        header = f"Page {page_num} | ID: {span_id}"
        if bbox:
            header += f" | BBox: {bbox}"

        if is_cited:
            st.success(f"[CITED] {header}")
            st.markdown(f"> {text}")
        else:
            with st.expander(header, expanded=False):
                st.write(text)