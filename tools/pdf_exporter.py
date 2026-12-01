from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from fpdf import FPDF


def _pdf_text(value: Any, unicode_font: bool = True) -> str:
    text = str(value or "")
    text = text.replace("’", "'").replace("“", '"').replace("”", '"')
    text = text.replace("–", "-").replace("—", "-").replace("•", "-")
    if unicode_font:
        return text
    text = text.replace("₹", "INR ")
    text = re.sub(r"[^\x00-\xff]", " ", text)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _register_pdf_font(pdf: FPDF) -> tuple[str, bool]:
    candidates = (
        (
            Path(r"C:\Windows\Fonts\arial.ttf"),
            Path(r"C:\Windows\Fonts\arialbd.ttf"),
        ),
        (
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ),
    )
    for regular, bold in candidates:
        if regular.is_file() and bold.is_file():
            pdf.add_font("WarRoom", fname=str(regular))
            pdf.add_font("WarRoom", style="B", fname=str(bold))
            return "WarRoom", True
    return "Helvetica", False


def _write_section(
    pdf: FPDF, title: str, content: str, font_family: str, unicode_font: bool
) -> None:
    pdf.set_font(font_family, "B", 15)
    pdf.set_text_color(22, 42, 63)
    pdf.multi_cell(0, 9, _pdf_text(title, unicode_font), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)
    pdf.set_font(font_family, size=10)
    pdf.set_text_color(47, 59, 76)
    for raw_line in content.splitlines():
        line = raw_line.strip()
        line = re.sub(r"^#{1,6}\s*", "", line)
        line = re.sub(r"^\s*[-*]\s*", "- ", line)
        line = re.sub(r"\*\*(.*?)\*\*", r"\1", line)
        line = re.sub(r"\*(.*?)\*", r"\1", line)
        if line:
            pdf.multi_cell(0, 6, _pdf_text(line, unicode_font), new_x="LMARGIN", new_y="NEXT")
        else:
            pdf.ln(2)
    pdf.ln(5)


def export_startup_report(
    results: dict[str, Any],
    mockup_path: str | Path,
    output_path: str | Path,
) -> Path:
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    market = results["market"]
    product = results["product"]
    financials = results["financials"]
    critic = results["critic"]

    pdf = FPDF()
    font_family, unicode_font = _register_pdf_font(pdf)
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_page()
    pdf.set_fill_color(15, 25, 41)
    pdf.rect(0, 0, 210, 297, style="F")
    pdf.set_text_color(67, 217, 192)
    pdf.set_font(font_family, "B", 12)
    pdf.cell(0, 12, "AUTONOMOUS AI WAR ROOM", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(17)
    pdf.set_text_color(242, 246, 252)
    pdf.set_font(font_family, "B", 27)
    pdf.multi_cell(
        0,
        15,
        _pdf_text(product.get("brand_name", "Startup launch brief"), unicode_font),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_text_color(177, 193, 214)
    pdf.set_font(font_family, size=13)
    pdf.multi_cell(
        0, 8, _pdf_text(product.get("tagline", ""), unicode_font), new_x="LMARGIN", new_y="NEXT"
    )
    pdf.ln(10)
    pdf.set_font(font_family, size=11)
    pdf.multi_cell(
        0,
        7,
        f"IDEA  |  {_pdf_text(results.get('idea', ''), unicode_font)}",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.multi_cell(
        0,
        7,
        f"READINESS  |  {int(critic.get('readiness_score', 0))}/100  "
        f"|  {_pdf_text(critic.get('recommendation', ''), unicode_font)}",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    image = Path(mockup_path)
    if image.is_file():
        pdf.ln(10)
        pdf.image(str(image), x=20, y=pdf.get_y(), w=170, h=112)

    pdf.add_page()
    _write_section(
        pdf,
        "Executive market brief",
        market.get("summary_markdown", "No market summary returned."),
        font_family,
        unicode_font,
    )
    competitors = market.get("competitor_comparison", [])
    competitor_lines = []
    for competitor in competitors:
        competitor_lines.append(
            f"{competitor.get('name', 'Competitor')} | {competitor.get('product', '')} | "
            f"Price: {competitor.get('pricing', 'Not verified')} | "
            f"Audience: {competitor.get('target_audience', '')} | "
            f"Strength: {competitor.get('strengths', '')} | "
            f"Gap: {competitor.get('weaknesses', '')} | "
            f"Source: {competitor.get('source_url', '')}"
        )
    _write_section(pdf, "Competitor comparison", "\n".join(competitor_lines), font_family, unicode_font)
    _write_section(
        pdf,
        "Audience, customer needs, and market gaps",
        "\n".join(
            [
                f"Target audience: {market.get('target_audience', 'Not specified.')}",
                "",
                "Customer pain points:",
                *[f"- {item}" for item in market.get("pain_points", [])],
                "",
                "Market gaps:",
                *[f"- {item}" for item in market.get("market_gaps", [])],
                "",
                "Research assumptions:",
                *[f"- {item}" for item in market.get("assumptions", [])],
            ]
        ),
        font_family,
        unicode_font,
    )
    _write_section(
        pdf,
        "Product strategy",
        "\n".join(
            [
                f"Brand: {product.get('brand_name', '')}",
                f"Tagline: {product.get('tagline', '')}",
                f"Image concept: {product.get('image_concept', '')}",
                f"Unique value proposition: {product.get('usp', '')}",
                "MVP features:",
                *[f"- {feature}" for feature in product.get("mvp_features", [])],
                f"Design direction: {product.get('design_direction', '')}",
            ]
        ),
        font_family,
        unicode_font,
    )

    rows = financials.get("quarterly_projections", [])
    financial_lines = [
        f"Unit economics ({financials.get('currency', 'INR')}): "
        f"CAC ₹{financials.get('cac', 0):,.0f}; COGS ₹{financials.get('cogs', 0):,.0f}; "
        f"logistics ₹{financials.get('logistics_per_unit', 0):,.0f}; "
        f"GST-inclusive retail price ₹{financials.get('retail_price', 0):,.0f}; "
        f"gross margin {financials.get('gross_margin_percent', 0):.1f}%.",
        f"Assumed GST rate: {financials.get('gst_rate_percent', 0):.0f}%; "
        f"India TAM: ₹{financials.get('tam_inr_crore', 0):,.1f} Cr; "
        f"modeled SAM: ₹{financials.get('sam_inr_crore', 0):,.1f} Cr; "
        f"rough funding ask: ₹{financials.get('funding_ask_inr', 0):,.0f}.",
        "",
        "Period | Revenue (₹L) | Costs (₹L) | Net profit (₹L)",
    ]
    for row in rows:
        financial_lines.append(
            f"Year {row.get('year')} Q{row.get('quarter')} | "
            f"₹{row.get('revenue', 0) / 100000:,.2f}L | "
            f"₹{row.get('costs', 0) / 100000:,.2f}L | "
            f"₹{row.get('net_profit', 0) / 100000:,.2f}L"
        )
    financial_lines.extend(
        ["", "Assumptions:", *[f"- {item}" for item in financials.get("assumptions", [])]]
    )
    _write_section(pdf, "Three-year financial projections", "\n".join(financial_lines), font_family, unicode_font)

    risk_lines = [
        f"Recommendation: {critic.get('recommendation', '')}",
        f"Readiness score: {critic.get('readiness_score', 0)}/100",
        critic.get("readiness_summary", ""),
        "",
    ]
    for index, risk in enumerate(critic.get("risks", []), start=1):
        risk_lines.append(
            f"{index}. [{risk.get('category', '')}] {risk.get('risk', '')} "
            f"(Likelihood: {risk.get('likelihood', '')}; impact: {risk.get('impact', '')})"
        )
        risk_lines.append(f"Mitigation: {risk.get('mitigation', '')}")
    _write_section(pdf, "Risk register and decision", "\n".join(risk_lines), font_family, unicode_font)

    playbook_lines = []
    for item in critic.get("bharat_growth_playbook", []):
        playbook_lines.extend(
            [
                f"{item.get('channel', 'Growth channel')}: {item.get('action', '')}",
                f"Success metric: {item.get('success_metric', '')}",
                "",
            ]
        )
    _write_section(
        pdf,
        "Bharat Reach & Viral Growth Playbook",
        "\n".join(playbook_lines),
        font_family,
        unicode_font,
    )

    sources = market.get("sources", [])
    _write_section(
        pdf,
        "Research sources",
        "\n".join(f"- {source}" for source in sources),
        font_family,
        unicode_font,
    )
    pdf.output(str(destination))
    return destination
