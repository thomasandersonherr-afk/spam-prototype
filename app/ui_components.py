from __future__ import annotations

from html import escape
from typing import Any

import streamlit as st


STATUS_TONES = {
    "approved": "success",
    "success": "success",
    "mapped": "success",
    "pending": "warning",
    "candidate": "warning",
    "conflict": "danger",
    "denied": "danger",
    "error": "danger",
    "unmapped": "muted",
    "deprecated": "muted",
}


def apply_global_style() -> None:
    st.markdown(
        """
        <style>
        :root {
          --spam-bg: #07111f;
          --spam-surface: #0c1728;
          --spam-panel: #111e32;
          --spam-panel-2: #16243a;
          --spam-border: #263a56;
          --spam-text: #e7edf6;
          --spam-muted: #91a4bc;
          --spam-cyan: #5dd6ff;
          --spam-blue: #4d8dff;
          --spam-amber: #f6b44b;
          --spam-green: #59d98e;
          --spam-red: #ff6b73;
        }
        .stApp {
          background:
            radial-gradient(circle at top left, rgba(43, 106, 177, 0.16), transparent 34rem),
            linear-gradient(180deg, #081422 0%, #060d18 100%);
          color: var(--spam-text);
        }
        [data-testid="stSidebar"] {
          background: linear-gradient(180deg, #07111f 0%, #0b1524 100%);
          border-right: 1px solid var(--spam-border);
        }
        [data-testid="stSidebar"] * { color: var(--spam-text); }
        .block-container {
          padding-top: 1.25rem;
          padding-bottom: 2rem;
          max-width: 1600px;
        }
        div[data-testid="stVerticalBlock"] { gap: 0.75rem; }
        div[data-testid="stDataFrame"] {
          border: 1px solid var(--spam-border);
          border-radius: 10px;
          overflow: hidden;
        }
        div[data-testid="stMetric"] {
          background: linear-gradient(180deg, rgba(22, 36, 58, 0.96), rgba(13, 25, 42, 0.96));
          border: 1px solid var(--spam-border);
          border-radius: 10px;
          padding: 0.8rem 0.9rem;
        }
        .stButton > button, .stFormSubmitButton > button {
          border-radius: 8px;
          border: 1px solid #35648d;
          background: linear-gradient(180deg, #1e4f78, #16395b);
          color: #eef7ff;
          font-weight: 650;
        }
        .stButton > button:hover, .stFormSubmitButton > button:hover {
          border-color: var(--spam-cyan);
          color: white;
        }
        .spam-page-header {
          border: 1px solid var(--spam-border);
          border-radius: 12px;
          padding: 1rem 1.1rem;
          background: linear-gradient(135deg, rgba(17, 30, 50, 0.98), rgba(9, 18, 32, 0.98));
          margin-bottom: 0.75rem;
        }
        .spam-eyebrow {
          color: var(--spam-cyan);
          text-transform: uppercase;
          font-size: 0.72rem;
          letter-spacing: 0.08em;
          font-weight: 800;
          margin-bottom: 0.2rem;
        }
        .spam-page-title {
          color: var(--spam-text);
          font-size: 1.55rem;
          font-weight: 800;
          margin: 0;
        }
        .spam-page-subtitle {
          color: var(--spam-muted);
          margin-top: 0.25rem;
          font-size: 0.94rem;
        }
        .spam-section {
          color: var(--spam-text);
          font-size: 1.02rem;
          font-weight: 800;
          margin: 0.6rem 0 0.15rem;
        }
        .spam-section-sub {
          color: var(--spam-muted);
          font-size: 0.88rem;
          margin-bottom: 0.45rem;
        }
        .spam-card {
          background: linear-gradient(180deg, rgba(17, 30, 50, 0.96), rgba(11, 22, 38, 0.96));
          border: 1px solid var(--spam-border);
          border-radius: 10px;
          padding: 0.85rem 0.95rem;
          margin: 0.35rem 0;
          box-shadow: 0 12px 30px rgba(0, 0, 0, 0.18);
        }
        .spam-card.subdued { opacity: 0.68; }
        .spam-card.conflict { border-color: rgba(246, 180, 75, 0.85); box-shadow: 0 0 0 1px rgba(246, 180, 75, 0.25); }
        .spam-card-title {
          color: var(--spam-text);
          font-weight: 800;
          font-size: 0.98rem;
          margin-bottom: 0.25rem;
        }
        .spam-card-meta {
          color: var(--spam-muted);
          font-size: 0.82rem;
        }
        .spam-gridline {
          display: flex;
          gap: 0.5rem;
          flex-wrap: wrap;
          align-items: center;
        }
        .spam-badge {
          display: inline-flex;
          align-items: center;
          border-radius: 999px;
          padding: 0.16rem 0.48rem;
          font-size: 0.72rem;
          font-weight: 800;
          text-transform: uppercase;
          border: 1px solid rgba(145, 164, 188, 0.28);
          background: rgba(145, 164, 188, 0.13);
          color: #c8d5e6;
          white-space: nowrap;
        }
        .spam-badge.success { color: var(--spam-green); border-color: rgba(89, 217, 142, 0.42); background: rgba(89, 217, 142, 0.12); }
        .spam-badge.warning { color: var(--spam-amber); border-color: rgba(246, 180, 75, 0.5); background: rgba(246, 180, 75, 0.13); }
        .spam-badge.danger { color: var(--spam-red); border-color: rgba(255, 107, 115, 0.48); background: rgba(255, 107, 115, 0.12); }
        .spam-badge.info { color: var(--spam-cyan); border-color: rgba(93, 214, 255, 0.42); background: rgba(93, 214, 255, 0.12); }
        .spam-badge.muted { color: var(--spam-muted); }
        .spam-callout {
          border-radius: 10px;
          border: 1px solid var(--spam-border);
          background: rgba(17, 30, 50, 0.82);
          padding: 0.7rem 0.85rem;
          color: var(--spam-text);
          margin: 0.4rem 0;
        }
        .spam-callout.warning { border-color: rgba(246, 180, 75, 0.52); background: rgba(246, 180, 75, 0.11); }
        .spam-callout.error { border-color: rgba(255, 107, 115, 0.5); background: rgba(255, 107, 115, 0.1); }
        .spam-callout.success { border-color: rgba(89, 217, 142, 0.45); background: rgba(89, 217, 142, 0.1); }
        .spam-pipeline {
          display: flex;
          gap: 0.45rem;
          flex-wrap: wrap;
          align-items: center;
          padding: 0.75rem;
          border: 1px solid var(--spam-border);
          border-radius: 10px;
          background: rgba(12, 23, 40, 0.9);
        }
        .spam-pipeline-step {
          padding: 0.35rem 0.55rem;
          border-radius: 8px;
          background: rgba(93, 214, 255, 0.1);
          border: 1px solid rgba(93, 214, 255, 0.25);
          color: var(--spam-text);
          font-weight: 700;
          font-size: 0.84rem;
        }
        .spam-arrow { color: var(--spam-muted); font-weight: 800; }
        .spam-sidebar-brand {
          padding: 0.45rem 0.2rem 0.6rem;
        }
        .spam-sidebar-title {
          font-size: 1.35rem;
          font-weight: 900;
          color: var(--spam-text);
        }
        .spam-sidebar-subtitle {
          color: var(--spam-muted);
          font-size: 0.78rem;
          line-height: 1.25;
        }
        .spam-sidebar-section {
          color: var(--spam-cyan);
          font-size: 0.72rem;
          font-weight: 900;
          text-transform: uppercase;
          letter-spacing: 0.08em;
          margin-top: 0.8rem;
        }
        .spam-env-pill {
          border: 1px solid rgba(93, 214, 255, 0.42);
          background: rgba(93, 214, 255, 0.1);
          color: var(--spam-cyan);
          border-radius: 999px;
          padding: 0.3rem 0.55rem;
          font-size: 0.68rem;
          font-weight: 900;
          display: inline-block;
          margin: 0.4rem 0 0.6rem;
        }
        .spam-report-viewer {
          background: #07101c;
          border: 1px solid var(--spam-border);
          border-radius: 10px;
          padding: 0.9rem;
          color: #d8e3f0;
          font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
          font-size: 0.86rem;
          white-space: pre-wrap;
          line-height: 1.45;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def page_header(title: str, subtitle: str = "", eyebrow: str = "SPAM Prototype") -> None:
    st.markdown(
        f"""
        <div class="spam-page-header">
          <div class="spam-eyebrow">{escape(eyebrow)}</div>
          <div class="spam-page-title">{escape(title)}</div>
          <div class="spam-page-subtitle">{escape(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_header(title: str, subtitle: str = "") -> None:
    st.markdown(
        f"""
        <div class="spam-section">{escape(title)}</div>
        <div class="spam-section-sub">{escape(subtitle)}</div>
        """,
        unsafe_allow_html=True,
    )


def badge(label: Any, tone: str | None = None) -> str:
    text = str(label)
    css_tone = tone or STATUS_TONES.get(text.lower(), "info")
    return f'<span class="spam-badge {css_tone}">{escape(text)}</span>'


def metric_card(column, label: str, value: Any, caption: str = "", tone: str = "info") -> None:
    column.markdown(
        f"""
        <div class="spam-card">
          <div class="spam-card-meta">{escape(label)}</div>
          <div style="font-size:1.45rem;font-weight:900;color:#e7edf6;">{escape(str(value))}</div>
          <div class="spam-card-meta">{escape(caption)}</div>
          <div style="margin-top:.35rem;">{badge(tone, tone)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def callout(message: str, tone: str = "info") -> None:
    st.markdown(
        f'<div class="spam-callout {escape(tone)}">{escape(message)}</div>',
        unsafe_allow_html=True,
    )


def card(title: str, body: str = "", meta: str = "", badges: list[str] | None = None, subdued: bool = False, conflict: bool = False) -> None:
    classes = ["spam-card"]
    if subdued:
        classes.append("subdued")
    if conflict:
        classes.append("conflict")
    badge_html = " ".join(badges or [])
    st.markdown(
        f"""
        <div class="{' '.join(classes)}">
          <div class="spam-gridline">
            <div class="spam-card-title">{escape(title)}</div>
            {badge_html}
          </div>
          <div class="spam-card-meta">{escape(meta)}</div>
          <div style="margin-top:.45rem;color:#dbe6f4;font-size:.9rem;">{escape(body)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def object_summary_card(name: str, object_id: str, object_type: str, updated_at: Any, source_count: int, relationship_count: int) -> None:
    st.markdown(
        f"""
        <div class="spam-card">
          <div class="spam-gridline">
            <div class="spam-card-title">{escape(name)}</div>
            {badge(object_type, "info")}
          </div>
          <div class="spam-card-meta">ID: {escape(object_id)}</div>
          <div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.6rem;margin-top:.7rem;">
            <div>{badge("Updated", "muted")}<br><span class="spam-card-meta">{escape(str(updated_at))}</span></div>
            <div>{badge("Sources", "info")}<br><b>{source_count}</b></div>
            <div>{badge("Relationships", "info")}<br><b>{relationship_count}</b></div>
            <div>{badge("Store", "success")}<br><span class="spam-card-meta">Mock Intelbook</span></div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def pipeline_strip(steps: list[str]) -> None:
    chunks = []
    for index, step in enumerate(steps):
        chunks.append(f'<span class="spam-pipeline-step">{escape(step)}</span>')
        if index < len(steps) - 1:
            chunks.append('<span class="spam-arrow">-&gt;</span>')
    st.markdown(f'<div class="spam-pipeline">{"".join(chunks)}</div>', unsafe_allow_html=True)


def report_viewer(text: str) -> None:
    st.markdown(f'<div class="spam-report-viewer">{escape(text)}</div>', unsafe_allow_html=True)
