import base64
import html as html_lib
import os


def get_logo_base64(light=True):
    """Return base64-encoded PNG string for Factify logo, or empty string if missing."""
    filename = "logo_light.png" if light else "logo.png"
    logo_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "assets",
        filename,
    )
    if os.path.exists(logo_path):
        with open(logo_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    return ""


def render_branding():
    """Brand section for sidebar with Factify detective logo."""
    b64 = get_logo_base64(light=True)
    img_html = (
        f'<img src="data:image/png;base64,{b64}" alt="Factify Logo" '
        'style="width:36px; height:36px; object-fit:contain; flex-shrink:0;" />'
        if b64
        else '<span style="font-size:24px;">🔍</span>'
    )
    return (
        '<div class="brand-container" style="display:flex; align-items:center; gap:12px;">'
        f'{img_html}'
        '<div>'
        '<div class="brand-name">Factify</div>'
        '<div class="brand-tagline">AI-Powered Fact Verification</div>'
        '</div>'
        '</div>'
    )


def render_api_status(api_key):
    """Show API connection status dot."""
    if api_key and len(api_key.strip()) > 5:
        return (
            '<div class="api-status">'
            '<span class="api-dot api-dot-ok"></span>'
            '<span class="api-status-text api-status-text-ok">API Connected</span>'
            '</div>'
        )
    return (
        '<div class="api-status">'
        '<span class="api-dot api-dot-err"></span>'
        '<span class="api-status-text api-status-text-err">API Key Missing</span>'
        '</div>'
    )


def render_kpi_row(analysis_result):
    """Render 4 dark Bento KPI cards: Total Claims, Supported, Contradicted, Mixed / Opinions."""
    total = analysis_result.get("total_claims", 0)
    supported = analysis_result.get("supported_count", 0)
    contradicted = analysis_result.get("contradicted_count", 0)
    mixed = analysis_result.get("mixed_count", 0)
    insufficient = analysis_result.get("insufficient_count", 0)
    opinion = analysis_result.get("opinion_count", 0)

    mixed_opinions = mixed + insufficient + opinion

    def _pct(val):
        return f"{round((val / total) * 100)}%" if total else "0%"

    cards = [
        ("Total Claims", total, "100% Extracted", "kpi-pill-total"),
        ("Supported", supported, f"{_pct(supported)} Verified", "kpi-pill-supported"),
        ("Contradicted", contradicted, f"{_pct(contradicted)} Refuted", "kpi-pill-contradicted"),
        ("Mixed / Opinions", mixed_opinions, f"{_pct(mixed_opinions)} Nuanced", "kpi-pill-mixed"),
    ]

    inner = ""
    for label, value, pill_text, pill_cls in cards:
        inner += (
            '<div class="kpi-card">'
            '<div class="kpi-top">'
            f'<span class="kpi-label">{html_lib.escape(label)}</span>'
            f'<span class="kpi-pill {pill_cls}">{html_lib.escape(pill_text)}</span>'
            '</div>'
            f'<div class="kpi-value">{value}</div>'
            '</div>'
        )

    return f'<div class="kpi-row">{inner}</div>'


def get_verdict_class(verdict):
    """Map a verdict string to a CSS class."""
    mapping = {
        "Supported": "verdict-supported",
        "Contradicted": "verdict-contradicted",
        "Mixed Evidence": "verdict-mixed",
        "Insufficient Evidence": "verdict-insufficient",
        "Opinion / Hypothesis": "verdict-opinion",
    }
    return mapping.get(verdict, "verdict-insufficient")


def get_verdict_color(verdict):
    """Map a verdict string to a hex colour."""
    mapping = {
        "Supported": "#059669",
        "Contradicted": "#DC2626",
        "Mixed Evidence": "#D97706",
        "Insufficient Evidence": "#64748B",
        "Opinion / Hypothesis": "#4F46E5",
    }
    return mapping.get(verdict, "#64748B")


def get_verdict_border_color(verdict):
    """Map a verdict string to a left-border hex colour."""
    mapping = {
        "Supported": "#059669",
        "Contradicted": "#DC2626",
        "Mixed Evidence": "#D97706",
        "Insufficient Evidence": "#64748B",
        "Opinion / Hypothesis": "#4F46E5",
    }
    return mapping.get(verdict, "#64748B")


def render_claim_card(index, claim):
    """Render a single claim card with optional evidence details."""
    claim_text = html_lib.escape(claim.get("claim_text", ""))
    statement_type = claim.get("statement_type", "")
    verdict = claim.get("verdict", "Insufficient Evidence")
    explanation = html_lib.escape(claim.get("explanation", ""))
    sources = claim.get("sources", []) or []
    evidence_mapping = claim.get("evidence_mapping", []) or []

    border_color = get_verdict_border_color(verdict)
    verdict_class = get_verdict_class(verdict)
    escaped_verdict = html_lib.escape(verdict)

    evidence_html = ""
    if sources:
        items_html = ""
        for src_idx, source in enumerate(sources):
            url = html_lib.escape(source.get("url", "#"))
            title = html_lib.escape(source.get("title", "Untitled"))
            domain = html_lib.escape(source.get("domain", ""))
            snippet = html_lib.escape(source.get("snippet", ""))

            # Determine stance from evidence_mapping (by source_index) or source dict
            stance = source.get("stance", "Neutral") or "Neutral"
            relevance_note = source.get("relevance_note", "") or ""
            if isinstance(evidence_mapping, list):
                matched = next(
                    (
                        em for em in evidence_mapping
                        if isinstance(em, dict) and em.get("source_index") == src_idx
                    ),
                    None,
                )
                if matched is None and src_idx < len(evidence_mapping) and isinstance(evidence_mapping[src_idx], dict):
                    matched = evidence_mapping[src_idx]
                if matched:
                    stance = matched.get("stance", stance) or "Neutral"
                    relevance_note = matched.get("relevance_note", relevance_note) or ""

            escaped_stance = html_lib.escape(stance)
            stance_lower = html_lib.escape(stance.lower())

            note_html = ""
            if relevance_note:
                note_html = f'<div class="evidence-note">{html_lib.escape(relevance_note)}</div>'

            items_html += (
                '<div class="evidence-item">'
                f'<a href="{url}" target="_blank" class="evidence-title">{title}</a>'
                '<div class="evidence-meta">'
                f'<span class="evidence-domain">{domain}</span>'
                f'<span class="stance-tag stance-{stance_lower}">{escaped_stance}</span>'
                '</div>'
                f'<div class="evidence-snippet">{snippet}</div>'
                f'{note_html}'
                '</div>'
            )

        evidence_html = (
            '<details class="evidence-section">'
            f'<summary>View Evidence ({len(sources)} sources)</summary>'
            f'<div class="evidence-list">{items_html}</div>'
            '</details>'
        )

    return (
        f'<div class="claim-card" style="border-left: 4px solid {border_color};">'
        '<div class="claim-header">'
        f'<span class="claim-number">Claim {index + 1:02d}</span>'
        f'<span class="verdict-badge {verdict_class}">{escaped_verdict}</span>'
        '</div>'
        f'<div class="claim-text">{claim_text}</div>'
        f'<div class="claim-explanation">{explanation}</div>'
        f'{evidence_html}'
        '</div>'
    )


def render_progress_indicator(current_step):
    """Render a multi-step progress indicator.

    Parameters
    ----------
    current_step : int
        0-based index of the currently active step.
    """
    steps = [
        "Extracting claims",
        "Retrieving evidence",
        "Evaluating sources",
        "Saving to database",
    ]

    inner = ""
    for i, step_label in enumerate(steps):
        if i < current_step:
            state_cls = "step-done"
            icon = "✓"
        elif i == current_step:
            state_cls = "step-active"
            icon = f"{i + 1}"
        else:
            state_cls = "step-pending"
            icon = f"{i + 1}"

        inner += (
            f'<div class="progress-step {state_cls}">'
            f'<div class="progress-step-circle">{icon}</div>'
            f'<span class="progress-step-label">{html_lib.escape(step_label)}</span>'
            '</div>'
        )
        if i < len(steps) - 1:
            line_cls = "progress-line progress-line-done" if i < current_step else "progress-line"
            inner += f'<div class="{line_cls}"></div>'

    return f'<div class="progress-container">{inner}</div>'


def render_analytics_dark_card(analysis_result):
    """Dark-themed card showing evidence analytics summary with mini-bars."""
    total = analysis_result.get("total_claims", 0) or 1  # avoid division by zero

    verdict_types = [
        ("Supported", analysis_result.get("supported_count", 0), "#059669"),
        ("Contradicted", analysis_result.get("contradicted_count", 0), "#DC2626"),
        ("Mixed Evidence", analysis_result.get("mixed_count", 0), "#D97706"),
        ("Insufficient Evidence", analysis_result.get("insufficient_count", 0), "#64748B"),
        ("Opinion / Hypothesis", analysis_result.get("opinion_count", 0), "#4F46E5"),
    ]

    rows_html = ""
    for label, count, color in verdict_types:
        pct = round((count / total) * 100) if total else 0
        rows_html += (
            '<div class="analytics-row">'
            f'<span class="analytics-label">{html_lib.escape(label)}</span>'
            '<div class="analytics-bar-track">'
            f'<span class="analytics-bar" style="width:{pct}%; background:{color};"></span>'
            '</div>'
            f'<span class="analytics-count">{count}</span>'
            '</div>'
        )

    return (
        '<div class="dark-card">'
        '<h3 style="color:white; margin-bottom:16px;">📊 Evidence Analytics</h3>'
        f'<div class="analytics-grid">{rows_html}</div>'
        '</div>'
    )


def render_media_preview_card(title, source_type, content_preview):
    """Dark card showing media info with a short content excerpt."""
    escaped_title = html_lib.escape(title or "")
    escaped_type = html_lib.escape(source_type or "")
    preview_text = html_lib.escape((content_preview or "")[:240])
    if len(content_preview or "") > 240:
        preview_text += "..."

    return (
        '<div class="dark-card" style="height:100%;">'
        '<h3 style="color:white; margin-bottom:10px;">📄 Media Preview</h3>'
        f'<div class="media-type-pill">{escaped_type.upper()}</div>'
        f'<div style="color:white; font-weight:600; font-size:15px; margin:10px 0 10px 0;">{escaped_title}</div>'
        f'<div style="color:#9CA3AF; font-size:13px; line-height:1.6;">{preview_text}</div>'
        '</div>'
    )


def render_disclaimer():
    """Render a disclaimer notice."""
    return (
        '<div class="disclaimer">'
        '⚠️ AI-assisted evidence summary; verify critical claims directly via cited sources.'
        '</div>'
    )


def get_sample_text():
    """Return a sample paragraph (~200 words) about Vitamin C and the common cold."""
    return (
        "Vitamin C, also known as ascorbic acid, has been one of the most widely "
        "studied nutrients in relation to immune health. First isolated in 1928 by "
        "Hungarian biochemist Albert Szent-Györgyi, vitamin C is a water-soluble "
        "vitamin found abundantly in citrus fruits, strawberries, and bell peppers. "
        "Regular vitamin C supplementation reduces the duration of colds by "
        "approximately 8% in adults and 14% in children, according to a comprehensive "
        "Cochrane systematic review. Despite popular belief, taking megadoses of "
        "vitamin C can completely prevent the common cold — a claim that has been "
        "repeatedly contradicted by clinical research. The recommended daily allowance "
        "of vitamin C for most adults is 65 to 90 milligrams per day, with an upper "
        "limit of 2,000 milligrams. Vitamin C is probably the single most important "
        "nutrient for maintaining immune health, though this view remains debated "
        "among nutritionists. Future research may uncover additional mechanisms by "
        "which vitamin C modulates immune response pathways, potentially leading to "
        "more targeted supplementation strategies."
    )
