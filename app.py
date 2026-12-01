from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
from fpdf.errors import FPDFException

from crew import (
    apply_audience_objection,
    generate_shark_tank_panel,
    run_startup_crew,
    simulate_what_if_financials,
)
from tools.pdf_exporter import export_startup_report
from tools.ppt_exporter import export_startup_deck
from tools.voice_pitch import (
    build_elevator_pitch,
    synthesize_launch_briefing,
    synthesize_pitch_audio,
    transcribe_voice_idea,
)


ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"
MOCKUP_PATH = OUTPUTS / "product_mockup.png"
PDF_PATH = OUTPUTS / "startup_war_room_report.pdf"
PPT_PATH = OUTPUTS / "startup_war_room_deck.pptx"

st.set_page_config(
    page_title="Autonomous AI War Room",
    page_icon=":material/rocket_launch:",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.html(
    """
    <style>
    :root { color-scheme: dark; }
    .st-key-war-room-hero, .st-key-war-room-feed, .st-key-war-room-results {
        border: 1px solid rgba(0,245,212,.2);
        border-radius: 22px;
        background: linear-gradient(145deg, rgba(18,25,48,.84), rgba(8,13,29,.82));
        box-shadow: 0 0 34px rgba(0,245,212,.06), inset 0 1px rgba(255,255,255,.04);
        backdrop-filter: blur(18px);
        padding: 1.2rem 1.35rem;
    }
    .st-key-war-room-hero { padding: 1.5rem 1.8rem; }
    .st-key-war-room-feed { min-height: 600px; }
    .war-room-eyebrow { color:#FF9933; font-size:.72rem; font-weight:800; letter-spacing:.2em; text-transform:uppercase; }
    .war-room-title {
        font-size:clamp(2rem,4vw,3.55rem); line-height:1.04; font-weight:800;
        letter-spacing:-.055em; margin:.45rem 0 .65rem;
        background:linear-gradient(90deg,#fff,#00F5D4 54%,#FF9933);
        -webkit-background-clip:text; background-clip:text; color:transparent;
    }
    .war-room-subtitle { color:#aab8d2; max-width:800px; }
    .war-room-orbit { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:.65rem; margin-top:1.25rem; }
    .war-room-agent {
        border:1px solid rgba(148,163,184,.2); border-radius:14px; padding:.75rem .85rem;
        background:rgba(9,15,32,.78); color:#c8d3e8; font-size:.83rem;
        transition:all .25s ease;
    }
    .war-room-agent strong { display:block; color:#f5f7ff; font-size:.78rem; margin:.35rem 0 .15rem; }
    .war-room-agent.active { border-color:#00F5D4; box-shadow:0 0 18px rgba(0,245,212,.22); }
    .war-room-agent.done { border-color:rgba(16,185,129,.65); }
    .war-room-status { color:#8390aa; font-size:.68rem; letter-spacing:.12em; }
    .war-room-agent.active .war-room-status { color:#00F5D4; }
    .war-room-agent.done .war-room-status { color:#10B981; }
    .war-room-event {
        border-left:2px solid #00F5D4; padding:.35rem .2rem .48rem .7rem; margin:.52rem 0;
        color:#d5deef; font-size:.82rem; background:linear-gradient(90deg,rgba(0,245,212,.045),transparent);
    }
    .war-room-time { color:#FF9933; font-family:monospace; font-size:.72rem; margin-right:.45rem; }
    .war-room-agent-name { color:#00F5D4; font-weight:700; }
    .war-room-muted { color:#8d9bb2; font-size:.82rem; }
    @keyframes war-room-pulse { 50% { box-shadow:0 0 22px rgba(0,245,212,.38); } }
    .war-room-agent.active { animation:war-room-pulse 1.8s ease-in-out infinite; }
    @media(max-width:760px) { .war-room-orbit { grid-template-columns:repeat(2,minmax(0,1fr)); } }
    </style>
    """
)

AGENTS = (
    ("Market Research Strategist", "01", "Market Scout"),
    ("Product Architect", "02", "Product Architect"),
    ("FinOps Quant", "03", "FinOps Quant"),
    ("Risk & Bharat Growth", "04", "Risk & Bharat Growth"),
)

def _show_agents(
    active_agent: str | None,
    completed: bool = False,
    placeholder: Any | None = None,
) -> None:
    active_index = next(
        (index for index, (name, _, _) in enumerate(AGENTS) if name == active_agent),
        -1,
    )
    cards = []
    for index, (_, number, label) in enumerate(AGENTS):
        state = "done" if completed or index < active_index else (
            "active" if index == active_index else ""
        )
        status = "COMPLETE" if state == "done" else (
            "LIVE" if state == "active" else "STANDBY"
        )
        cards.append(
            f'<div class="war-room-agent {state}"><span class="war-room-status">'
            f'[{number}] {status}</span><strong>{escape(label)}</strong></div>'
        )
    content = f'<div class="war-room-orbit">{"".join(cards)}</div>'
    if placeholder is not None:
        placeholder.markdown(content, unsafe_allow_html=True)
    else:
        st.markdown(content, unsafe_allow_html=True)


def _show_feed(events: list[str], placeholder: Any | None = None) -> None:
    rendered = []
    for event in events[-14:]:
        stamp, separator, message = event.partition("] ")
        timestamp = stamp.lstrip("[") if separator else ""
        message = message if separator else event
        agent, agent_separator, detail = message.partition(" · ")
        if agent_separator:
            body = (
                f'<span class="war-room-agent-name">{escape(agent)}</span> '
                f'{escape(detail)}'
            )
        else:
            body = escape(message)
        time_markup = f'<span class="war-room-time">{escape(timestamp)}</span>' if timestamp else ""
        rendered.append(f'<div class="war-room-event">{time_markup}{body}</div>')
    content = "\n".join(rendered)
    if placeholder is not None:
        placeholder.markdown(
            content or '<p class="war-room-muted">Agent activity will appear here.</p>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            content or '<p class="war-room-muted">Run a simulation to see activity.</p>',
            unsafe_allow_html=True,
        )


def _money(value: Any) -> str:
    try:
        amount = float(value)
        if amount >= 10_000_000:
            return f"₹{amount / 10_000_000:.2f} Cr"
        if amount >= 100_000:
            return f"₹{amount / 100_000:.2f} L"
        return f"₹{amount:,.0f}"
    except (TypeError, ValueError):
        return "—"


def _quarterly_frame(financials: dict[str, Any]) -> pd.DataFrame:
    rows = financials.get("quarterly_projections", [])
    frame = pd.DataFrame(rows)
    if frame.empty:
        return pd.DataFrame(columns=["Period", "Revenue (₹L)", "Costs (₹L)", "Net profit (₹L)"])
    frame["Period"] = frame.apply(
        lambda row: f"Y{int(row['year'])} Q{int(row['quarter'])}", axis=1
    )
    for column in ("revenue", "costs", "net_profit"):
        frame[column] = frame[column] / 100_000
    return frame.rename(
        columns={
            "revenue": "Revenue (₹L)",
            "costs": "Costs (₹L)",
            "net_profit": "Net profit (₹L)",
        }
    )


def _build_landing_page_html(results: dict[str, Any]) -> str:
    product = results.get("product", {})
    financials = results.get("financials", {})
    market = results.get("market", {})
    brand = escape(str(product.get("brand_name", "Startup")))
    tagline = escape(str(product.get("tagline", "Built for India")))
    usp = escape(str(product.get("usp", "")))
    idea = escape(str(results.get("idea", "")))
    price = escape(_money(financials.get("retail_price")))
    audience = escape(str(market.get("target_audience", "Indian customers")).split(";")[0])
    features_html = "".join(
        f"<div class='feat-card'><h3>0{i + 1}</h3><p>{escape(str(f))}</p></div>"
        for i, f in enumerate(product.get("mvp_features", [])[:4])
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>{brand} — Official Launch</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', system-ui, sans-serif; }}
  body {{ background: #070b18; color: #f1f5f9; line-height: 1.6; }}
  .nav {{ display: flex; justify-content: space-between; align-items: center; padding: 18px 40px; border-bottom: 1px solid rgba(0,245,212,0.15); }}
  .logo {{ font-size: 20px; font-weight: 800; background: linear-gradient(90deg,#00F5D4,#FF9933); -webkit-background-clip: text; color: transparent; }}
  .cta {{ background: linear-gradient(135deg,#00F5D4,#0ea5e9); color: #04101f; padding: 10px 22px; border-radius: 999px; font-weight: 700; text-decoration: none; font-size: 14px; }}
  .hero {{ max-width: 960px; margin: 48px auto 32px; padding: 0 24px; text-align: center; }}
  .badge {{ display: inline-block; padding: 6px 14px; border-radius: 999px; background: rgba(255,153,51,0.12); border: 1px solid rgba(255,153,51,0.35); color: #FF9933; font-size: 12px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; margin-bottom: 16px; }}
  h1 {{ font-size: clamp(2rem, 4vw, 3.1rem); line-height: 1.1; margin-bottom: 14px; }}
  .tagline {{ font-size: 1.15rem; color: #00F5D4; font-style: italic; margin-bottom: 14px; }}
  .usp {{ color: #94a3b8; max-width: 700px; margin: 0 auto 28px; }}
  .price-pill {{ display: inline-block; padding: 10px 24px; border-radius: 14px; background: rgba(0,245,212,0.08); border: 1px solid rgba(0,245,212,0.3); font-weight: 700; margin-bottom: 24px; }}
  .grid {{ max-width: 960px; margin: 24px auto 48px; padding: 0 24px; display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; }}
  .feat-card {{ background: rgba(15,23,42,0.85); border: 1px solid rgba(148,163,184,0.18); border-radius: 16px; padding: 20px; }}
  .feat-card h3 {{ color: #00F5D4; font-size: 13px; margin-bottom: 6px; }}
  .feat-card p {{ color: #cbd5e1; font-size: 14px; }}
  .footer {{ text-align: center; padding: 24px; border-top: 1px solid rgba(148,163,184,0.12); color: #64748b; font-size: 13px; }}
</style>
</head>
<body>
  <nav class="nav">
    <div class="logo">{brand}</div>
    <a class="cta" href="#waitlist">Pre-Order · {price}</a>
  </nav>
  <section class="hero">
    <div class="badge">Made for Bharat · {audience}</div>
    <h1>{idea}</h1>
    <div class="tagline">"{tagline}"</div>
    <p class="usp">{usp}</p>
    <div class="price-pill">Launch Price: {price} (GST Inclusive)</div><br/>
    <a class="cta" id="waitlist" href="#features">Explore Key Features</a>
  </section>
  <section class="grid" id="features">
    {features_html}
  </section>
  <footer class="footer">© {datetime.now().year} {brand} · Generated by Autonomous AI War Room</footer>
</body>
</html>"""


def _render_results(results: dict[str, Any]) -> None:
    market = results["market"]
    product = results["product"]
    financials = results["financials"]
    critic = results["critic"]
    projection = _quarterly_frame(financials)

    kpi_columns = st.columns(5)
    kpi_columns[0].metric("Retail price · GST incl.", _money(financials.get("retail_price")), border=True)
    kpi_columns[1].metric("Unit COGS", _money(financials.get("cogs")), border=True)
    kpi_columns[2].metric("Gross margin", f"{float(financials.get('gross_margin_percent', 0)):.1f}%", border=True)
    kpi_columns[3].metric("India TAM · estimate", f"₹{float(financials.get('tam_inr_crore', 0)):.1f} Cr", border=True)
    kpi_columns[4].metric("Idea accuracy", f"{int(critic.get('idea_accuracy_score', critic.get('readiness_score', 0)))}%", border=True)

    accuracy_rows = critic.get("idea_accuracy_breakdown", [])
    if accuracy_rows:
        accuracy_df = pd.DataFrame(accuracy_rows)
        bar_colors = [
            "#00F5D4" if val >= 75 else ("#FF9933" if val >= 55 else "#F43F5E")
            for val in accuracy_df["accuracy"]
        ]
        accuracy_fig = go.Figure(
            go.Bar(
                x=accuracy_df["dimension"],
                y=accuracy_df["accuracy"],
                text=[f"{val}%" for val in accuracy_df["accuracy"]],
                textposition="outside",
                marker={"color": bar_colors, "line": {"width": 0}},
            )
        )
        accuracy_fig.update_layout(
            title={"text": f"Idea accuracy breakdown ({int(critic.get('idea_accuracy_score', 0))}% overall)", "x": 0.01},
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font={"color": "#DDE6FA"},
            height=290,
            margin={"l": 16, "r": 16, "t": 44, "b": 12},
            yaxis={"range": [0, 108], "title": "Accuracy (%)"},
            xaxis={"title": ""},
        )
        st.plotly_chart(
            accuracy_fig,
            width="stretch",
            config={"displaylogo": False},
            key="idea-accuracy-bar-chart",
            theme=None,
            alt="Bar chart showing idea accuracy across market fit, unit economics, scalability, feasibility, and regulatory readiness",
        )

    war_room_tabs = [
        "Market & competitors",
        "Advantages & disadvantages",
        "Product & mockup",
        "Financial projections",
        "Shark Tank India",
        "🇮🇳 Startup India & Grants",
        "Risk & Bharat GTM",
    ]
    lecture_on = bool(st.session_state.get("lecture_mode", False))
    if lecture_on:
        st.session_state.setdefault("war-room-navigation", war_room_tabs[0])
        current_tab = st.session_state.get("war-room-navigation", war_room_tabs[0])
        if current_tab not in war_room_tabs:
            current_tab = war_room_tabs[0]
        idx = war_room_tabs.index(current_tab)
        nav_prev, nav_label, nav_next = st.columns([1, 2.5, 1], vertical_alignment="center")
        with nav_prev:
            if st.button("Previous", icon=":material/arrow_back:", key="lecture_prev", width="stretch", disabled=(idx == 0)):
                st.session_state["war-room-navigation"] = war_room_tabs[idx - 1]
                st.rerun()
        with nav_label:
            st.markdown(
                f"<div style='text-align:center;font-weight:700;color:#00F5D4;'>"
                f"Keynote Stage · Slide {idx + 1} of {len(war_room_tabs)} · {escape(current_tab)}</div>",
                unsafe_allow_html=True,
            )
        with nav_next:
            if st.button("Next", icon=":material/arrow_forward:", key="lecture_next", width="stretch", disabled=(idx == len(war_room_tabs) - 1)):
                st.session_state["war-room-navigation"] = war_room_tabs[idx + 1]
                st.rerun()

    view = st.segmented_control(
        "War room views",
        war_room_tabs,
        default="Market & competitors",
        label_visibility="collapsed",
        key="war-room-navigation",
        width="stretch",
    )
    if view == "Market & competitors":
        st.subheader("Market intelligence")
        st.markdown(market.get("summary_markdown", "No market summary returned."))
        st.caption(market.get("search_status", "Offline category benchmarks"))
        st.info(market.get("india_context", "India-first demand assumptions require local validation."))
        st.subheader("Competitor comparison")
        competitors = market.get("competitor_comparison", [])
        if competitors:
            st.dataframe(
                pd.DataFrame(competitors),
                hide_index=True,
                alt="Competitor products, pricing, audiences, and positioning",
            )
        else:
            st.info("The market agent did not return a comparison table.")
        left, right = st.columns(2)
        with left:
            st.markdown("**Target audience**")
            st.markdown(market.get("target_audience", "Not specified."))
            st.markdown("**Pain points**")
            for item in market.get("pain_points", []):
                st.markdown(f"- {item}")
        with right:
            st.markdown("**Market gaps**")
            for item in market.get("market_gaps", []):
                st.markdown(f"- {item}")
        sources = market.get("sources", [])
        if sources:
            with st.expander("Research sources and assumptions"):
                for source in sources:
                    st.markdown(f"- {source}")
                for assumption in market.get("assumptions", []):
                    st.markdown(f"- Assumption: {assumption}")
        else:
            with st.expander("Research assumptions"):
                for assumption in market.get("assumptions", []):
                    st.markdown(f"- {assumption}")
    elif view == "Advantages & disadvantages":
        st.subheader("Idea evaluation: advantages & disadvantages")
        st.caption(f"Tailored strengths and trade-offs for: {results.get('idea', 'your startup idea')}")
        pros_col, cons_col = st.columns(2, gap="medium")
        with pros_col:
            with st.container(border=True, height="stretch"):
                st.markdown("#### :material/check_circle: Key advantages")
                advantages = critic.get("advantages", [])
                if advantages:
                    for item in advantages:
                        st.markdown(f"- {item}")
                else:
                    st.info("No advantages returned for this simulation.")
        with cons_col:
            with st.container(border=True, height="stretch"):
                st.markdown("#### :material/warning: Key disadvantages & trade-offs")
                disadvantages = critic.get("disadvantages", [])
                if disadvantages:
                    for item in disadvantages:
                        st.markdown(f"- {item}")
                else:
                    st.info("No disadvantages returned for this simulation.")
    elif view == "Product & mockup":
        product_column, mockup_column = st.columns([1, 1.2])
        with product_column:
            st.subheader(product.get("brand_name", "Product concept"))
            st.markdown(f"*{product.get('tagline', '')}*")
            st.markdown(f"**Image concept:** {product.get('image_concept', 'Idea-specific local illustration')}")
            st.markdown(f"**Unique value proposition:** {product.get('usp', '—')}")
            st.markdown("**MVP features**")
            for feature in product.get("mvp_features", []):
                st.markdown(f"- {feature}")
            st.markdown("**Design direction**")
            st.write(product.get("design_direction", "—"))
        with mockup_column:
            st.subheader("Generated product mockup")
            if MOCKUP_PATH.is_file():
                st.image(
                    str(MOCKUP_PATH),
                    alt=f"Concept product mockup for {product.get('brand_name', 'the startup')}",
                )
            else:
                st.warning("No mockup image was saved by the designer agent.")

        st.divider()
        st.session_state.setdefault("show_live_website", False)
        landing_html = _build_landing_page_html(results)
        web_col1, web_col2 = st.columns(2, gap="medium")
        with web_col1:
            if st.button(
                "🌐 Preview Live Startup Website",
                type="primary",
                key="preview_live_website_btn",
                width="stretch",
            ):
                st.session_state["show_live_website"] = not st.session_state["show_live_website"]
        with web_col2:
            st.download_button(
                "Download Landing Page (.html)",
                data=landing_html.encode("utf-8"),
                file_name=f"{str(product.get('brand_name', 'startup')).lower().replace(' ', '_')}_landing.html",
                mime="text/html",
                icon=":material/code:",
                key="download_landing_html",
                width="stretch",
            )
        if st.session_state.get("show_live_website"):
            components.html(landing_html, height=560, scrolling=True)
    elif view == "Financial projections":
        st.subheader("Interactive What-If Financial Simulator")
        st.caption("Adjust price, unit cost, and monthly acquisition budget to recalculate 3-year projections in real time.")

        base_price = float(financials.get("retail_price", 2499))
        base_cogs = float(financials.get("cogs", 980))
        base_cac_budget = float(financials.get("monthly_cac_budget", 25000))

        sim_cols = st.columns(3, gap="medium")
        with sim_cols[0]:
            sim_price = st.slider(
                "Retail price (INR)",
                min_value=max(99, int(base_price * 0.4)),
                max_value=max(500, int(base_price * 2.2)),
                value=int(base_price),
                step=max(10, int(base_price * 0.02)),
                key="whatif_retail_price",
            )
        with sim_cols[1]:
            sim_cogs = st.slider(
                "Unit manufacturing / service cost (INR)",
                min_value=max(10, int(base_cogs * 0.3)),
                max_value=max(200, int(base_cogs * 2.2)),
                value=int(base_cogs),
                step=max(5, int(base_cogs * 0.02)),
                key="whatif_unit_cogs",
            )
        with sim_cols[2]:
            sim_cac_budget = st.slider(
                "Monthly customer acquisition budget (INR)",
                min_value=max(5000, int(base_cac_budget * 0.25)),
                max_value=max(50000, int(base_cac_budget * 3.0)),
                value=max(5000, int(base_cac_budget)),
                step=max(1000, int(base_cac_budget * 0.05)),
                key="whatif_cac_budget",
            )

        live_financials = simulate_what_if_financials(
            financials, sim_price, sim_cogs, sim_cac_budget
        )
        live_projection = _quarterly_frame(live_financials)

        sim_kpis = st.columns(4)
        sim_kpis[0].metric(
            "Live gross margin",
            f"{float(live_financials.get('gross_margin_percent', 0)):.1f}%",
            delta=f"{float(live_financials.get('gross_margin_percent', 0)) - float(financials.get('gross_margin_percent', 0)):+.1f}%",
            border=True,
        )
        sim_kpis[1].metric(
            "Contribution margin",
            f"{float(live_financials.get('contribution_margin_percent', 0)):.1f}%",
            delta=f"{float(live_financials.get('contribution_margin_percent', 0)) - float(financials.get('contribution_margin_percent', 0)):+.1f}%",
            border=True,
        )
        sim_kpis[2].metric(
            "Break-even quarter",
            str(live_financials.get("break_even_quarter", "Beyond 3Y")),
            border=True,
        )
        y3_net = sum(
            float(q.get("net_profit", 0))
            for q in live_financials.get("quarterly_projections", [])
            if int(q.get("year", 0)) == 3
        )
        sim_kpis[3].metric("Year 3 net profit", _money(y3_net), border=True)

        st.subheader("Three-year quarterly outlook")
        st.caption("Model outputs are illustrative; quarterly revenue is shown in ₹ lakhs and excludes collected GST.")
        if not live_projection.empty:
            figure = go.Figure()
            for label, color in (
                ("Revenue (₹L)", "#00F5D4"),
                ("Costs (₹L)", "#FF9933"),
                ("Net profit (₹L)", "#10B981"),
            ):
                figure.add_trace(
                    go.Scatter(
                        x=live_projection["Period"],
                        y=live_projection[label],
                        mode="lines+markers",
                        name=label,
                        line={"color": color, "width": 3},
                        marker={"size": 7},
                    )
                )
            figure.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font={"color": "#DDE6FA"},
                margin={"l": 12, "r": 12, "t": 28, "b": 8},
                legend={"orientation": "h", "y": 1.12},
                yaxis_title="₹ lakh per quarter",
                xaxis_title="Quarter",
                hovermode="x unified",
                hoverlabel={"bgcolor": "#111A31", "font_color": "#FFFFFF"},
            )
            st.plotly_chart(
                figure,
                width="stretch",
                config={"displaylogo": False},
                key="financial-projection-chart",
                theme=None,
                on_select="ignore",
                selection_mode="points",
                alt="Quarterly revenue, costs, and net profit over three years",
            )
            st.dataframe(
                live_projection[["Period", "Revenue (₹L)", "Costs (₹L)", "Net profit (₹L)"]],
                hide_index=True,
                column_config={
                    "Revenue (₹L)": st.column_config.NumberColumn(format="₹%.2fL"),
                    "Costs (₹L)": st.column_config.NumberColumn(format="₹%.2fL"),
                    "Net profit (₹L)": st.column_config.NumberColumn(format="₹%.2fL"),
                },
                alt="Three-year quarterly financial projection",
            )
        else:
            st.warning("No quarterly projection data was returned.")
        st.markdown(
            f"**Unit economics:** CAC {_money(live_financials.get('cac'))} · "
            f"COGS {_money(live_financials.get('cogs'))} · "
            f"Logistics {_money(live_financials.get('logistics_per_unit'))} · "
            f"Retail {_money(live_financials.get('retail_price'))} (GST incl.) · "
            f"Assumed GST {float(live_financials.get('gst_rate_percent', 0)):.0f}% · "
            f"Contribution margin {float(live_financials.get('contribution_margin_percent', 0)):.1f}%"
        )
        st.markdown(
            f"**Modeled funding ask:** {_money(live_financials.get('funding_ask_inr'))} · "
            f"**Modeled SAM:** ₹{float(live_financials.get('sam_inr_crore', 0)):.1f} Cr"
        )
        for assumption in live_financials.get("assumptions", []):
            st.caption(f"• {assumption}")
        if not st.session_state.get("lecture_mode", False):
            with st.expander("Structured financial output (JSON)"):
                st.code(json.dumps(live_financials, indent=2), language="json")
    elif view == "Shark Tank India":
        st.subheader("Shark Tank India — Investor Stress-Test")
        st.caption("Three Indian VC personas stress-test your startup. Defend your numbers as the Founder to boost your deal valuation.")

        founder_reply = st.text_area(
            "Reply as Founder (address margins, CAC payback, Bharat distribution, or product moat)",
            placeholder="e.g., Our FPO pilot already cut spoilage by 32%, payback is 4 months via UPI autopay, and we have a proprietary thermal core.",
            height=90,
            key="shark_founder_reply",
        )
        panel = generate_shark_tank_panel(results, founder_reply=founder_reply)

        deal_cols = st.columns(3)
        deal_cols[0].metric(
            "Lead offer",
            f"₹{panel['best_offer_lakhs']:.1f} L",
            border=True,
        )
        deal_cols[1].metric(
            "Equity ask",
            f"{panel['best_equity_percent']:.1f}%",
            border=True,
        )
        deal_cols[2].metric(
            "Implied valuation",
            f"₹{panel['implied_valuation_crore']:.2f} Cr",
            delta=f"+{panel['boost_percent']}% founder boost" if panel["boost_percent"] else None,
            border=True,
        )

        shark_cols = st.columns(3, gap="medium")
        for col, shark in zip(shark_cols, panel["sharks"]):
            with col:
                with st.container(border=True, height="stretch"):
                    st.markdown(f"#### :material/person: {shark['persona']}")
                    st.caption(f"{shark['name']} · {shark['title']}")
                    st.markdown(f"**Critique:** {shark['critique']}")
                    st.info(f"**Tough question:** {shark['tough_question']}")
                    st.markdown(
                        f"**Offer:** ₹{shark['offer_lakhs']:.1f} L for **{shark['equity_percent']:.1f}%** "
                        f"(₹{shark['valuation_crore']:.2f} Cr val.)"
                    )
                    st.caption(shark["stance"])
    elif view == "🇮🇳 Startup India & Grants":
        si = results.get("startup_india", {})
        st.subheader("🇮🇳 Startup India & DPIIT Grant / Compliance Advisor")
        st.success(si.get("dpiit_eligibility", "Evaluate DPIIT Startup India recognition eligibility."), icon=":material/verified:")

        st.markdown("#### Recommended Indian Grants & Incubator Programs")
        grants = si.get("recommended_grants", [])
        if grants:
            for g in grants:
                with st.container(border=True):
                    st.markdown(f"**{g.get('name', '')}**")
                    st.markdown(g.get("support", ""))
                    st.caption(g.get("fit", ""))

        st.markdown("#### Indian Regulatory & Compliance Checklist")
        compliance = si.get("compliance_checklist", [])
        if compliance:
            st.dataframe(
                pd.DataFrame(compliance),
                hide_index=True,
                alt="Indian regulatory requirements including GST, DPDP Act, and sector compliance",
            )
    elif view == "Risk & Bharat GTM":
        score = max(0, min(100, int(critic.get("readiness_score", 0))))
        gauge = go.Figure(
            go.Indicator(
                mode="gauge+number",
                value=score,
                number={"suffix": " / 100"},
                title={"text": "India launch readiness"},
                gauge={
                    "axis": {"range": [0, 100]},
                    "bar": {"color": "#00F5D4"},
                    "steps": [
                        {"range": [0, 40], "color": "#39242b"},
                        {"range": [40, 70], "color": "#383321"},
                        {"range": [70, 100], "color": "#123c35"},
                    ],
                },
            )
        )
        gauge.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            font={"color": "#e8eef8"},
            margin={"l": 24, "r": 24, "t": 48, "b": 8},
        )
        st.plotly_chart(
            gauge,
            width="stretch",
            config={"displaylogo": False},
            key="readiness-gauge",
            theme=None,
            alt=f"Launch readiness score is {score} out of 100",
        )
        st.markdown(f"**Recommendation:** {critic.get('recommendation', '—')}")
        st.markdown(critic.get("readiness_summary", ""))

        with st.container(border=True):
            st.markdown("#### ⚡ Live Audience / Professor Challenge")
            st.caption("Type a tough objection from the audience or professor and click Re-Strategize to update mitigations and Readiness Score live.")
            obj_col, btn_col = st.columns([3.2, 1], vertical_alignment="bottom")
            with obj_col:
                objection_input = st.text_input(
                    "Audience objection",
                    placeholder="e.g., Big competitors will copy this or Too expensive for Tier-2 cities",
                    label_visibility="collapsed",
                    key="audience_objection_input",
                )
            with btn_col:
                re_strategize = st.button(
                    "Re-Strategize",
                    type="primary",
                    icon=":material/bolt:",
                    key="re_strategize_btn",
                    width="stretch",
                )
            if re_strategize:
                if len(objection_input.strip()) < 5:
                    st.warning("Enter an objection (at least 5 characters) to challenge the agents.")
                else:
                    updated_results = apply_audience_objection(results, objection_input)
                    st.session_state["startup_results"] = updated_results
                    events = list(st.session_state.get("war_room_events", []))
                    events.append(
                        f"[{datetime.now().astimezone().strftime('%H:%M:%S')}] "
                        f"Risk & Bharat Growth · re-strategized for objection: {objection_input.strip()}"
                    )
                    st.session_state["war_room_events"] = events[-40:]
                    st.rerun()

        st.subheader("Risk register and mitigations")
        risks = critic.get("risks", [])
        if risks:
            st.dataframe(
                pd.DataFrame(risks),
                hide_index=True,
                alt="Technical, legal, and market risks with mitigations",
            )
        st.subheader("Bharat Reach & Viral Growth Playbook")
        st.caption("Pilot each channel in a narrow city or district before scaling spend.")
        for action in critic.get("bharat_growth_playbook", []):
            with st.container(border=True):
                st.markdown(f"**{action.get('channel', 'Growth channel')}**")
                st.markdown(action.get("action", ""))
                st.caption(f"Measure: {action.get('success_metric', '')}")
        st.subheader("30-second investor voice pitch")
        pitch_text = build_elevator_pitch(results)
        st.info(pitch_text)
        audio_bytes, audio_mime, audio_note = synthesize_pitch_audio(pitch_text)
        st.audio(audio_bytes, format=audio_mime)
        st.caption(audio_note)

        dl_col1, dl_col2 = st.columns(2, gap="medium")
        with dl_col1:
            pdf_data = st.session_state.get("startup_pdf_bytes")
            if pdf_data:
                st.download_button(
                    "Download full startup PDF",
                    data=pdf_data,
                    file_name="startup_war_room_report.pdf",
                    mime="application/pdf",
                    key="download-startup-pdf",
                    type="primary",
                    icon=":material/picture_as_pdf:",
                    width="stretch",
                )
            elif st.session_state.get("startup_pdf_error"):
                st.error(f"Could not create the PDF report: {st.session_state['startup_pdf_error']}")
            else:
                st.info("The PDF report will be ready when the simulation completes.")
        with dl_col2:
            ppt_data = st.session_state.get("startup_ppt_bytes")
            if ppt_data:
                st.download_button(
                    "Download 6-slide investor deck (.pptx)",
                    data=ppt_data,
                    file_name="startup_war_room_deck.pptx",
                    mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                    key="download-startup-ppt",
                    type="primary",
                    icon=":material/slideshow:",
                    width="stretch",
                )
            elif st.session_state.get("startup_ppt_error"):
                st.error(f"Could not create the PowerPoint deck: {st.session_state['startup_ppt_error']}")
            else:
                st.info("The 6-slide investor deck will be ready when the simulation completes.")


# ─────────────────────────────────────────────
# LOGIN GATE — Create account first, then Sign in
# ─────────────────────────────────────────────
USERS_PATH = OUTPUTS / "users.json"


def _hash_password(password: str, salt_hex: str) -> str:
    derived = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 120_000
    )
    return derived.hex()


def _load_users() -> dict[str, dict[str, str]]:
    if not USERS_PATH.is_file():
        return {}
    try:
        data = json.loads(USERS_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_user(name: str, email: str, password: str) -> None:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    users = _load_users()
    salt_hex = secrets.token_hex(16)
    users[email.casefold()] = {
        "name": name.strip(),
        "email": email.strip(),
        "salt": salt_hex,
        "password_hash": _hash_password(password, salt_hex),
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    USERS_PATH.write_text(json.dumps(users, indent=2), encoding="utf-8")


def _verify_user(email: str, password: str) -> dict[str, str] | None:
    record = _load_users().get(email.strip().casefold())
    if not record:
        return None
    expected = record.get("password_hash", "")
    salt_hex = record.get("salt", "")
    if not expected or not salt_hex:
        return None
    actual = _hash_password(password, salt_hex)
    if hmac.compare_digest(actual, expected):
        return record
    return None


st.session_state.setdefault("logged_in", False)
st.session_state.setdefault("user_email", "")
st.session_state.setdefault("user_name", "")
st.session_state.setdefault("auth_mode", "Create account")
st.session_state.setdefault("prefill_email", "")

if not st.session_state["logged_in"]:
    st.html(
        """
        <style>
        header[data-testid="stHeader"], footer, #MainMenu { display: none !important; }
        section[data-testid="stSidebar"] { display: none !important; }
        .st-key-login-card {
            border: 1px solid rgba(0, 245, 212, 0.2);
            border-radius: 20px;
            background: linear-gradient(145deg, rgba(18, 25, 48, 0.92), rgba(8, 13, 29, 0.92));
            box-shadow: 0 24px 64px rgba(0, 0, 0, 0.45), inset 0 1px rgba(255, 255, 255, 0.05);
            padding: 2rem 2.1rem;
        }
        .login-brand-eyebrow {
            color: #FF9933;
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.16em;
            text-transform: uppercase;
            margin-bottom: 0.5rem;
        }
        .login-brand-heading {
            font-size: clamp(1.75rem, 2.8vw, 2.4rem);
            font-weight: 800;
            line-height: 1.12;
            letter-spacing: -0.03em;
            color: #f5f7ff;
            margin-bottom: 0.75rem;
        }
        .login-brand-heading span {
            background: linear-gradient(90deg, #00F5D4, #FF9933);
            -webkit-background-clip: text;
            background-clip: text;
            color: transparent;
        }
        .login-brand-copy {
            color: #9fb0cc;
            font-size: 0.95rem;
            line-height: 1.6;
            margin-bottom: 1.5rem;
        }
        .login-feature-item {
            display: flex;
            align-items: flex-start;
            gap: 0.75rem;
            padding: 0.65rem 0;
            border-top: 1px solid rgba(148, 163, 184, 0.12);
            color: #cbd5e1;
            font-size: 0.88rem;
        }
        .login-feature-item strong {
            display: block;
            color: #f8fafc;
            font-size: 0.9rem;
            margin-bottom: 0.1rem;
        }
        .login-card-title {
            font-size: 1.45rem;
            font-weight: 700;
            color: #f8fafc;
            margin-bottom: 0.25rem;
        }
        .login-card-sub {
            font-size: 0.88rem;
            color: #94a3b8;
            margin-bottom: 1rem;
        }
        .login-footer-note {
            text-align: center;
            font-size: 0.78rem;
            color: #64748b;
            margin-top: 0.9rem;
        }
        </style>
        """
    )

    st.write("")
    st.write("")
    _, center_col, _ = st.columns([0.4, 3.2, 0.4])
    with center_col:
        brand_col, form_col = st.columns([1.05, 1.0], gap="large", vertical_alignment="center")

        with brand_col:
            st.markdown(
                """
                <div class="login-brand-eyebrow">Enterprise Strategy Suite</div>
                <div class="login-brand-heading">
                    Autonomous AI <span>War Room</span>
                </div>
                <div class="login-brand-copy">
                    Create your workspace account first, then sign in to access
                    multi-agent market intelligence, INR economics, and executive PDF reports.
                </div>
                <div class="login-feature-item">
                    <div>
                        <strong>Step 1 — Create &amp; save your account</strong>
                        Your credentials are salted and securely stored locally.
                    </div>
                </div>
                <div class="login-feature-item">
                    <div>
                        <strong>Step 2 — Sign in to the War Room</strong>
                        Authenticate with your saved work email and password.
                    </div>
                </div>
                <div class="login-feature-item">
                    <div>
                        <strong>Idea evaluation &amp; advantages/disadvantages</strong>
                        Get tailored strengths, trade-offs, and India GTM plans per idea.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with form_col:
            with st.container(key="login-card"):
                auth_mode = st.segmented_control(
                    "Account step",
                    ["Create account", "Sign in"],
                    key="auth_mode",
                    label_visibility="collapsed",
                    width="stretch",
                )
                if auth_mode is None:
                    auth_mode = "Create account"

                if auth_mode == "Create account":
                    st.markdown(
                        """
                        <div class="login-card-title">Create your account</div>
                        <div class="login-card-sub">Step 1: Register and save your credentials to continue.</div>
                        """,
                        unsafe_allow_html=True,
                    )

                    with st.form("register_form", clear_on_submit=False, border=False):
                        reg_name = st.text_input(
                            "Full name",
                            placeholder="Aarav Sharma",
                            key="reg_name_field",
                        )
                        reg_email = st.text_input(
                            "Work email",
                            placeholder="name@company.com",
                            key="reg_email_field",
                        )
                        reg_pass = st.text_input(
                            "Password",
                            type="password",
                            placeholder="Minimum 6 characters",
                            key="reg_pass_field",
                        )
                        reg_confirm = st.text_input(
                            "Confirm password",
                            type="password",
                            placeholder="Re-enter your password",
                            key="reg_confirm_field",
                        )
                        create_btn = st.form_submit_button(
                            "Create & save account",
                            type="primary",
                            icon=":material/person_add:",
                            width="stretch",
                        )

                        if create_btn:
                            cleaned_name = reg_name.strip()
                            cleaned_email = reg_email.strip()
                            if len(cleaned_name) < 2:
                                st.error("Please enter your full name.", icon=":material/error:")
                            elif (
                                not cleaned_email
                                or "@" not in cleaned_email
                                or "." not in cleaned_email.split("@")[-1]
                            ):
                                st.error("Please enter a valid work email address.", icon=":material/error:")
                            elif len(reg_pass) < 6:
                                st.error("Password must be at least 6 characters.", icon=":material/error:")
                            elif reg_pass != reg_confirm:
                                st.error("Passwords do not match.", icon=":material/error:")
                            elif cleaned_email.casefold() in _load_users():
                                st.warning(
                                    "An account with this email already exists. Switch to Sign in.",
                                    icon=":material/info:",
                                )
                            else:
                                _save_user(cleaned_name, cleaned_email, reg_pass)
                                st.session_state["prefill_email"] = cleaned_email
                                st.session_state["signup_notice"] = (
                                    f"Account saved for {cleaned_email}. Sign in below to enter the dashboard."
                                )
                                st.session_state["auth_mode"] = "Sign in"
                                st.rerun()
                else:
                    st.markdown(
                        """
                        <div class="login-card-title">Sign in to your account</div>
                        <div class="login-card-sub">Step 2: Enter your saved email and password.</div>
                        """,
                        unsafe_allow_html=True,
                    )

                    if st.session_state.get("signup_notice"):
                        st.success(st.session_state.pop("signup_notice"), icon=":material/check_circle:")

                    with st.form("login_form", clear_on_submit=False, border=False):
                        email_input = st.text_input(
                            "Work email",
                            value=st.session_state.get("prefill_email", ""),
                            placeholder="name@company.com",
                            key="login_email_field",
                        )
                        pass_input = st.text_input(
                            "Password",
                            type="password",
                            placeholder="Enter your password",
                            key="login_pass_field",
                        )
                        st.checkbox("Keep me signed in", value=True, key="login_remember")
                        login_btn = st.form_submit_button(
                            "Sign in",
                            type="primary",
                            icon=":material/login:",
                            width="stretch",
                        )

                        if login_btn:
                            cleaned_email = email_input.strip()
                            if not cleaned_email or "@" not in cleaned_email:
                                st.error("Please enter a valid work email address.", icon=":material/error:")
                            else:
                                matched_user = _verify_user(cleaned_email, pass_input)
                                if not matched_user:
                                    st.error(
                                        "Invalid email or password. If you haven't registered yet, create an account first.",
                                        icon=":material/error:",
                                    )
                                else:
                                    st.session_state["logged_in"] = True
                                    st.session_state["user_email"] = matched_user["email"]
                                    st.session_state["user_name"] = matched_user["name"]
                                    st.rerun()

                st.markdown(
                    '<div class="login-footer-note">Protected by PBKDF2-SHA256 hashing · Local session persistence</div>',
                    unsafe_allow_html=True,
                )

    st.stop()

# ─────────────────────────────────────────────
# LOGGED-IN HEADER & LECTURE MODE SIDEBAR
# ─────────────────────────────────────────────
with st.sidebar:
    st.subheader("Stage Controls")
    lecture_mode = st.toggle(
        "🎙️ Keynote Stage Mode",
        value=False,
        key="lecture_mode",
        help="Enlarges typography for projectors, hides debug clutter, and adds Next/Previous slide navigation.",
    )
    st.caption("100% standalone local execution — zero API keys required.")

if lecture_mode:
    st.html(
        """
        <style>
        .stApp p, .stApp li, .stMarkdown { font-size: 1.12rem !important; line-height: 1.65 !important; }
        .stApp h2 { font-size: 1.9rem !important; }
        .stApp h3 { font-size: 1.45rem !important; }
        [data-testid="stMetricValue"] { font-size: 2.1rem !important; }
        </style>
        """
    )

user_name  = st.session_state.get("user_name", "User")
user_email = st.session_state.get("user_email", "")

top_left, top_right = st.columns([6, 1], vertical_alignment="center")
with top_left:
    st.markdown(
        f"<div style='font-size:13px;color:#7a8baa;padding:4px 0;'>"
        f"Signed in as <strong style='color:#00F5D4'>{escape(user_name)}</strong>"
        f" &nbsp;·&nbsp; {escape(user_email)}</div>",
        unsafe_allow_html=True,
    )
with top_right:
    if st.button("Sign out", key="logout_btn", icon=":material/logout:", width="stretch"):
        st.session_state["logged_in"]  = False
        st.session_state["user_email"] = ""
        st.session_state["user_name"]  = ""
        st.rerun()

st.divider()

# ─────────────────────────────────────────────
# DASHBOARD BELOW — only reached when logged in
# ─────────────────────────────────────────────
st.session_state.setdefault("war_room_events", [])
st.session_state.setdefault("active_agent", None)
st.session_state.setdefault("agents_complete", False)

with st.container(key="war-room-hero"):
    st.markdown('<div class="war-room-eyebrow">India-first startup intelligence / 01</div>', unsafe_allow_html=True)
    st.markdown('<div class="war-room-title">AI War Room Command Center</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="war-room-subtitle">Four local agents. One India-ready launch kit. '
        'Market signals, product design, INR economics, and a Bharat-scale growth plan — '
        'without API keys or external LLMs.</div>',
        unsafe_allow_html=True,
    )
    orbit_slot = st.empty()
    _show_agents(
        st.session_state["active_agent"],
        st.session_state["agents_complete"],
        orbit_slot,
    )
    with st.expander("Agent Workflow X-Ray", expanded=bool(st.session_state.get("lecture_mode", False))):
        active_name = st.session_state.get("active_agent")
        done_all = bool(st.session_state.get("agents_complete", False))
        active_idx = next((i for i, (n, _, _) in enumerate(AGENTS) if n == active_name), -1)

        def _node_style(idx: int) -> str:
            if done_all or idx < active_idx:
                return 'fillcolor="#10B981", fontcolor="#04101f", color="#00F5D4"'
            if idx == active_idx:
                return 'fillcolor="#00F5D4", fontcolor="#04101f", color="#FF9933"'
            return 'fillcolor="#121930", fontcolor="#DDE6FA", color="#384967"'

        dot_graph = f"""
        digraph WarRoom {{
            rankdir=LR;
            bgcolor="transparent";
            node [shape=box, style="rounded,filled", fontname="Segoe UI", fontsize=11, penwidth=1.5];
            edge [color="#00F5D4", penwidth=1.6];
            Input [label="User Startup Idea", fillcolor="#1E293B", fontcolor="#FF9933", color="#FF9933"];
            A1 [label="1. Market Scout", {_node_style(0)}];
            A2 [label="2. Product Architect", {_node_style(1)}];
            A3 [label="3. FinOps Quant", {_node_style(2)}];
            A4 [label="4. Risk & Bharat Critic", {_node_style(3)}];
            Out [label="Executive Launch Kit", fillcolor="#1E293B", fontcolor="#00F5D4", color="#00F5D4"];
            Input -> A1 -> A2 -> A3 -> A4 -> Out;
        }}
        """
        st.graphviz_chart(dot_graph, width="stretch")

st.write("")
left_column, right_column = st.columns([0.92, 2.08], gap="large")

with left_column:
    with st.container(key="war-room-feed"):
        st.subheader("Neural debate stream")
        st.caption("Timestamped progress and public tool activity; private reasoning is not shown.")
        feed_slot = st.empty()
        _show_feed(st.session_state["war_room_events"], feed_slot)

        st.session_state.setdefault("idea_text_input", "")
        voice_clip = st.audio_input(
            "🎙️ Voice launch (speak your startup idea)",
            key="voice_idea_input",
        )
        if voice_clip is not None:
            clip_bytes = voice_clip.getvalue()
            if st.session_state.get("last_voice_len") != len(clip_bytes):
                st.session_state["last_voice_len"] = len(clip_bytes)
                transcript, voice_note = transcribe_voice_idea(clip_bytes)
                st.session_state["voice_status_note"] = voice_note
                if transcript:
                    st.session_state["idea_text_input"] = transcript
            if st.session_state.get("voice_status_note"):
                st.caption(st.session_state["voice_status_note"])

        with st.form("startup-idea-form", clear_on_submit=False, border=False):
            idea = st.text_area(
                "Startup or product idea",
                placeholder="Solar Cold-Storage Box for Indian Farmers",
                height=105,
                max_chars=500,
                key="idea_text_input",
            )
            submitted = st.form_submit_button(
                "Launch simulation",
                type="primary",
                icon=":material/rocket_launch:",
                width="stretch",
            )

        st.markdown("**Quick-launch an India-first concept**")
        samples = (
            "Vernacular AI Tutor for Tier-2 Students",
            "Solar Cold-Storage Box for Indian Farmers",
            "Smart Ayurvedic Posture & Wellness Band",
        )
        sample_columns = st.columns(3)
        sample_clicks = [
            column.button(
                sample,
                key=key,
                width="stretch",
                help="Launch the complete simulation for this sample idea",
            )
            for sample, column, key in zip(
                samples,
                sample_columns,
                ("sample-idea-tutor", "sample-idea-cold-storage", "sample-idea-wellness"),
            )
        ]
        selected_sample = next(
            (sample for sample, clicked in zip(samples, sample_clicks) if clicked),
            None,
        )

        if submitted or selected_sample:
            cleaned_idea = (selected_sample or idea).strip()
            if len(cleaned_idea) < 8:
                st.warning("Enter an idea with at least 8 characters.")
            else:
                st.session_state["active_agent"] = AGENTS[0][0]
                events = [
                    f"[{datetime.now().astimezone().strftime('%H:%M:%S')}] "
                    "Simulation queued · preparing the four-agent team."
                ]
                st.session_state["war_room_events"] = events
                st.session_state["agents_complete"] = False
                _show_feed(events, feed_slot)
                _show_agents(st.session_state["active_agent"], placeholder=orbit_slot)

                def on_event(message: str) -> None:
                    agent = message.partition(" · ")[0]
                    if any(agent == name for name, _, _ in AGENTS):
                        st.session_state["active_agent"] = agent
                    timestamped = (
                        f"[{datetime.now().astimezone().strftime('%H:%M:%S')}] {message}"
                    )
                    events.append(timestamped)
                    st.session_state["war_room_events"] = events[-40:]
                    _show_feed(events, feed_slot)
                    _show_agents(st.session_state["active_agent"], placeholder=orbit_slot)

                try:
                    with st.spinner("Four agents are building your India launch kit..."):
                        results = run_startup_crew(cleaned_idea, on_event=on_event)
                    st.session_state["startup_results"] = results
                    st.session_state["startup_pdf_bytes"] = None
                    st.session_state["startup_pdf_error"] = None
                    st.session_state["startup_ppt_bytes"] = None
                    st.session_state["startup_ppt_error"] = None
                    try:
                        export_startup_report(results, MOCKUP_PATH, PDF_PATH)
                        st.session_state["startup_pdf_bytes"] = PDF_PATH.read_bytes()
                    except (FPDFException, OSError, ValueError, RuntimeError) as exc:
                        st.session_state["startup_pdf_error"] = str(exc)
                    try:
                        export_startup_deck(results, MOCKUP_PATH, PPT_PATH)
                        st.session_state["startup_ppt_bytes"] = PPT_PATH.read_bytes()
                    except (OSError, ValueError, RuntimeError) as exc:
                        st.session_state["startup_ppt_error"] = str(exc)
                    st.session_state["agents_complete"] = True
                    on_event("Risk & Bharat Growth · all agents completed; the India launch kit is ready.")
                    _show_agents(st.session_state["active_agent"], completed=True, placeholder=orbit_slot)
                    st.success("India launch kit generated.")
                    launch_audio, launch_mime = synthesize_launch_briefing(
                        results["product"]["brand_name"], cleaned_idea
                    )
                    st.audio(launch_audio, format=launch_mime, autoplay=True)
                except (RuntimeError, ValueError, OSError) as exc:
                    on_event(f"Simulation stopped · {exc}")
                    st.error(str(exc))

with right_column:
    with st.container(key="war-room-results"):
        st.subheader("Executive launch brief")
        saved_results = st.session_state.get("startup_results")
        if saved_results:
            _render_results(saved_results)
        else:
            st.markdown(
                "### Ready for deployment\n"
                "Launch a sample or enter a product idea. The local simulation produces "
                "India-focused market research, a Pillow mockup, INR projections, a risk "
                "register, a Bharat growth playbook, and a downloadable PDF."
            )
