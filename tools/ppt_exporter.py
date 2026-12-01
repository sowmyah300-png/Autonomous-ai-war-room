from __future__ import annotations

from pathlib import Path
from typing import Any

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt


BG_DARK = RGBColor(8, 13, 29)
CARD_DARK = RGBColor(18, 25, 48)
BORDER_TEAL = RGBColor(0, 245, 212)
ACCENT_SAFFRON = RGBColor(255, 153, 51)
ACCENT_GREEN = RGBColor(16, 185, 129)
ACCENT_ROSE = RGBColor(244, 63, 94)
TEXT_PRIMARY = RGBColor(245, 247, 255)
TEXT_MUTED = RGBColor(170, 184, 210)


def _money_str(value: Any) -> str:
    try:
        amount = float(value)
        if amount >= 10_000_000:
            return f"₹{amount / 10_000_000:.2f} Cr"
        if amount >= 100_000:
            return f"₹{amount / 100_000:.2f} L"
        return f"₹{amount:,.0f}"
    except (TypeError, ValueError):
        return "—"


def _style_dark_slide(slide: Any) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG_DARK


def _add_header(slide: Any, eyebrow: str, title: str) -> None:
    eb_box = slide.shapes.add_textbox(Inches(0.65), Inches(0.42), Inches(11.8), Inches(0.35))
    eb_tf = eb_box.text_frame
    eb_tf.word_wrap = True
    p = eb_tf.paragraphs[0]
    p.text = eyebrow.upper()
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = ACCENT_SAFFRON

    t_box = slide.shapes.add_textbox(Inches(0.65), Inches(0.75), Inches(11.8), Inches(0.65))
    t_tf = t_box.text_frame
    t_tf.word_wrap = True
    tp = t_tf.paragraphs[0]
    tp.text = title
    tp.font.size = Pt(28)
    tp.font.bold = True
    tp.font.color.rgb = TEXT_PRIMARY


def _add_card(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str,
    lines: list[str],
    title_color: RGBColor = BORDER_TEAL,
) -> None:
    card = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    card.fill.solid()
    card.fill.fore_color.rgb = CARD_DARK
    card.line.color.rgb = BORDER_TEAL
    card.line.width = Pt(1.0)

    tf = card.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.2)
    tf.margin_right = Inches(0.2)
    tf.margin_top = Inches(0.16)
    tf.margin_bottom = Inches(0.14)

    p0 = tf.paragraphs[0]
    p0.text = title
    p0.font.size = Pt(15)
    p0.font.bold = True
    p0.font.color.rgb = title_color
    p0.space_after = Pt(8)

    for line in lines:
        p = tf.add_paragraph()
        p.text = f"• {line}"
        p.font.size = Pt(12)
        p.font.color.rgb = TEXT_MUTED
        p.space_after = Pt(5)


def export_startup_deck(
    results: dict[str, Any], mockup_path: Path, output_path: Path
) -> Path:
    """Create a 6-slide dark-mode investor PowerPoint deck from simulation results."""
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    market = results.get("market", {})
    product = results.get("product", {})
    financials = results.get("financials", {})
    critic = results.get("critic", {})

    brand = str(product.get("brand_name", "Startup Concept"))
    tagline = str(product.get("tagline", ""))
    idea = str(results.get("idea", ""))

    # Slide 1: Cover
    s1 = prs.slides.add_slide(blank)
    _style_dark_slide(s1)
    _add_header(s1, "Autonomous AI War Room · Investor Deck", brand)
    sub = s1.shapes.add_textbox(Inches(0.65), Inches(1.55), Inches(11.8), Inches(1.0))
    stf = sub.text_frame
    stf.word_wrap = True
    sp = stf.paragraphs[0]
    sp.text = tagline
    sp.font.size = Pt(20)
    sp.font.italic = True
    sp.font.color.rgb = BORDER_TEAL
    sp2 = stf.add_paragraph()
    sp2.text = f"Concept: {idea}"
    sp2.font.size = Pt(15)
    sp2.font.color.rgb = TEXT_MUTED
    sp2.space_before = Pt(10)

    _add_card(
        s1,
        0.65,
        3.1,
        3.8,
        2.3,
        "India Market Scale",
        [
            f"TAM Estimate: ₹{float(financials.get('tam_inr_crore', 0)):.1f} Cr",
            f"SAM Estimate: ₹{float(financials.get('sam_inr_crore', 0)):.1f} Cr",
            f"Category: {str(results.get('category', 'generic')).title()}",
        ],
    )
    _add_card(
        s1,
        4.75,
        3.1,
        3.8,
        2.3,
        "Unit Economics",
        [
            f"Retail Price: {_money_str(financials.get('retail_price'))}",
            f"Gross Margin: {float(financials.get('gross_margin_percent', 0)):.1f}%",
            f"Funding Ask: {_money_str(financials.get('funding_ask_inr'))}",
        ],
        title_color=ACCENT_SAFFRON,
    )
    _add_card(
        s1,
        8.85,
        3.1,
        3.8,
        2.3,
        "Readiness & Accuracy",
        [
            f"Idea Accuracy: {int(critic.get('idea_accuracy_score', 0))}%",
            f"Launch Readiness: {int(critic.get('readiness_score', 0))}/100",
            f"Verdict: {critic.get('recommendation', 'Conditional Go')}",
        ],
        title_color=ACCENT_GREEN,
    )

    # Slide 2: Market Opportunity & Competitors
    s2 = prs.slides.add_slide(blank)
    _style_dark_slide(s2)
    _add_header(s2, "02 · Market Intelligence", "Target Audience, Pain Points & Competitors")
    _add_card(
        s2,
        0.65,
        1.65,
        5.8,
        2.5,
        "Target Audience & India Context",
        [
            str(market.get("target_audience", "")),
            str(market.get("india_context", ""))[:180],
        ],
    )
    _add_card(
        s2,
        0.65,
        4.35,
        5.8,
        2.5,
        "Customer Pain Points",
        [str(p) for p in market.get("pain_points", [])[:4]],
        title_color=ACCENT_SAFFRON,
    )
    comp_lines = [
        f"{c.get('name', 'Competitor')}: {c.get('pricing', 'Verify')}"
        for c in market.get("competitor_comparison", [])[:4]
    ]
    _add_card(
        s2,
        6.75,
        1.65,
        5.9,
        5.2,
        "Competitive Landscape & Market Gaps",
        comp_lines + [f"Gap: {g}" for g in market.get("market_gaps", [])[:2]],
    )

    # Slide 3: Product & Mockup
    s3 = prs.slides.add_slide(blank)
    _style_dark_slide(s3)
    _add_header(s3, "03 · Product Architecture", f"{brand} — MVP & Visual Concept")
    _add_card(
        s3,
        0.65,
        1.65,
        5.7,
        5.2,
        "Unique Value Proposition & MVP Features",
        [f"USP: {product.get('usp', '')}"]
        + [str(f) for f in product.get("mvp_features", [])[:5]],
    )
    if mockup_path.is_file():
        s3.shapes.add_picture(str(mockup_path), Inches(6.65), Inches(1.65), width=Inches(6.0))
    else:
        _add_card(
            s3,
            6.65,
            1.65,
            6.0,
            4.5,
            "Visual Concept",
            [str(product.get("image_concept", "Concept illustration"))],
        )

    # Slide 4: Unit Economics & 3-Year Outlook
    s4 = prs.slides.add_slide(blank)
    _style_dark_slide(s4)
    _add_header(s4, "04 · Financial Model", "INR Unit Economics & 3-Year Quarterly Outlook")
    _add_card(
        s4,
        0.65,
        1.65,
        4.4,
        5.2,
        "Key Financial Drivers",
        [
            f"Retail Price (GST incl.): {_money_str(financials.get('retail_price'))}",
            f"Unit COGS: {_money_str(financials.get('cogs'))}",
            f"Logistics / Unit: {_money_str(financials.get('logistics_per_unit'))}",
            f"Customer Acquisition (CAC): {_money_str(financials.get('cac'))}",
            f"Gross Margin: {float(financials.get('gross_margin_percent', 0)):.1f}%",
            f"Contribution Margin: {float(financials.get('contribution_margin_percent', 0)):.1f}%",
            f"Modeled Funding Ask: {_money_str(financials.get('funding_ask_inr'))}",
        ],
    )
    quarters = financials.get("quarterly_projections", [])
    yearly_lines = []
    for yr in (1, 2, 3):
        yr_rows = [q for q in quarters if int(q.get("year", 0)) == yr]
        rev = sum(float(q.get("revenue", 0)) for q in yr_rows)
        prof = sum(float(q.get("net_profit", 0)) for q in yr_rows)
        yearly_lines.append(f"Year {yr}: Revenue {_money_str(rev)} | Net Profit {_money_str(prof)}")
    _add_card(
        s4,
        5.35,
        1.65,
        7.3,
        5.2,
        "Three-Year Revenue & Profitability Trajectory",
        yearly_lines
        + [
            "Revenue excludes collected GST; costs include modeled product, logistics, CAC, and fixed ops.",
        ],
        title_color=ACCENT_SAFFRON,
    )

    # Slide 5: Idea Accuracy, Advantages & Disadvantages
    s5 = prs.slides.add_slide(blank)
    _style_dark_slide(s5)
    _add_header(s5, "05 · Strategic Evaluation", "Idea Accuracy, Advantages & Trade-Offs")
    acc_lines = [
        f"{row.get('dimension', '')}: {row.get('accuracy', 0)}%"
        for row in critic.get("idea_accuracy_breakdown", [])
    ]
    _add_card(
        s5,
        0.65,
        1.65,
        3.8,
        5.2,
        f"Accuracy ({int(critic.get('idea_accuracy_score', 0))}%)",
        acc_lines,
    )
    _add_card(
        s5,
        4.7,
        1.65,
        3.95,
        5.2,
        "Key Advantages",
        [str(a) for a in critic.get("advantages", [])[:5]],
        title_color=ACCENT_GREEN,
    )
    _add_card(
        s5,
        8.9,
        1.65,
        3.8,
        5.2,
        "Disadvantages & Trade-Offs",
        [str(d) for d in critic.get("disadvantages", [])[:5]],
        title_color=ACCENT_ROSE,
    )

    # Slide 6: Risk Register & Bharat GTM
    s6 = prs.slides.add_slide(blank)
    _style_dark_slide(s6)
    _add_header(s6, "06 · Execution & GTM", "Risk Mitigations & Bharat Growth Playbook")
    risk_lines = [
        f"[{r.get('category', '')}] {r.get('mitigation', '')}"
        for r in critic.get("risks", [])[:4]
    ]
    _add_card(
        s6,
        0.65,
        1.65,
        5.8,
        5.2,
        "Top Risk Mitigations",
        risk_lines,
        title_color=ACCENT_ROSE,
    )
    gtm_lines = [
        f"{g.get('channel', '')}: {g.get('action', '')}"
        for g in critic.get("bharat_growth_playbook", [])[:4]
    ]
    _add_card(
        s6,
        6.75,
        1.65,
        5.9,
        5.2,
        "Bharat Reach & Viral Growth Channels",
        gtm_lines,
        title_color=BORDER_TEAL,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))
    return output_path
