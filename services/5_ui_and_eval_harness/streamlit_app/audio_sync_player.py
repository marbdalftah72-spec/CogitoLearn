from typing import List, Dict, Any, Optional
import streamlit as st


def render_audio_sync(
    media_bytes: Optional[bytes],
    media_format: str,
    spans: List[Dict[str, Any]],
) -> None:
    """Render an audio player synchronized with timestamped transcript segments."""
    if not spans:
        st.info("No timestamped transcript segments available.")
        return

    st.subheader("Synchronized Lecture Playback")

    if "audio_start_sec" not in st.session_state:
        st.session_state.audio_start_sec = 0

    if media_bytes:
        st.audio(media_bytes, format=media_format, start_time=st.session_state.audio_start_sec)

    for idx, span in enumerate(spans):
        start_t = float(span.get("start_time") or 0.0)
        end_t = float(span.get("end_time") or start_t)
        text = span.get("text", "")

        col1, col2 = st.columns([1, 4])
        with col1:
            if st.button(f"{start_t:.1f}s - {end_t:.1f}s", key=f"ts_btn_{idx}"):
                st.session_state.audio_start_sec = int(start_t)
                st.rerun()
        with col2:
            st.write(text)