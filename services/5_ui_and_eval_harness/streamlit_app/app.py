import os
import requests
import streamlit as st
from pdf_viewer_component import render_pdf_evidence
from audio_sync_player import render_audio_sync

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")

st.set_page_config(
    page_title="CogitoLearn | AI Academic Tutor",
    layout="wide",
    initial_sidebar_state="expanded",
)


def init_session_state() -> None:
    defaults = {
        "lecture_data": None,
        "media_bytes": None,
        "media_mime": "",
        "chat_history": [],
        "cited_spans": [],
        "assessment": None,
        "quiz_feedback": {},
        "essay_feedback": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


init_session_state()

# Sidebar: Ingestion & Session Settings
with st.sidebar:
    st.title("CogitoLearn")
    st.caption("Multimodal Adaptive Tutoring System")
    st.divider()

    student_id = st.text_input("Student ID", value="student_01")
    course_id = st.text_input("Course ID", value="NLP_101")

    st.subheader("Upload Lecture")
    uploaded_file = st.file_uploader(
        "Supported formats: PDF, DOCX, MP3, WAV, MP4",
        type=["pdf", "docx", "txt", "mp3", "wav", "m4a", "mp4"],
    )

    if uploaded_file is not None and st.button("Process & Index Lecture", type="primary", use_container_width=True):
        with st.spinner("Extracting content, generating embeddings, and building knowledge graph..."):
            try:
                file_bytes = uploaded_file.getvalue()
                files = {"file": (uploaded_file.name, file_bytes, uploaded_file.type)}
                data = {"course_id": course_id}
                resp = requests.post(f"{API_BASE_URL}/ingestion/upload", files=files, data=data, timeout=180)
                resp.raise_for_status()

                st.session_state.lecture_data = resp.json()
                st.session_state.media_bytes = file_bytes
                st.session_state.media_mime = uploaded_file.type or ""
                st.session_state.chat_history = []
                st.session_state.cited_spans = []
                st.session_state.assessment = None
                st.success("Lecture indexed successfully.")
            except Exception as exc:
                st.error(f"Ingestion failed: {exc}")

    if st.session_state.lecture_data:
        lec = st.session_state.lecture_data
        st.divider()
        st.markdown(f"**Active Lecture:** {lec.get('title')}")
        st.markdown(f"**Modality:** `{lec.get('modality')}`")
        st.markdown(f"**Indexed Chunks:** {lec.get('indexed_chunks', 0)}")
        st.markdown(f"**Extracted Concepts:** {len(lec.get('concepts', []))}")

# Main Workspace Tabs
tab_media, tab_tutor, tab_quiz, tab_dashboard = st.tabs(
    ["Lecture Viewer", "AI Tutor & Summary", "Adaptive Assessment", "Student Progress"]
)

# Tab 1: Multimodal Evidence Viewer
with tab_media:
    lec = st.session_state.lecture_data
    if not lec:
        st.info("Upload and process a lecture from the sidebar to view extracted content.")
    else:
        modality = str(lec.get("modality", "")).lower()
        spans = lec.get("spans", [])
        if modality in ("audio", "video"):
            render_audio_sync(
                media_bytes=st.session_state.media_bytes,
                media_format=st.session_state.media_mime,
                spans=spans,
            )
        else:
            render_pdf_evidence(spans=spans, highlighted_ids=st.session_state.cited_spans)

# Tab 2: Adaptive RAG Chat & Full Summarization
with tab_tutor:
    lec = st.session_state.lecture_data
    lecture_id = lec.get("lecture_id", "default") if lec else "default"

    col_title, col_sum = st.columns([3, 1])
    with col_title:
        st.subheader("Grounded Lecture Q&A")
    with col_sum:
        if st.button("Summarize Full Lecture", use_container_width=True):
            with st.spinner("Generating map-reduce summary..."):
                try:
                    res = requests.get(
                        f"{API_BASE_URL}/rag/summarize",
                        params={"lecture_id": lecture_id},
                        timeout=120,
                    )
                    res.raise_for_status()
                    payload = res.json()
                    st.session_state.chat_history.append(
                        {"role": "user", "content": "Summarize the full lecture."}
                    )
                    st.session_state.chat_history.append(
                        {
                            "role": "assistant",
                            "content": payload.get("answer", ""),
                            "meta": f"Route: {payload.get('route')} | Verified: {payload.get('verified')} | Cached: {payload.get('cached')}",
                        }
                    )
                except Exception as exc:
                    st.error(f"Summarization failed: {exc}")

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("meta"):
                st.caption(msg["meta"])

    user_prompt = st.chat_input("Ask a question about the lecture...")
    if user_prompt:
        st.session_state.chat_history.append({"role": "user", "content": user_prompt})
        with st.chat_message("user"):
            st.markdown(user_prompt)

        with st.chat_message("assistant"):
            with st.spinner("Retrieving evidence and verifying answer..."):
                try:
                    res = requests.post(
                        f"{API_BASE_URL}/rag/chat",
                        json={"question": user_prompt, "lecture_id": lecture_id},
                        timeout=120,
                    )
                    res.raise_for_status()
                    payload = res.json()
                    answer = payload.get("answer", "")
                    sources = payload.get("sources", [])
                    meta = (
                        f"Route: {payload.get('route')} | "
                        f"Verified: {payload.get('verified')} | "
                        f"Sources: {sources} | "
                        f"Cached: {payload.get('cached')}"
                    )

                    st.markdown(answer)
                    st.caption(meta)

                    st.session_state.cited_spans = [str(s) for s in sources if s != "all"]
                    st.session_state.chat_history.append(
                        {"role": "assistant", "content": answer, "meta": meta}
                    )
                except Exception as exc:
                    st.error(f"Query failed: {exc}")

# Tab 3: Bloom Assessment, BKT Mastery & Misconception Diagnostics
with tab_quiz:
    lec = st.session_state.lecture_data
    if not lec:
        st.info("Upload a lecture first to generate concept assessments.")
    else:
        concepts = lec.get("concepts", [])
        concept_options = {c["name_en"]: c["concept_id"] for c in concepts} if concepts else {"General Lecture Concept": None}

        c_col1, c_col2, c_col3 = st.columns([2, 1, 1])
        with c_col1:
            selected_name = st.selectbox("Target Concept", list(concept_options.keys()))
        with c_col2:
            include_essay = st.checkbox("Include Essay Question", value=True)
        with c_col3:
            st.write("")
            if st.button("Generate Assessment", type="primary", use_container_width=True):
                with st.spinner("Generating Bloom-aligned questions..."):
                    try:
                        res = requests.post(
                            f"{API_BASE_URL}/pedagogy/generate-quiz",
                            json={
                                "lecture_id": lec["lecture_id"],
                                "concept_id": concept_options[selected_name],
                                "include_essay": include_essay,
                                "questions_per_bloom_level": 1,
                            },
                            timeout=120,
                        )
                        res.raise_for_status()
                        st.session_state.assessment = res.json()
                        st.session_state.quiz_feedback = {}
                        st.session_state.essay_feedback = None
                    except Exception as exc:
                        st.error(f"Quiz generation failed: {exc}")

        assessment = st.session_state.assessment
        if assessment:
            st.divider()
            st.subheader(f"Assessment: {assessment.get('concept_name_en')}")

            mcqs_by_bloom = assessment.get("mcqs_by_bloom", {})
            for bloom_level, questions in mcqs_by_bloom.items():
                for q in questions:
                    item_id = q["item_id"]
                    st.markdown(f"**[{bloom_level.upper()}] {q['question_text']}**")
                    options_map = {f"{opt['option_id']}: {opt['text']}": opt["option_id"] for opt in q["options"]}
                    choice_label = st.radio(
                        "Select an answer:",
                        list(options_map.keys()),
                        key=f"radio_{item_id}",
                        label_visibility="collapsed",
                    )

                    if st.button("Submit Answer", key=f"btn_{item_id}"):
                        try:
                            sub_res = requests.post(
                                f"{API_BASE_URL}/pedagogy/submit-mcq",
                                json={
                                    "student_id": student_id,
                                    "question": q,
                                    "selected_option_id": options_map[choice_label],
                                },
                                timeout=60,
                            )
                            sub_res.raise_for_status()
                            st.session_state.quiz_feedback[item_id] = sub_res.json()
                        except Exception as exc:
                            st.error(f"Submission failed: {exc}")

                    if item_id in st.session_state.quiz_feedback:
                        fb = st.session_state.quiz_feedback[item_id]
                        if fb["is_correct"]:
                            st.success(
                                f"Correct | Mastery: {fb['previous_mastery']:.2f} -> {fb['updated_mastery']:.2f} ({fb['mastery_level']})"
                            )
                        else:
                            st.error(
                                f"Incorrect (Correct: {fb['correct_option_id']}) | Mastery: {fb['previous_mastery']:.2f} -> {fb['updated_mastery']:.2f}"
                            )
                            if fb.get("misconception_id"):
                                st.warning(f"Diagnosed Misconception [{fb['misconception_id']}]: {fb.get('misconception_explanation')}")
                    st.divider()

            essays = assessment.get("essay_questions", [])
            for eq in essays:
                st.markdown(f"**[ESSAY - {eq.get('bloom_level', 'ANALYZE').upper()}] {eq['question_text']}**")
                essay_ans = st.text_area("Your response:", key=f"essay_txt_{eq['item_id']}", height=140)
                if st.button("Evaluate Essay", key=f"essay_btn_{eq['item_id']}"):
                    with st.spinner("Evaluating response against rubric..."):
                        try:
                            e_res = requests.post(
                                f"{API_BASE_URL}/pedagogy/submit-essay",
                                json={
                                    "student_id": student_id,
                                    "question": eq,
                                    "student_answer": essay_ans,
                                },
                                timeout=90,
                            )
                            e_res.raise_for_status()
                            st.session_state.essay_feedback = e_res.json()
                        except Exception as exc:
                            st.error(f"Essay evaluation failed: {exc}")

                if st.session_state.essay_feedback:
                    efb = st.session_state.essay_feedback
                    ev = efb["evaluation"]
                    st.info(
                        f"Score: {ev['score_percentage']:.1f}% | Updated Mastery: {efb['updated_mastery']:.2f} ({efb['mastery_level']})"
                    )
                    st.write(ev.get("feedback", ""))

# Tab 4: BKT & FSRS Student Dashboard
with tab_dashboard:
    st.subheader(f"Learning Analytics for {student_id}")
    if st.button("Refresh Analytics"):
        pass

    try:
        dash_res = requests.get(f"{API_BASE_URL}/pedagogy/dashboard/{student_id}", timeout=30)
        dash_res.raise_for_status()
        dash = dash_res.json()

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Tracked Concepts", dash["total_concepts_tracked"])
        m2.metric("Mastered", dash["mastered_count"])
        m3.metric("Average Mastery", f"{dash['average_mastery'] * 100:.1f}%")
        m4.metric("Due Reviews (FSRS)", len(dash["due_reviews"]))

        col_left, col_right = st.columns(2)
        with col_left:
            st.markdown("#### Weak Concepts (Mastery < 50%)")
            if dash["weak_concepts"]:
                for wc in dash["weak_concepts"]:
                    st.warning(f"{wc['concept_id']} — Mastery: {wc['bkt_p_mastery']:.2f}")
            else:
                st.success("No weak concepts detected.")

        with col_right:
            st.markdown("#### Due Spaced Repetition Reviews")
            if dash["due_reviews"]:
                for dr in dash["due_reviews"]:
                    st.info(f"{dr['concept_id']} — Due: {dr.get('next_review_due', 'Now')}")
            else:
                st.success("All scheduled reviews are up to date.")

        if dash.get("diagnosed_misconceptions_summary"):
            st.markdown("#### Diagnosed Misconceptions")
            st.json(dash["diagnosed_misconceptions_summary"])

    except Exception as exc:
        st.warning(f"Connect the backend server to load student analytics ({exc}).")