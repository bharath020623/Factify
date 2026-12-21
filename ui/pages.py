import streamlit as st
import plotly.graph_objects as go
import pandas as pd
import os
import json
import io
import bcrypt
from database.db import (
    create_user, get_user_by_username, insert_media, insert_claim,
    insert_source, insert_evidence, insert_analysis_result,
    get_all_analyses, get_analysis_detail, get_table_data
)
from core.input_handler import extract_youtube_id, get_youtube_transcript, process_uploaded_file
from core.claim_extractor import extract_claims
from core.verifier import run_full_verification
from ui.components import (
    render_kpi_row, render_claim_card, get_verdict_color,
    render_progress_indicator, render_analytics_dark_card,
    render_media_preview_card, get_sample_text
)


def render_auth_page():
    """Render the authentication page with Sign In, Sign Up, and Guest tabs."""
    _, center_col, _ = st.columns([1, 2, 1])

    with center_col:
        st.markdown(
            """
            <div style="text-align:center; padding: 40px 0 20px 0;">
                <h1 style="font-size:2.8rem; margin-bottom:4px;">🔍 TruthLens</h1>
                <p style="color:#6B7280; font-size:1.1rem;">
                    AI-Powered Fact Verification &amp; Media Analysis Platform
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        tab_signin, tab_signup, tab_guest = st.tabs(["Sign In", "Sign Up", "Guest"])

        # ── Sign In ──────────────────────────────────────────────
        with tab_signin:
            username = st.text_input("Username", key="signin_username")
            password = st.text_input("Password", type="password", key="signin_password")

            if st.button("Sign In", key="signin_btn", use_container_width=True):
                user = get_user_by_username(username.strip())
                stored_hash = user.get("password_hash", "") if user else ""
                if (
                    user
                    and stored_hash
                    and bcrypt.checkpw(
                        password.encode("utf-8"),
                        stored_hash.encode("utf-8"),
                    )
                ):
                    st.session_state.authenticated = True
                    st.session_state.user_id = user["user_id"]
                    st.session_state.username = user["username"]
                    st.rerun()
                else:
                    st.error("Invalid credentials")

        # ── Sign Up ──────────────────────────────────────────────
        with tab_signup:
            new_username = st.text_input("Username", key="signup_username")
            new_email = st.text_input("Email", key="signup_email")
            new_password = st.text_input("Password", type="password", key="signup_password")
            confirm_password = st.text_input(
                "Confirm Password", type="password", key="signup_confirm_password"
            )

            if st.button("Create Account", key="signup_btn", use_container_width=True):
                if not new_username.strip():
                    st.error("Username cannot be empty")
                elif new_password != confirm_password:
                    st.error("Passwords do not match")
                else:
                    hashed = bcrypt.hashpw(
                        new_password.encode("utf-8"), bcrypt.gensalt()
                    ).decode("utf-8")
                    try:
                        import sqlite3

                        user_id = create_user(new_username, new_email, hashed)
                        st.session_state.authenticated = True
                        st.session_state.user_id = user_id
                        st.session_state.username = new_username
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("Username already taken")

        # ── Guest ────────────────────────────────────────────────
        with tab_guest:
            st.markdown(
                """
                Continue as a guest to explore TruthLens without creating an account.  
                Guest analyses are saved locally but are **not** linked to a user profile.
                """
            )
            if st.button("Continue as Guest", key="guest_btn", use_container_width=True):
                st.session_state.authenticated = True
                st.session_state.user_id = None
                st.session_state.username = "Guest"
                st.rerun()


def render_analyze_page():
    """Render the main Analyze Media Bento-grid dashboard."""

    # ── Session-state defaults ───────────────────────────────────
    if "analysis_results" not in st.session_state:
        st.session_state.analysis_results = None
    if "sample_loaded" not in st.session_state:
        st.session_state.sample_loaded = False
    if "sample_text" not in st.session_state:
        st.session_state.sample_text = ""

    def _load_sample_demo():
        sample = get_sample_text()
        st.session_state["sample_loaded"] = True
        st.session_state["sample_text"] = sample
        st.session_state["analyze_input_mode"] = "Paste Text"
        st.session_state["text_content"] = sample
        st.session_state["text_title"] = "Sample: Vitamin C & Common Cold"

    def _run_pipeline(content, title, source_type, source_url):
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            st.error(
                "⚠️ GEMINI_API_KEY not found. Please set it in your .env file or environment variables."
            )
            return

        progress = st.empty()
        try:
            # Step 0 – Extracting claims
            progress.markdown(render_progress_indicator(0), unsafe_allow_html=True)
            claims = extract_claims(content, api_key)
            if not claims:
                progress.empty()
                st.warning("No claims could be extracted from the provided content.")
                return

            # Step 1 – Retrieving evidence & Step 2 – Evaluating sources
            progress.markdown(render_progress_indicator(1), unsafe_allow_html=True)
            results = run_full_verification(
                claims,
                api_key,
                progress_callback=lambda stage: progress.markdown(
                    render_progress_indicator(2 if stage == "evaluating" else 1),
                    unsafe_allow_html=True,
                ),
            )

            # Step 3 – Saving to database
            progress.markdown(render_progress_indicator(3), unsafe_allow_html=True)

            media_id = insert_media(
                user_id=st.session_state.user_id,
                title=title,
                source_type=source_type,
                source_url=source_url or None,
                raw_content=content,
            )

            supported_count = 0
            contradicted_count = 0
            mixed_count = 0
            insufficient_count = 0
            opinion_count = 0

            allowed_stances = {"Supporting", "Contradicting", "Neutral"}

            for result in results:
                verdict = result["verdict"]
                if verdict == "Supported":
                    supported_count += 1
                elif verdict == "Contradicted":
                    contradicted_count += 1
                elif verdict == "Mixed Evidence":
                    mixed_count += 1
                elif verdict == "Insufficient Evidence":
                    insufficient_count += 1
                elif verdict == "Opinion / Hypothesis":
                    opinion_count += 1

                claim_id = insert_claim(
                    media_id,
                    result["claim_text"],
                    result["statement_type"],
                    result["verdict"],
                    result["explanation"],
                    result.get("confidence_note", ""),
                )

                evidence_mapping = result.get("evidence_mapping", [])
                sources = result.get("sources", [])

                for idx, source in enumerate(sources):
                    source_id = insert_source(
                        source.get("title", ""),
                        source.get("url", ""),
                        source.get("domain", ""),
                        source.get("published_date", ""),
                        source.get("snippet", ""),
                    )
                    stance = "Neutral"
                    relevance_note = source.get("snippet", "")
                    if isinstance(evidence_mapping, list):
                        matched = next(
                            (
                                em for em in evidence_mapping
                                if isinstance(em, dict) and em.get("source_index") == idx
                            ),
                            None,
                        )
                        if matched is None and idx < len(evidence_mapping) and isinstance(evidence_mapping[idx], dict):
                            matched = evidence_mapping[idx]
                        if matched:
                            raw_stance = matched.get("stance", "Neutral")
                            stance = raw_stance if raw_stance in allowed_stances else "Neutral"
                            relevance_note = matched.get("relevance_note", relevance_note) or relevance_note
                    insert_evidence(claim_id, source_id, stance, relevance_note)

            total_claims = len(results)

            insert_analysis_result(
                media_id,
                total_claims,
                supported_count,
                contradicted_count,
                mixed_count,
                insufficient_count,
                opinion_count,
            )

            import time
            time.sleep(0.3)
            progress.empty()

            analysis_summary = {
                "total_claims": total_claims,
                "supported_count": supported_count,
                "contradicted_count": contradicted_count,
                "mixed_count": mixed_count,
                "insufficient_count": insufficient_count,
                "opinion_count": opinion_count,
            }

            st.session_state.analysis_results = {
                "results": results,
                "media_title": title,
                "source_type": source_type,
                "content": content,
                "analysis_summary": analysis_summary,
            }
            st.session_state.sample_loaded = False
            st.rerun()

        except Exception as e:
            progress.empty()
            st.error(f"Analysis failed: {str(e)}")

    # ── 2-Column Asymmetric Bento Input & Featured CTA Row ───────
    col_input, col_featured = st.columns([1.65, 1], gap="medium")

    with col_input:
        st.markdown(
            """
            <div class="bento-card" style="padding: 18px 22px 14px 22px; margin-bottom: 10px;">
                <div class="bento-card-header" style="margin-bottom: 4px;">
                    <span class="bento-card-title">✦ Media Input Studio</span>
                    <span class="bento-card-sub">Select source &amp; extract claims</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        input_mode = st.radio(
            "Input Mode",
            options=["Paste Text", "YouTube URL", "Upload .txt"],
            horizontal=True,
            label_visibility="collapsed",
            key="analyze_input_mode",
        )

        if input_mode == "Paste Text":
            title_input = st.text_input(
                "Analysis Title (optional)",
                key="text_title",
                placeholder="Enter a title for this analysis...",
            )
            text_input = st.text_area(
                "Paste article, post, or transcript text",
                height=165,
                key="text_content",
                placeholder="Paste statements, news excerpts, or a transcript here...",
            )
            if st.button(
                "🔬 Analyze Claims",
                type="primary",
                use_container_width=True,
                key="btn_analyze_text",
            ):
                if not text_input or not text_input.strip():
                    st.warning("Please paste some text to analyze.")
                else:
                    _run_pipeline(
                        content=text_input.strip(),
                        title=(title_input.strip() if title_input and title_input.strip() else "Untitled Text Analysis"),
                        source_type="text",
                        source_url="",
                    )

        elif input_mode == "YouTube URL":
            yt_title = st.text_input(
                "Analysis Title (optional)",
                key="yt_title",
                placeholder="Optional custom title for this YouTube video...",
            )
            url_input = st.text_input(
                "YouTube URL",
                key="yt_url",
                placeholder="https://www.youtube.com/watch?v=...",
            )
            if st.button(
                "🔬 Analyze Claims",
                type="primary",
                use_container_width=True,
                key="btn_analyze_yt",
            ):
                if not url_input or not url_input.strip():
                    st.warning("Please enter a YouTube URL.")
                else:
                    video_id = extract_youtube_id(url_input.strip())
                    if not video_id:
                        st.warning("Could not extract a valid YouTube video ID from that URL.")
                    else:
                        try:
                            with st.spinner("Fetching YouTube transcript..."):
                                yt_content = get_youtube_transcript(video_id)
                            _run_pipeline(
                                content=yt_content,
                                title=(yt_title.strip() if yt_title and yt_title.strip() else f"YouTube Video ({video_id})"),
                                source_type="youtube",
                                source_url=url_input.strip(),
                            )
                        except ValueError as ve:
                            st.error(str(ve))

        else:
            uploaded_file = st.file_uploader(
                "Upload a .txt transcript file",
                type=["txt"],
                key="file_upload",
            )
            if st.button(
                "🔬 Analyze Claims",
                type="primary",
                use_container_width=True,
                key="btn_analyze_file",
            ):
                if uploaded_file is None:
                    st.warning("Please upload a .txt file first.")
                else:
                    file_content = process_uploaded_file(uploaded_file)
                    if not file_content.strip():
                        st.warning("The uploaded file appears to be empty.")
                    else:
                        _run_pipeline(
                            content=file_content.strip(),
                            title=uploaded_file.name,
                            source_type="transcript",
                            source_url="",
                        )

    with col_featured:
        st.markdown(
            """
            <div class="featured-glow-card">
                <div class="auth-badge" style="margin-bottom:10px;">✦ Quick Demo</div>
                <div class="featured-glow-title">Decisions Powered by Evidence</div>
                <div class="featured-glow-copy">
                    Test the full extraction, DuckDuckGo + Wikipedia retrieval, and Gemini verification pipeline in one click with a curated nutrition transcript.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
        st.button(
            "✦ Load Sample Demo",
            use_container_width=True,
            key="btn_sample_demo",
            on_click=_load_sample_demo,
        )

    # ── Results Dashboard ────────────────────────────────────────
    if st.session_state.get("analysis_results"):
        data = st.session_state.analysis_results
        summary = data["analysis_summary"]
        results = data["results"]

        st.markdown(render_kpi_row(summary), unsafe_allow_html=True)

        # Full-width Verdict & Evidence Curve Card (Portfolio Performance style)
        st.markdown(
            """
            <div class="bento-card" style="padding: 20px 24px 10px 24px; margin-bottom: 18px;">
                <div class="bento-card-header" style="margin-bottom: 6px;">
                    <span class="bento-card-title">📈 Verdict &amp; Evidence Strength Curve</span>
                    <span class="bento-card-sub">Evidence coverage &amp; verification signal across extracted claims</span>
                </div>
            """,
            unsafe_allow_html=True,
        )

        verdict_score_map = {
            "Supported": 95,
            "Mixed Evidence": 60,
            "Opinion / Hypothesis": 45,
            "Insufficient Evidence": 30,
            "Contradicted": 18,
        }
        x_labels = [f"Claim {i + 1:02d}" for i in range(len(results))]
        y_values = []
        hover_texts = []
        for i, item in enumerate(results):
            v = item.get("verdict", "Insufficient Evidence")
            src_count = len(item.get("sources", []))
            base_score = verdict_score_map.get(v, 40)
            score = min(100, base_score + min(src_count, 3) * 2)
            y_values.append(score)
            hover_texts.append(
                f"<b>Claim {i + 1:02d}</b><br>Verdict: {v}<br>Sources: {src_count}"
            )

        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=x_labels,
                y=y_values,
                mode="lines+markers",
                line=dict(shape="spline", color="#C084FC", width=3),
                marker=dict(size=9, color="#E9D5FF", line=dict(width=2, color="#7C3AED")),
                fill="tozeroy",
                fillcolor="rgba(192, 132, 252, 0.16)",
                text=hover_texts,
                hovertemplate="%{text}<extra></extra>",
            )
        )
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            height=260,
            margin=dict(t=16, b=16, l=16, r=16),
            xaxis=dict(
                showgrid=False,
                tickfont=dict(color="#9CA3AF", size=12),
                zeroline=False,
            ),
            yaxis=dict(
                range=[0, 110],
                showgrid=True,
                gridcolor="rgba(255,255,255,0.06)",
                griddash="dot",
                tickfont=dict(color="#9CA3AF", size=11),
                zeroline=False,
            ),
            showlegend=False,
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown(
            "<h3 style='margin-top:8px; margin-bottom:14px;'>Detailed Claim Cards</h3>",
            unsafe_allow_html=True,
        )

        cols = st.columns(2, gap="medium")
        for i, claim in enumerate(results):
            with cols[i % 2]:
                st.markdown(render_claim_card(i, claim), unsafe_allow_html=True)


def _render_verdict_curve_card(results, title="📈 Verdict &amp; Evidence Strength Curve"):
    """Render a full-width dark Bento card with a smooth Plotly lavender spline curve."""
    st.markdown(
        f"""
        <div class="bento-card" style="padding: 20px 24px 10px 24px; margin-bottom: 18px;">
            <div class="bento-card-header" style="margin-bottom: 6px;">
                <span class="bento-card-title">{title}</span>
                <span class="bento-card-sub">Evidence coverage &amp; verification signal across extracted claims</span>
            </div>
        """,
        unsafe_allow_html=True,
    )

    verdict_score_map = {
        "Supported": 95,
        "Mixed Evidence": 60,
        "Opinion / Hypothesis": 45,
        "Insufficient Evidence": 30,
        "Contradicted": 18,
    }
    x_labels = [f"Claim {i + 1:02d}" for i in range(len(results))]
    y_values = []
    hover_texts = []
    for i, item in enumerate(results):
        v = item.get("verdict", "Insufficient Evidence")
        src_count = len(item.get("sources", []))
        base_score = verdict_score_map.get(v, 40)
        score = min(100, base_score + min(src_count, 3) * 2)
        y_values.append(score)
        hover_texts.append(
            f"<b>Claim {i + 1:02d}</b><br>Verdict: {v}<br>Sources: {src_count}"
        )

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x_labels,
            y=y_values,
            mode="lines+markers",
            line=dict(shape="spline", color="#C084FC", width=3),
            marker=dict(size=9, color="#E9D5FF", line=dict(width=2, color="#7C3AED")),
            fill="tozeroy",
            fillcolor="rgba(192, 132, 252, 0.16)",
            text=hover_texts,
            hovertemplate="%{text}<extra></extra>",
        )
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=260,
        margin=dict(t=16, b=16, l=16, r=16),
        xaxis=dict(
            showgrid=False,
            tickfont=dict(color="#9CA3AF", size=12),
            zeroline=False,
        ),
        yaxis=dict(
            range=[0, 110],
            showgrid=True,
            gridcolor="rgba(255,255,255,0.06)",
            griddash="dot",
            tickfont=dict(color="#9CA3AF", size=11),
            zeroline=False,
        ),
        showlegend=False,
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    st.markdown("</div>", unsafe_allow_html=True)


def render_history_page():
    """Render the dark obsidian & lavender-glass Analysis History page."""
    import html as html_lib

    st.markdown(
        """
        <div class="bento-card" style="padding: 18px 22px 14px 22px; margin-bottom: 14px;">
            <div class="bento-card-header" style="margin-bottom: 4px;">
                <span class="bento-card-title">📜 Analysis History</span>
                <span class="bento-card-sub">Search, filter, and reopen past verification reports</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_search, col_filter = st.columns([1.4, 1], gap="medium")
    with col_search:
        search_term = st.text_input(
            "Search Analyses",
            key="history_search",
            placeholder="Filter by title...",
            label_visibility="collapsed",
        )
    with col_filter:
        verdict_filter = st.radio(
            "Verdict Filter",
            options=["All", "Supported", "Contradicted", "Mixed"],
            horizontal=True,
            label_visibility="collapsed",
            key="history_verdict_filter",
        )

    analyses = get_all_analyses()

    if search_term:
        analyses = [
            a for a in analyses if search_term.lower() in a["title"].lower()
        ]

    if verdict_filter == "Supported":
        analyses = [a for a in analyses if (a.get("supported_count", 0) or 0) > 0]
    elif verdict_filter == "Contradicted":
        analyses = [a for a in analyses if (a.get("contradicted_count", 0) or 0) > 0]
    elif verdict_filter == "Mixed":
        analyses = [
            a for a in analyses
            if ((a.get("mixed_count", 0) or 0) + (a.get("insufficient_count", 0) or 0)) > 0
        ]

    if not analyses:
        st.info("No matching analyses found. Try clearing your filters or run a new analysis.")
        return

    if "selected_history_media_id" not in st.session_state:
        st.session_state.selected_history_media_id = None

    cols = st.columns(2, gap="medium")
    for idx, a in enumerate(analyses):
        media_id = a["media_id"]
        title_esc = html_lib.escape(a.get("title", "Untitled"))
        src_type = html_lib.escape((a.get("source_type") or "text").capitalize())
        created_at = html_lib.escape(str(a.get("created_at", "")))
        sup = a.get("supported_count", 0) or 0
        con = a.get("contradicted_count", 0) or 0
        mix = (a.get("mixed_count", 0) or 0) + (a.get("insufficient_count", 0) or 0)
        opn = a.get("opinion_count", 0) or 0
        tot = a.get("total_claims", 0) or 0

        with cols[idx % 2]:
            st.markdown(
                f"""
                <div class="history-card">
                    <div class="history-card-top">
                        <div class="history-card-title">{title_esc}</div>
                        <span class="media-type-pill">{src_type}</span>
                    </div>
                    <div class="history-card-meta">
                        <span>🕒 {created_at}</span>
                        <span>•</span>
                        <span>{tot} Claims</span>
                    </div>
                    <div class="history-pills-row">
                        <span class="verdict-badge verdict-supported">Supported: {sup}</span>
                        <span class="verdict-badge verdict-contradicted">Contradicted: {con}</span>
                        <span class="verdict-badge verdict-mixed">Mixed: {mix}</span>
                        <span class="verdict-badge verdict-opinion">Opinions: {opn}</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button(
                "✦ View Full Report",
                key=f"history_open_{media_id}",
                type="primary",
                use_container_width=True,
            ):
                st.session_state.selected_history_media_id = media_id
                st.rerun()

    selected_id = st.session_state.get("selected_history_media_id")
    matching = next((a for a in analyses if a["media_id"] == selected_id), None)
    if matching:
        detail = get_analysis_detail(selected_id)
        if detail:
            analysis_summary = {
                "total_claims": matching.get("total_claims", 0),
                "supported_count": matching.get("supported_count", 0),
                "contradicted_count": matching.get("contradicted_count", 0),
                "mixed_count": matching.get("mixed_count", 0),
                "insufficient_count": matching.get("insufficient_count", 0),
                "opinion_count": matching.get("opinion_count", 0),
            }

            st.markdown("---")
            st.markdown(
                f"<h3 style='margin-bottom:6px;'>Report: {html_lib.escape(matching.get('title', ''))}</h3>",
                unsafe_allow_html=True,
            )
            st.markdown(render_kpi_row(analysis_summary), unsafe_allow_html=True)

            claims_data = detail.get("claims", [])
            converted_claims = []
            for claim_detail in claims_data:
                ev_rows = claim_detail.get("evidence", [])
                sources = []
                evidence_mapping = []
                for idx_ev, ev in enumerate(ev_rows):
                    sources.append(
                        {
                            "title": ev.get("title", "Untitled"),
                            "url": ev.get("url", "#"),
                            "domain": ev.get("domain", ""),
                            "snippet": ev.get("snippet") or "",
                        }
                    )
                    evidence_mapping.append(
                        {
                            "source_index": idx_ev,
                            "stance": ev.get("stance", "Neutral"),
                            "relevance_note": ev.get("relevance_note", ""),
                        }
                    )
                converted_claims.append(
                    {
                        "claim_text": claim_detail.get("claim_text", ""),
                        "statement_type": claim_detail.get("statement_type", ""),
                        "verdict": claim_detail.get("verdict", ""),
                        "explanation": claim_detail.get("explanation", ""),
                        "confidence_note": claim_detail.get("confidence_note", ""),
                        "sources": sources,
                        "evidence_mapping": evidence_mapping,
                    }
                )

            if converted_claims:
                _render_verdict_curve_card(converted_claims)
                st.markdown(
                    "<h3 style='margin-top:8px; margin-bottom:14px;'>Saved Claim Breakdown</h3>",
                    unsafe_allow_html=True,
                )
                claim_cols = st.columns(2, gap="medium")
                for i, claim in enumerate(converted_claims):
                    with claim_cols[i % 2]:
                        st.markdown(
                            render_claim_card(i, claim), unsafe_allow_html=True
                        )


def render_explorer_page():
    """Render the dark obsidian & lavender-glass Database Explorer page."""
    import html as html_lib

    st.markdown(
        """
        <div class="bento-card" style="padding: 18px 22px 14px 22px; margin-bottom: 12px;">
            <div class="bento-card-header" style="margin-bottom: 4px;">
                <span class="bento-card-title">🗄️ Database Explorer</span>
                <span class="bento-card-sub">Live inspection of all 6 normalized SQLite tables (PRAGMA foreign_keys = ON)</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    table_names = [
        "Users",
        "Media",
        "Claims",
        "Sources",
        "Claim_Evidence",
        "Analysis_Results",
    ]
    tables_data = {name: get_table_data(name) for name in table_names}

    # 6-pill Schema Overview Bento Row
    kpi_html = ""
    for name in table_names:
        row_count = len(tables_data[name])
        kpi_html += (
            '<div class="schema-kpi-pill">'
            f'<div class="schema-kpi-name">{html_lib.escape(name)}</div>'
            f'<div class="schema-kpi-count">{row_count}</div>'
            '<div class="schema-kpi-sub">rows</div>'
            '</div>'
        )
    st.markdown(f'<div class="schema-kpi-grid">{kpi_html}</div>', unsafe_allow_html=True)

    # Interactive Table Viewer using clean pill tabs
    tabs = st.tabs(table_names)
    for tab, name in zip(tabs, table_names):
        with tab:
            st.dataframe(tables_data[name], width="stretch", hide_index=True)

    # Export Full Report Card
    st.markdown(
        """
        <div class="bento-card" style="padding: 18px 22px; margin-top: 18px; margin-bottom: 12px;">
            <div class="bento-card-header" style="margin-bottom: 2px;">
                <span class="bento-card-title">📥 Export Full Report</span>
                <span class="bento-card-sub">Download claims &amp; verification records for academic review</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    claims_df = tables_data["Claims"]
    full_report = {
        name: df.to_dict(orient="records") for name, df in tables_data.items()
    }

    col1, col2 = st.columns(2, gap="medium")
    with col1:
        csv_data = claims_df.to_csv(index=False)
        st.download_button(
            "✦ Export Full Report (CSV)",
            data=csv_data,
            file_name="factify_report.csv",
            mime="text/csv",
            type="primary",
            use_container_width=True,
        )
    with col2:
        json_data = json.dumps(full_report, indent=2, default=str)
        st.download_button(
            "✦ Export Full Report (JSON)",
            data=json_data,
            file_name="factify_full_report.json",
            mime="application/json",
            type="primary",
            use_container_width=True,
        )
