from __future__ import annotations

import re
import time
from collections.abc import Callable
from typing import Any

from tools.image_tool import describe_visual_concept, generate_product_mockup
from tools.search_tool import search_competitors


LOCAL_BENCHMARKS: dict[str, list[dict[str, str]]] = {
    "outdoor": [
        {"name": "Wildcraft India", "product": "Outdoor packs and travel gear", "pricing": "₹1,500–₹8,000 indicative; verify listing"},
        {"name": "Quechua / Decathlon India", "product": "Hiking packs and outdoor equipment", "pricing": "₹1,000–₹10,000 indicative; verify listing"},
        {"name": "Amazon.in / Flipkart", "product": "Marketplace alternatives and solar accessories", "pricing": "Seller and specification vary; check live listings"},
    ],
    "software": [
        {"name": "Zoho", "product": "India-built business and productivity software", "pricing": "Free and paid INR plans"},
        {"name": "Freshworks", "product": "India-founded customer and business software", "pricing": "Tiered plans; confirm current INR billing"},
        {"name": "Khatabook", "product": "Digital ledger and tools for Indian merchants", "pricing": "Plan and feature availability vary"},
    ],
    "food": [
        {"name": "The Whole Truth Foods", "product": "Indian D2C snacks and nutrition", "pricing": "₹30–₹500 indicative; verify pack and offer"},
        {"name": "Yoga Bar", "product": "Indian D2C nutrition and snacks", "pricing": "₹30–₹600 indicative; verify pack and offer"},
        {"name": "Amazon.in / Blinkit", "product": "Marketplace and quick-commerce substitutes", "pricing": "Location and seller vary; check live listings"},
    ],
    "health": [
        {"name": "boAt", "product": "India-market wearables and audio devices", "pricing": "₹1,000–₹10,000 indicative; verify model"},
        {"name": "Noise", "product": "India-market smartwatches and wearables", "pricing": "₹1,000–₹10,000 indicative; verify model"},
        {"name": "HealthifyMe", "product": "India-focused digital health and wellness", "pricing": "Plan-dependent; confirm current offer"},
    ],
    "home": [
        {"name": "Atomberg", "product": "India D2C energy-efficient home appliances", "pricing": "₹1,500–₹15,000 indicative; verify model"},
        {"name": "Wakefit", "product": "Indian home and sleep products", "pricing": "₹1,000–₹50,000 indicative; verify product"},
        {"name": "Amazon.in / Flipkart", "product": "Marketplace alternatives in home and kitchen", "pricing": "Seller and specification vary; check live listings"},
    ],
    "agri": [
        {"name": "Ecozen (Ecofrost)", "product": "Solar-powered cold-chain and farm solutions", "pricing": "Quote-based; verify capacity and service"},
        {"name": "Inficold", "product": "Thermal energy storage and cold-chain products", "pricing": "Quote-based; verify configuration"},
        {"name": "DeHaat", "product": "Indian farmer services and agricultural network", "pricing": "Service and region dependent"},
    ],
    "education": [
        {"name": "Physics Wallah", "product": "India-focused digital and hybrid learning", "pricing": "Course and exam dependent"},
        {"name": "LEAD Group", "product": "School learning and classroom products", "pricing": "Institution and package dependent"},
        {"name": "Teachmint", "product": "Digital tools for Indian educators", "pricing": "Plan and feature dependent"},
    ],
    "generic": [
        {"name": "Indian D2C category brands", "product": "Comparable Indian-made products and substitutes", "pricing": "Check current brand storefronts"},
        {"name": "Amazon.in", "product": "Marketplace products and customer alternatives", "pricing": "Seller, location, and offer vary"},
        {"name": "Flipkart", "product": "Marketplace products and customer alternatives", "pricing": "Seller, location, and offer vary"},
    ],
}

STOP_WORDS = {
    "a", "an", "and", "are", "for", "from", "in", "into", "of", "on", "or",
    "powered", "product", "smart", "startup", "the", "to", "with", "using",
    "india", "indian", "bharat", "tier", "students", "farmers",
}

PROFILE: dict[str, dict[str, float | str]] = {
    "outdoor": {"price": 8999, "cogs": 3350, "cac": 650, "logistics": 240, "initial_units": 120, "growth": 1.20, "fixed_cost": 420000, "recurring": 1, "gst": 18, "tam_customers": 2500000, "tam_spend": 6000},
    "software": {"price": 699, "cogs": 85, "cac": 1200, "logistics": 0, "initial_units": 280, "growth": 1.25, "fixed_cost": 680000, "recurring": 3, "gst": 18, "tam_customers": 3000000, "tam_spend": 8400},
    "food": {"price": 299, "cogs": 105, "cac": 65, "logistics": 38, "initial_units": 650, "growth": 1.18, "fixed_cost": 500000, "recurring": 1, "gst": 5, "tam_customers": 15000000, "tam_spend": 3600},
    "health": {"price": 2999, "cogs": 950, "cac": 600, "logistics": 110, "initial_units": 220, "growth": 1.20, "fixed_cost": 560000, "recurring": 1, "gst": 18, "tam_customers": 12000000, "tam_spend": 3000},
    "home": {"price": 4999, "cogs": 1800, "cac": 700, "logistics": 260, "initial_units": 180, "growth": 1.17, "fixed_cost": 540000, "recurring": 1, "gst": 18, "tam_customers": 10000000, "tam_spend": 5000},
    "agri": {"price": 145000, "cogs": 82000, "cac": 12500, "logistics": 8500, "initial_units": 22, "growth": 1.16, "fixed_cost": 1250000, "recurring": 1, "gst": 18, "tam_customers": 400000, "tam_spend": 145000},
    "education": {"price": 599, "cogs": 65, "cac": 450, "logistics": 0, "initial_units": 420, "growth": 1.23, "fixed_cost": 620000, "recurring": 3, "gst": 18, "tam_customers": 18000000, "tam_spend": 7188},
    "generic": {"price": 2499, "cogs": 980, "cac": 480, "logistics": 180, "initial_units": 210, "growth": 1.18, "fixed_cost": 500000, "recurring": 1, "gst": 18, "tam_customers": 2000000, "tam_spend": 3000},
}


def _category(idea: str) -> str:
    lowered = idea.casefold()
    if any(word in lowered for word in ("farmer", "farming", "agriculture", "agri ", "cold-storage", "cold storage", "mandi", "crop", "kisan", "krishi")):
        return "agri"
    if any(word in lowered for word in ("tutor", "student", "school", "learning", "education", "edtech", "vernacular", "classroom", "tuition")):
        return "education"
    if any(word in lowered for word in ("saas", "software", "app ", "application", "platform", "dashboard", "workflow", "subscription", "marketplace", "automation", "productivity")):
        return "software"
    if any(word in lowered for word in ("snack", "food", "drink", "beverage", "coffee", "tea", "protein", "meal", "recipe", "bakery")):
        return "food"
    if any(word in lowered for word in ("health", "fitness", "wellness", "medical", "therapy", "recovery", "sleep", "wearable", "mental health")):
        return "health"
    if any(word in lowered for word in ("home", "kitchen", "furniture", "cleaning", "garden", "lighting", "household")):
        return "home"
    if any(word in lowered for word in ("hiker", "hiking", "backpack", "camping", "outdoor", "trail", "climbing", "travel", "solar-powered", "solar powered")):
        return "outdoor"
    return "generic"


def _idea_words(idea: str) -> list[str]:
    words = re.findall(r"[A-Za-z0-9]+", idea)
    return [word for word in words if word.casefold() not in STOP_WORDS and len(word) > 2]


def _brand(idea: str, category: str) -> str:
    lowered = idea.casefold()
    if category == "outdoor" and any(word in lowered for word in ("solar", "power", "battery", "charge")):
        return "SuryaPath"
    if category == "outdoor":
        return "YatraSaathi"
    if category == "agri":
        return "KisanKool" if any(word in lowered for word in ("cold", "storage", "cool")) else "KrishiSetu"
    if category == "education":
        return "VidyaSetu"
    if category == "software":
        return "KaaryaSetu"
    if category == "food":
        return "SwaadSutra"
    if category == "health":
        return "ArogyaBand" if "band" in lowered else "SwasthyaSaathi"
    if category == "home":
        return "GharSutra"
    words = _idea_words(idea)
    stem = words[0].capitalize() if words else "Aarambh"
    return f"{stem}Saathi"


def _features(idea: str, category: str) -> list[str]:
    lowered = idea.casefold()
    if category == "agri":
        return [
            "Solar-assisted cooling designed for Indian summer heat and grid interruptions",
            "Modular, low-maintenance storage for small farm and FPO pilots",
            "Temperature alerts over WhatsApp and low-bandwidth mobile networks",
            "Mandi-linked harvest planning to reduce post-harvest spoilage",
            "Service, financing, and seasonal-language onboarding for local operators",
        ]
    if category == "education":
        return [
            "Bilingual lesson flow with a regional-language-first onboarding",
            "Low-bandwidth Android learning with downloadable practice",
            "Short concept lessons mapped to the student's current level",
            "UPI-enabled affordable family or small-group plans",
            "Teacher progress summaries and safe study reminders",
        ]
    if category == "outdoor":
        features = ["Monsoon-ready, weather-resistant modular storage", "Ergonomic carry system designed for long Indian trail days", "Repairable construction using durable materials"]
        if any(word in lowered for word in ("solar", "power", "battery", "charge")):
            features.insert(0, "Integrated solar charging with a USB-C power bank")
        else:
            features.insert(0, "Trail-ready organization for Indian outdoor essentials")
        if any(word in lowered for word in ("hiker", "hiking", "trail", "camping")):
            features.append("Quick-access hydration and trail essentials")
        return features[:5]
    if category == "software":
        return ["Low-bandwidth, Android-first experience with simple onboarding", "Regional-language labels and WhatsApp-friendly sharing", "UPI-ready plans and clear INR pricing", "Role-based workflows with useful reminders", "Exportable reports and Indian business tool integrations"]
    if category == "food":
        return ["Clearly labeled ingredients and nutrition", "Convenient, shelf-stable single-serve format", "Multiple flavors for repeat purchase", "Responsible sourcing and batch traceability", "Variety pack for first-time customers"]
    if category == "health":
        return ["Daily posture and wellness prompts in simple, accessible language", "Comfortable all-day fit for Indian climates", "Privacy-first activity tracking and user-controlled data", "Evidence-aware Ayurvedic wellness education", "Clear safety guidance and customer support"]
    if category == "home":
        return ["Tool-free setup designed for everyday use", "Durable materials with replaceable components", "Compact footprint for modern homes", "Low-energy operation where applicable", "Clear care and troubleshooting guide"]
    words = _idea_words(idea)
    focus = " ".join(words[:2]).lower() or "everyday"
    return [f"Purpose-built {focus} experience", "Simple setup and intuitive everyday use", "Durable, repairable design", "Transparent quality and sourcing information", "Early-customer feedback loop for the next release"]


def _tagline(idea: str, category: str) -> str:
    if category == "agri":
        return "Thandi fasal. Behtar kal." if any(word in idea.casefold() for word in ("cold", "storage", "cool")) else "Har kisan ke saath, har mausam."
    if category == "education":
        return "Har bhasha mein seekho. Apni raftaar se badho."
    if category == "outdoor":
        return "Suraj se shakti. Safar behtar." if any(word in idea.casefold() for word in ("solar", "power", "battery", "charge")) else "Bahar niklo. Aage badho."
    if category == "software":
        return "Kam uljhan. Zyada kaam ki pragati."
    if category == "food":
        return "Asli swaad. Roz ki zindagi ke liye."
    if category == "health":
        return "Roz ke chhote kadam. Behtar sehat."
    if category == "home":
        return "Ghar ke liye soch-samajh kar bana."
    focus = " ".join(_idea_words(idea)[:2]).lower() or "your next idea"
    return f"India ke liye {focus} ka ek behtar tareeka."


def _market_research(idea: str, category: str, on_event: Callable[[str], None] | None) -> dict[str, Any]:
    query = f"{idea} India competitors pricing Amazon.in Flipkart"
    results, search_status = search_competitors(query, timeout=2)
    if on_event:
        if results:
            on_event(f"Market Research Strategist · DuckDuckGo returned {len(results)} current search results.")
        else:
            on_event("Market Research Strategist · Search unavailable; using offline Indian category benchmarks.")

    audience = {
        "outdoor": "Urban Indian hikers and weekend travelers; test premium demand in Tier-1 cities and value-led adoption in Tier-2 hubs",
        "software": "Indian SMBs and independent operators seeking affordable, mobile-first tools with UPI payments",
        "food": "Indian D2C and quick-commerce shoppers seeking convenient, clearly labeled products",
        "health": "Indian urban and semi-urban consumers seeking accessible, evidence-aware everyday wellness",
        "home": "Indian households seeking practical, energy-conscious products for apartments and family homes",
        "agri": "Small and marginal farmers, FPOs, and agri-traders in produce clusters; pilot across one crop and district",
        "education": "Tier-2 and Tier-3 students and families seeking affordable, bilingual learning on Android phones",
        "generic": f"Early adopters in India interested in {idea.strip().rstrip('.')}",
    }[category]
    pain_points = {
        "outdoor": ["Imported outdoor gear can be expensive relative to local purchasing power", "Monsoon, heat, and long-distance travel test product durability", "Buyers compare value across Amazon.in, Flipkart, and specialist stores"],
        "software": ["Indian SMBs need simple onboarding and predictable INR pricing", "Patchy connectivity and older Android devices constrain usage", "UPI payments and local-language support are expected, not optional"],
        "food": ["D2C discovery is easy but repeat purchase and contribution margin are hard", "Customers need clear FSSAI, ingredient, and allergen information", "Quick-commerce discounts and last-mile fees can erode margins"],
        "health": ["Wellness claims need to be evidence-aware and culturally credible", "Consumers expect affordable pricing, privacy, and local support", "Trust is hard to establish across online-first health brands"],
        "home": ["Indian power, space, and climate conditions vary widely", "Installation, service coverage, and spare parts influence trust", "Marketplace discounting makes price and quality comparisons difficult"],
        "agri": ["Smallholders face high spoilage, seasonal cash flow, and limited cold-chain access", "Grid reliability, service distance, and upfront capital constrain adoption", "Farmer trust and ROI evidence vary by crop, district, and season"],
        "education": ["Tier-2/3 learners need affordable content that works on low-end phones", "English-first material can exclude students more comfortable in regional languages", "Families need visible learning progress and trusted outcomes before paying"],
        "generic": [f"Customers need a clearer solution for the problem behind {idea}", "New brands must earn trust against familiar Indian and marketplace alternatives", "Price, distribution, and product fit need validation by city tier"],
    }[category]
    gaps = {
        "outdoor": ["Offer locally serviceable, monsoon-tested gear at a transparent INR price", "Validate weight, durability, and willingness to pay in a paid pilot"],
        "software": ["Build a narrow Android-first workflow with UPI billing and useful regional-language support", "Test adoption and retention with Indian SMBs before adding integrations"],
        "food": ["Differentiate through a specific Indian ingredient, format, or regional taste", "Prove repeat orders and positive contribution after GST, shipping, and marketplace fees"],
        "health": ["Pair practical daily routines with evidence-aware claims and Indian customer support", "Validate device comfort and privacy before making health outcome claims"],
        "home": ["Design for Indian heat, power variation, and serviceability", "Test installation, replacement parts, and landed cost by city tier"],
        "agri": ["Demonstrate crop-specific spoilage reduction and payback with a local FPO pilot", "Bundle financing, service response, and WhatsApp alerts for underserved districts"],
        "education": ["Combine regional-language explanations, offline access, and measurable practice", "Prove learning progress and family willingness to pay in Tier-2/3 cohorts"],
        "generic": ["Choose one underserved Indian buyer segment and one launch district or city", "Prove willingness to pay and repeat usage before scaling marketplaces"],
    }[category]

    if results:
        competitors = [
            {
                "name": item["title"],
                "product": item["snippet"][:180] or "Related result; verify product fit",
                "pricing": "See source; verify current price",
                "target_audience": audience,
                "strengths": "Current web result relevant to this idea",
                "weaknesses": "Positioning and product fit require manual verification",
                "source_url": item["url"],
            }
            for item in results[:5]
        ]
        sources = [f"{item['title']} — {item['url']}" for item in results[:5]]
        assumptions = ["Search results are leads, not verified market research; validate product fit, current INR pricing, and city-tier relevance."]
        summary = (
            f"Live search found {len(results)} potentially relevant pages for **{idea}**. "
            "The competitor list is a set of research leads; confirm that each page describes "
            "a direct competitor before using it in a launch decision."
        )
    else:
        competitors = [
            {
                **item,
                "target_audience": audience,
                "strengths": "Established category presence or common substitute",
                "weaknesses": "Specific product overlap has not been researched",
                "source_url": "Offline benchmark — verify before relying on this comparison",
            }
            for item in LOCAL_BENCHMARKS[category]
        ]
        sources = []
        assumptions = [
            "Offline Indian category benchmarks are directional examples, not live competitor or pricing research.",
            "Validate the target segment, willingness to pay, and competitor set with customers in target Indian cities or districts.",
            "UPI and smartphone adoption are distribution hypotheses; test conversion, language preference, and connectivity locally.",
        ]
        summary = (
            f"Offline market scan for **{idea}**: this is a directional category brief, "
            "not verified market research or a live market-size estimate. Indian competitor "
            "examples and pricing need verification; validate Tier-1 versus Tier-2/3 demand "
            "and UPI adoption with target customers."
        )
    return {
        "summary_markdown": summary,
        "competitor_comparison": competitors,
        "target_audience": audience,
        "pain_points": pain_points,
        "market_gaps": gaps,
        "sources": sources,
        "assumptions": assumptions,
        "search_status": search_status,
        "india_context": (
            "India-first hypothesis: compare Tier-1 willingness to pay with Tier-2/3 reach, "
            "mobile/UPI onboarding, regional-language needs, and marketplace economics. "
            "Benchmark Indian D2C brands alongside Amazon.in and Flipkart listings; seller, "
            "discount, delivery, and live pricing vary."
        ),
    }


def _financial_projection(category: str) -> dict[str, Any]:
    profile = PROFILE[category]
    price = float(profile["price"])
    cogs = float(profile["cogs"])
    cac = float(profile["cac"])
    logistics = float(profile["logistics"])
    gst_percent = float(profile["gst"])
    initial_units = float(profile["initial_units"])
    growth = float(profile["growth"])
    fixed_cost = float(profile["fixed_cost"])
    recurring = float(profile["recurring"])
    tam_customers = int(profile["tam_customers"])
    annual_spend = float(profile["tam_spend"])
    net_price = price / (1 + gst_percent / 100)
    gross_margin = (net_price - cogs) / net_price * 100
    estimated_tam = tam_customers * annual_spend
    funding_ask = round(
        (
            initial_units * 3 * (cogs + logistics)
            + fixed_cost * 6
            + initial_units * 3 * cac
        )
        / 100000
    ) * 100000
    projections: list[dict[str, float | int]] = []
    previous_units = 0.0
    for quarter_index in range(12):
        year, quarter = divmod(quarter_index, 4)
        year += 1
        units = round(initial_units * (growth**quarter_index))
        new_customers = max(0, units - round(previous_units * (0.82 if recurring == 3 else 0)))
        revenue = round(units * net_price * recurring, 2)
        gst_collected = round(units * (price - net_price) * recurring, 2)
        direct_costs = units * (cogs + logistics) * recurring
        acquisition_cost = new_customers * cac
        operating_costs = fixed_cost * (1 + year * 0.12)
        total_costs = round(direct_costs + acquisition_cost + operating_costs, 2)
        projections.append(
            {
                "year": year,
                "quarter": quarter + 1,
                "revenue": revenue,
                "costs": total_costs,
                "net_profit": round(revenue - total_costs, 2),
                "gst_collected": gst_collected,
            }
        )
        previous_units = float(units)
    break_even_quarter = next(
        (f"Y{row['year']} Q{row['quarter']}" for row in projections if float(row["net_profit"]) > 0),
        "Beyond 3Y",
    )
    monthly_cac_budget = round((initial_units * cac) / 3)
    return {
        "currency": "INR",
        "cac": cac,
        "cogs": cogs,
        "logistics_per_unit": logistics,
        "retail_price": price,
        "retail_price_includes_gst": True,
        "gst_rate_percent": gst_percent,
        "net_revenue_per_unit": round(net_price, 2),
        "gross_margin_percent": round(gross_margin, 1),
        "contribution_margin_percent": round(
            (net_price - cogs - logistics) / net_price * 100, 1
        ),
        "tam_inr_crore": round(estimated_tam / 10000000, 1),
        "sam_inr_crore": round(estimated_tam * 0.1 / 10000000, 1),
        "funding_ask_inr": int(funding_ask),
        "break_even_quarter": break_even_quarter,
        "monthly_cac_budget": monthly_cac_budget,
        "model_params": {
            "initial_units": initial_units,
            "growth": growth,
            "fixed_cost": fixed_cost,
            "recurring": recurring,
        },
        "quarterly_projections": projections,
        "assumptions": [
            "All figures are illustrative INR estimates, not company results, a valuation, or financial advice.",
            f"Retail price is treated as GST-inclusive at an assumed {gst_percent:.0f}% rate; verify product classification, invoicing, input credits, and current GST treatment with a qualified Indian tax professional.",
            "COGS and logistics are modeled net of recoverable input GST; logistics, returns, marketplace commissions, discounts, working-capital interest, income tax, and founder salary may vary materially.",
            "Category assumptions are directional; replace them with Indian supplier quotes, 3PL quotes, paid CAC tests, and city-specific customer evidence.",
            f"TAM assumes {tam_customers:,} potential Indian buyers at ₹{annual_spend:,.0f} annual category spend; SAM is a modeled 10% serviceable slice, not a researched market statistic.",
            f"Funding ask is a rough 6-month runway plus a three-quarter initial inventory and acquisition buffer: ₹{funding_ask:,.0f}; it is not a fundraising recommendation.",
            "Quarterly revenue excludes output GST (a tax collected, not company revenue); costs include modeled GST-exclusive product and shipping economics.",
            "Quarterly demand compounds from a small starting cohort; fixed costs are a lean operating budget and exclude financing costs and income taxes.",
            "For subscriptions, the monthly GST-inclusive price and cost assumptions are multiplied by three months per quarter; active accounts drive customer counts.",
        ],
    }


def simulate_what_if_financials(
    base_financials: dict[str, Any],
    retail_price: float,
    cogs: float,
    monthly_cac_budget: float,
) -> dict[str, Any]:
    """Recalculate 3-year quarterly projections, margins, and break-even from live sliders."""
    price = max(1.0, float(retail_price))
    unit_cogs = max(0.0, float(cogs))
    monthly_budget = max(0.0, float(monthly_cac_budget))

    gst_percent = float(base_financials.get("gst_rate_percent", 18))
    logistics = float(base_financials.get("logistics_per_unit", 0))
    cac = max(1.0, float(base_financials.get("cac", 500)))
    params = base_financials.get("model_params", {})
    base_initial_units = float(params.get("initial_units", 200))
    growth = float(params.get("growth", 1.18))
    fixed_cost = float(params.get("fixed_cost", 500000))
    recurring = float(params.get("recurring", 1))

    net_price = price / (1 + gst_percent / 100)
    gross_margin = (net_price - unit_cogs) / net_price * 100
    contribution_margin = (net_price - unit_cogs - logistics) / net_price * 100

    # Higher monthly acquisition budget scales customer acquisition around the baseline cohort
    base_monthly_budget = max(1.0, (base_initial_units * cac) / 3)
    budget_multiplier = max(0.25, min(3.5, monthly_budget / base_monthly_budget))
    scaled_initial_units = max(1.0, base_initial_units * (0.45 + 0.55 * budget_multiplier))

    projections: list[dict[str, float | int]] = []
    previous_units = 0.0
    for quarter_index in range(12):
        year, quarter = divmod(quarter_index, 4)
        year += 1
        units = round(scaled_initial_units * (growth**quarter_index))
        new_customers = max(0, units - round(previous_units * (0.82 if recurring == 3 else 0)))
        revenue = round(units * net_price * recurring, 2)
        gst_collected = round(units * (price - net_price) * recurring, 2)
        direct_costs = units * (unit_cogs + logistics) * recurring
        acquisition_cost = max(monthly_budget * 3, new_customers * cac)
        operating_costs = fixed_cost * (1 + year * 0.12)
        total_costs = round(direct_costs + acquisition_cost + operating_costs, 2)
        projections.append(
            {
                "year": year,
                "quarter": quarter + 1,
                "revenue": revenue,
                "costs": total_costs,
                "net_profit": round(revenue - total_costs, 2),
                "gst_collected": gst_collected,
            }
        )
        previous_units = float(units)

    break_even_quarter = next(
        (f"Y{row['year']} Q{row['quarter']}" for row in projections if float(row["net_profit"]) > 0),
        "Beyond 3Y",
    )
    return {
        **base_financials,
        "retail_price": price,
        "cogs": unit_cogs,
        "monthly_cac_budget": round(monthly_budget),
        "net_revenue_per_unit": round(net_price, 2),
        "gross_margin_percent": round(gross_margin, 1),
        "contribution_margin_percent": round(contribution_margin, 1),
        "break_even_quarter": break_even_quarter,
        "quarterly_projections": projections,
    }


def _advantages_and_disadvantages(
    idea: str,
    category: str,
    financials: dict[str, Any],
    market: dict[str, Any],
) -> tuple[list[str], list[str]]:
    lowered = idea.casefold()
    margin = float(financials.get("gross_margin_percent", 0))
    logistics = float(financials.get("logistics_per_unit", 0))
    focus = " ".join(_idea_words(idea)[:3]).lower() or idea.strip()

    category_pros: dict[str, list[str]] = {
        "agri": [
            f"Addresses post-harvest spoilage directly for {focus} in underserved rural clusters.",
            "High perceived ROI for farmers and FPOs when crop shelf-life and mandi pricing improve.",
            "Strong alignment with Indian agri-modernization schemes, FPO networks, and rural financing.",
        ],
        "education": [
            f"Zero physical inventory or shipping overhead for {focus}, enabling fast Tier-2/3 scaling.",
            "Recurring subscription model with UPI autopay supports predictable monthly revenue.",
            "Bilingual and regional-language delivery unlocks a massive non-English student base.",
        ],
        "software": [
            f"High software gross margin ({margin:.1f}%) with zero per-unit logistics cost.",
            "Fast iteration cycles via Android-first and WhatsApp-integrated workflows.",
            "Recurring SaaS billing creates compounding retention as SMB workflows standardize.",
        ],
        "food": [
            f"High repeat-purchase frequency and impulse discovery on quick-commerce for {focus}.",
            "Lower 5% GST slab supports accessible retail pricing across urban and Tier-2 markets.",
            "Strong D2C storytelling potential around clean ingredients and regional taste.",
        ],
        "health": [
            f"Growing preventive-wellness spend in urban India creates strong demand for {focus}.",
            f"Healthy gross margin (~{margin:.1f}%) leaves room for creator-led education and retention.",
            "Daily habit loops build long-term brand trust and accessory/subscription upsells.",
        ],
        "home": [
            f"Practical everyday utility gives {focus} broad appeal across Indian apartment households.",
            "Energy-efficient and durable positioning justifies premium pricing over generic imports.",
            "Clear before/after demonstration makes video and Reels marketing highly effective.",
        ],
        "outdoor": [
            f"Rising weekend trekking and domestic travel culture boosts demand for {focus}.",
            "Weather-resistant, locally repairable build differentiates from fragile marketplace imports.",
            "High average order value supports healthy unit contribution even with D2C shipping.",
        ],
        "generic": [
            f"Focused positioning around {focus} targets an underserved Indian buyer segment.",
            f"Modeled gross margin of {margin:.1f}% provides initial room for customer acquisition tests.",
            "Lean MVP scope allows rapid validation in one launch city before scaling inventory.",
        ],
    }

    category_cons: dict[str, list[str]] = {
        "agri": [
            "High upfront hardware cost and seasonal farmer cash flows lengthen the sales cycle.",
            f"Heavy per-unit logistics (₹{logistics:,.0f}/unit) and rural after-sales service strain margins.",
            "Adoption depends on local trust, FPO buy-in, and field demonstrations before purchase.",
        ],
        "education": [
            "Crowded edtech market with low switching costs and high parent skepticism on outcomes.",
            "Paid conversion on Android in Tier-2/3 cities requires low-friction UPI pricing and proof.",
            "Strict DPDP Act child-data protections and advertising norms restrict aggressive growth tactics.",
        ],
        "software": [
            "High customer acquisition cost relative to entry INR pricing requires strong retention.",
            "Indian SMBs often resist paid software when free WhatsApp or spreadsheet workarounds exist.",
            "Patchy connectivity and older Android devices demand extra engineering for offline resilience.",
        ],
        "food": [
            "Thin unit margins after quick-commerce commissions, cold/ambient shipping, and discounts.",
            "Mandatory FSSAI licensing, shelf-life stability, and batch quality controls slow launches.",
            "High brand-switching behavior makes repeat-order retention expensive.",
        ],
        "health": [
            "Medical or therapeutic claims face strict regulatory scrutiny and high consumer skepticism.",
            "Hardware/wearable returns, warranty support, and battery/sensor quality add operational risk.",
            "Requires sustained clinical or evidence-backed credibility to compete with boAt/Noise.",
        ],
        "home": [
            "Bulky shipping and reverse-logistics damage can erode contribution margin outside metros.",
            "Requires reliable installation and spare-parts service coverage to earn household trust.",
            "Heavy price-driven competition on Amazon.in and Flipkart.",
        ],
        "outdoor": [
            "Seasonal demand spikes around holidays and monsoon/winter trekking windows.",
            "Niche outdoor segment in India limits immediate TAM compared to mass consumer categories.",
            "Consumers compare durability and price closely against established Decathlon/Wildcraft gear.",
        ],
        "generic": [
            f"Customer willingness to pay for {focus} is unvalidated against familiar substitutes.",
            "Marketplace commissions and interstate shipping can compress contribution margins.",
            "Earning initial brand trust requires localized proof and responsive customer support.",
        ],
    }

    advantages = list(category_pros[category])
    disadvantages = list(category_cons[category])

    if "solar" in lowered:
        advantages.append("Solar-powered operation reduces grid dependency and resonates strongly with off-grid/outdoor buyers.")
        disadvantages.append("Solar panel efficiency drops in overcast/monsoon weather and adds hardware BOM cost.")
    if any(w in lowered for w in ("ai", "tutor", "smart", "automated")):
        advantages.append("AI personalization adapts to individual user needs at low marginal compute cost.")
        disadvantages.append("AI output accuracy, hallucinations, or latency issues can quickly erode user trust.")
    if any(w in lowered for w in ("vernacular", "regional", "bhasha", "tier-2", "tier 2")):
        advantages.append("Vernacular-first UX unlocks high-growth Tier-2/3 audiences ignored by English-only rivals.")
        disadvantages.append("Maintaining accurate translations and voice/text support across multiple Indian languages adds ops overhead.")
    if market.get("sources"):
        advantages.append("Live web competitor signals exist, confirming active market interest in this space.")
    else:
        disadvantages.append("Competitor pricing and demand rely on offline benchmarks and still need live market validation.")

    return advantages[:5], disadvantages[:5]


def _idea_accuracy_breakdown(
    idea: str,
    category: str,
    market: dict[str, Any],
    financials: dict[str, Any],
    readiness_score: int,
) -> tuple[int, list[dict[str, int | str]]]:
    lowered = idea.casefold()
    words = _idea_words(idea)
    gross_margin = float(financials.get("gross_margin_percent", 50))
    contribution = float(financials.get("contribution_margin_percent", 40))

    market_fit = 62
    if category != "generic":
        market_fit += 12
    if len(words) >= 3:
        market_fit += 6
    if market.get("sources"):
        market_fit += 10
    market_fit = max(30, min(95, market_fit))

    economics_score = round(max(30, min(95, 35 + gross_margin * 0.45 + max(0.0, contribution) * 0.2)))

    scalability = 64
    if category in ("software", "education", "food"):
        scalability += 14
    elif category in ("health", "home"):
        scalability += 8
    if any(w in lowered for w in ("ai", "app", "vernacular", "tier-2", "tier 2", "upi", "digital")):
        scalability += 8
    if category == "agri":
        scalability -= 4
    scalability = max(30, min(95, scalability))

    feasibility = max(30, min(95, readiness_score + (8 if category in ("software", "food", "outdoor") else 2)))

    regulatory = 78
    if category in ("health", "food"):
        regulatory -= 20
    elif category in ("agri", "education"):
        regulatory -= 12
    if "regulat" in lowered or "medical" in lowered:
        regulatory -= 8
    regulatory = max(30, min(95, regulatory))

    breakdown: list[dict[str, int | str]] = [
        {"dimension": "Market fit", "accuracy": market_fit},
        {"dimension": "Unit economics", "accuracy": economics_score},
        {"dimension": "Bharat scalability", "accuracy": scalability},
        {"dimension": "Execution feasibility", "accuracy": feasibility},
        {"dimension": "Regulatory readiness", "accuracy": regulatory},
    ]
    overall = round(sum(int(item["accuracy"]) for item in breakdown) / len(breakdown))
    return overall, breakdown


def _risk_assessment(
    idea: str,
    category: str,
    market: dict[str, Any],
    financials: dict[str, Any] | None = None,
) -> dict[str, Any]:
    lowered = idea.casefold()
    risks = [
        {
            "category": "Technical",
            "risk": "The MVP may underperform in real customer conditions or require more engineering than estimated.",
            "likelihood": "Medium",
            "impact": "High",
            "mitigation": "Build one measurable prototype and run task-based tests with 8-12 target users before expanding scope.",
        },
        {
            "category": "Market",
            "risk": "The target buyer may prefer a familiar substitute or may not pay the assumed price.",
            "likelihood": "High",
            "impact": "High",
            "mitigation": "Interview target customers, test a priced landing page, and secure pilot or pre-order evidence.",
        },
        {
            "category": "Financial",
            "risk": "Customer acquisition, returns, or supplier costs could erase the estimated contribution margin.",
            "likelihood": "Medium",
            "impact": "High",
            "mitigation": "Obtain written supplier quotes and run a capped acquisition test; review contribution margin weekly.",
        },
        {
            "category": "Legal",
            "risk": "Indian GST classification, Legal Metrology declarations, consumer-protection rules, or product claims may create launch exposure.",
            "likelihood": "Medium",
            "impact": "High",
            "mitigation": "Check GST/HSN classification, packaged-goods declarations, trademark availability, and applicable BIS/FSSAI/sector rules with qualified Indian advisers before launch.",
        },
        {
            "category": "Operational",
            "risk": "Interstate shipping, returns, service coverage, or marketplace commissions may erase margin outside the launch city.",
            "likelihood": "Medium",
            "impact": "Medium",
            "mitigation": "Pilot in one city or district, obtain India-specific 3PL and reverse-logistics quotes, and set quality and support SLAs before expanding.",
        },
    ]
    if category == "health" or any(word in lowered for word in ("medical", "therapy", "diagnos", "treat")):
        risks[3]["risk"] = "Health-related claims, safety, privacy, and potential medical-device rules may block or delay launch."
        risks[3]["mitigation"] = "Avoid unsubstantiated medical claims; obtain qualified regulatory and privacy review before user testing or sale."
    elif category == "food":
        risks[3]["risk"] = "Food safety, ingredient labeling, allergen controls, and local manufacturing rules may delay launch."
        risks[3]["mitigation"] = "Confirm labeling and food-safety requirements with a qualified local specialist and audit the production partner."
    elif category == "software":
        risks[0]["risk"] = "Reliability, account security, or integration gaps may erode trust during onboarding."
        risks[0]["mitigation"] = "Ship a low-bandwidth Android-first pilot, test access controls and failure recovery, and review DPDP Act obligations and data retention with counsel."
    elif category == "agri":
        risks[0]["risk"] = "Cooling performance, service access, or seasonal utilization may fail under local farm and power conditions."
        risks[0]["mitigation"] = "Run a crop-cycle pilot with an FPO, measure temperature and avoided spoilage, and prove farmer payback before manufacturing at scale."
        risks[2]["risk"] = "High upfront equipment cost, seasonal cash flow, or subsidy uncertainty may prevent farmer adoption."
        risks[2]["mitigation"] = "Validate willingness to pay with farmers and FPOs; model financing without relying on unconfirmed subsidies."
        risks[3]["risk"] = "Electrical safety, equipment certification, installation, and after-sales coverage may delay deployment."
        risks[3]["mitigation"] = "Check applicable BIS/electrical requirements and local installation rules; provide documented commissioning and district-level service coverage."
    elif category == "education":
        risks[1]["risk"] = "Families may not renew if learning outcomes, language fit, or teacher trust are not demonstrated."
        risks[1]["mitigation"] = "Run a measured 6-week cohort with parents and teachers; publish learning progress and test a modest UPI-paid plan."
        risks[3]["risk"] = "Student-data handling, child safety, advertising, or education-related claims may breach Indian requirements or erode parent trust."
        risks[3]["mitigation"] = "Minimize child data, implement age-appropriate safety and parental controls, review the DPDP Act and applicable education/advertising rules, and avoid guaranteed-outcome claims."
    if category == "food":
        risks[3]["risk"] = "FSSAI licensing, label declarations, allergens, and manufacturing controls are mandatory launch gates."
        risks[3]["mitigation"] = "Confirm the correct FSSAI license, label, allergen controls, and contract-manufacturer compliance with a qualified Indian specialist."
    if not market.get("sources"):
        risks[1]["risk"] += " The offline competitor scan is unverified."
        risks[1]["mitigation"] += " Verify three direct competitors and their live prices before committing launch spend."
    score = 58
    if market.get("sources"):
        score += 7
    if category != "generic":
        score += 5
    if category in ("health", "agri", "education") or "regulat" in lowered:
        score -= 8
    score = max(20, min(82, score))
    recommendation = "Conditional Go" if score >= 55 else "No-Go until key risks are tested"
    summary = (
        f"Readiness is {score}/100 based on a focused India-first MVP and directional INR economics. "
        "This is a local heuristic, not verified market research or a human diligence review; validate demand, unit economics, GST, and compliance."
    )
    growth_playbook = [
        {
            "channel": "WhatsApp commerce",
            "action": "Recruit 20–30 target buyers into a consent-based WhatsApp pilot; publish a regional-language product explainer and answer FAQs.",
            "success_metric": "Track qualified leads, conversation-to-order conversion, and referral orders weekly.",
        },
        {
            "channel": "Instagram Reels",
            "action": "Publish three short demos each week: problem, product-in-use, and customer proof; test creator partnerships in one launch city.",
            "success_metric": "Compare cost per qualified lead, saves, and attributed purchases across creative variants.",
        },
        {
            "channel": "Regional-language reach",
            "action": "Translate onboarding, support macros, and campaign creatives into the top two languages of the pilot district; use native reviewers.",
            "success_metric": "A/B test activation and support-resolution rates by language before expanding translation.",
        },
        {
            "channel": "ONDC and quick commerce",
            "action": "Assess ONDC seller-network fit for eligible products; for fast-moving categories, compare one quick-commerce pilot with D2C and marketplace fees.",
            "success_metric": "Compare net contribution after commissions, fulfillment, discounts, returns, and repeat purchase.",
        },
        {
            "channel": "Tier-2/3 expansion",
            "action": "Prove retention and service in one Tier-1 or district hub, then add one nearby Tier-2/3 cluster with a local partner.",
            "success_metric": "Expand only when contribution stays positive and on-time delivery/support meet the pilot SLA.",
        },
    ]
    advantages, disadvantages = _advantages_and_disadvantages(
        idea, category, financials or {}, market
    )
    overall_accuracy, accuracy_breakdown = _idea_accuracy_breakdown(
        idea, category, market, financials or {}, score
    )
    return {
        "advantages": advantages,
        "disadvantages": disadvantages,
        "idea_accuracy_score": overall_accuracy,
        "idea_accuracy_breakdown": accuracy_breakdown,
        "risks": risks,
        "readiness_score": score,
        "recommendation": recommendation,
        "readiness_summary": summary,
        "bharat_growth_playbook": growth_playbook,
    }


def _startup_india_advisor(
    idea: str, category: str, financials: dict[str, Any]
) -> dict[str, Any]:
    lowered = idea.casefold()
    gst_rate = float(financials.get("gst_rate_percent", 18))

    grants: list[dict[str, str]] = [
        {
            "name": "Startup India Seed Fund Scheme (SISFS)",
            "support": "Up to ₹20L grant for proof-of-concept / prototype & up to ₹50L via convertible debentures",
            "fit": "Strong fit — apply through a DPIIT-approved incubator in your state.",
        },
        {
            "name": "NIDHI-PRAYAS (DST)",
            "support": "Up to ₹10L prototype development grant for hardware & physical/deep-tech MVPs",
            "fit": (
                "High fit for physical prototyping and field trials."
                if category in ("agri", "outdoor", "home", "health")
                else "Applicable if building an IoT/hardware companion device."
            ),
        },
        {
            "name": "State Startup Missions (Karnataka Elevate / T-Hub / iStart Rajasthan)",
            "support": "₹5L–₹25L non-dilutive innovation grant + subsidized co-working & cloud credits",
            "fit": "Recommended — register with your home state's startup portal for local pilot access.",
        },
    ]

    if category == "agri":
        grants.insert(
            1,
            {
                "name": "RKVY-RAFTAAR (Agri-Business Incubator)",
                "support": "Up to ₹25L grant-in-aid for farm-tech, cold-chain, and post-harvest startups",
                "fit": "Direct category match — partner with an ICAR / State Agri University incubator.",
            },
        )
    elif category in ("software", "education") or "ai" in lowered:
        grants.insert(
            1,
            {
                "name": "MeitY TIDE 2.0 / SAMRIDH",
                "support": "₹7L–₹40L grant & matching acceleration for AI, SaaS, and vernacular digital products",
                "fit": "Direct category match for Indian software, AI, and Bharat digital inclusion.",
            },
        )
    elif category == "health":
        grants.insert(
            1,
            {
                "name": "BIRAC BIG (Biotechnology Ignition Grant)",
                "support": "Up to ₹50L non-dilutive grant for validated health, wellness, and med-tech prototypes",
                "fit": "Strong fit if backed by clinical/ergonomic validation.",
            },
        )

    compliance: list[dict[str, str]] = [
        {
            "regulation": f"GST Registration & HSN Classification ({gst_rate:.0f}% assumed)",
            "requirement": "Mandatory once turnover crosses ₹40L (goods) / ₹20L (services) or for interstate/marketplace sales.",
            "action": "Confirm exact HSN/SAC code and input-tax credit eligibility with a Chartered Accountant.",
        },
        {
            "regulation": "DPDP Act, 2023 (Digital Personal Data Protection)",
            "requirement": "Explicit user consent, clear privacy notice in regional/English language, and breach safeguards.",
            "action": "Collect minimal PII, provide consent withdrawal, and avoid storing sensitive data unencrypted.",
        },
        {
            "regulation": "DPIIT Startup Recognition & 80-IAC Tax Exemption",
            "requirement": "Private Limited / LLP / Partnership incorporated in India <10 years ago with innovation/scalability.",
            "action": "File on startupindia.gov.in with pitch deck and incorporation certificate (zero govt fee).",
        },
    ]

    if category == "food":
        compliance.append(
            {
                "regulation": "FSSAI License & Legal Metrology (Packaged Commodities)",
                "requirement": "FSSAI State/Central license, MRP, net weight, allergen, and nutritional declarations on every pack.",
                "action": "Complete FSSAI FoSCoS registration and label audit before first commercial batch.",
            }
        )
    elif category in ("agri", "home", "outdoor", "health"):
        compliance.append(
            {
                "regulation": "BIS / Electrical & Consumer Protection Rules",
                "requirement": "Applicable BIS safety marks for battery/solar/electrical units plus Consumer Protection (E-Commerce) Rules.",
                "action": "Verify BIS CRS applicability for battery/solar cells and publish clear warranty & return terms.",
            }
        )

    return {
        "dpiit_eligibility": (
            f"Eligible for DPIIT Startup India recognition if incorporated as a Private Limited Company or LLP "
            f"building '{idea}' with clear Indian job/wealth creation potential."
        ),
        "recommended_grants": grants,
        "compliance_checklist": compliance,
    }


def apply_audience_objection(
    results: dict[str, Any], objection: str
) -> dict[str, Any]:
    """Re-strategize risks, mitigations, and readiness score in response to a live objection."""
    cleaned = " ".join(objection.strip().split())
    if not cleaned:
        return results

    updated = {**results}
    critic = {**results.get("critic", {})}
    risks = [dict(r) for r in critic.get("risks", [])]
    lowered = cleaned.casefold()

    if any(w in lowered for w in ("copy", "competitor", "amazon", "flipkart", "big", "giant", "moat")):
        new_risk = {
            "category": "Competitive Moat",
            "risk": f"Live objection: {cleaned}",
            "likelihood": "High",
            "impact": "High",
            "mitigation": "Lock in distribution partnerships (FPOs/schools/SMBs), regional-language data loops, and exclusive local service SLAs before big players react.",
        }
        delta = -4
    elif any(w in lowered for w in ("expensive", "price", "cost", "tier-2", "tier 2", "afford", "cheap")):
        new_risk = {
            "category": "Pricing & Affordability",
            "risk": f"Live objection: {cleaned}",
            "likelihood": "High",
            "impact": "High",
            "mitigation": "Introduce a modular entry-tier SKU, UPI micro-subscriptions or pay-per-use sachets, and NBFC/EMI financing for Tier-2/3 buyers.",
        }
        delta = -3
    elif any(w in lowered for w in ("legal", "regulat", "govt", "fssai", "bis", "privacy", "dpdp", "tax", "gst")):
        new_risk = {
            "category": "Regulatory",
            "risk": f"Live objection: {cleaned}",
            "likelihood": "Medium",
            "impact": "High",
            "mitigation": "Run a pre-launch compliance audit (DPIIT, GST/HSN, DPDP consent, and BIS/FSSAI) with an incubator legal clinic prior to commercial rollout.",
        }
        delta = -5
    else:
        new_risk = {
            "category": "Audience Challenge",
            "risk": f"Live objection: {cleaned}",
            "likelihood": "Medium",
            "impact": "High",
            "mitigation": "Design a 14-day controlled pilot in one target district with clear pass/fail metrics to directly disprove this assumption.",
        }
        delta = -2

    risks.insert(0, new_risk)
    old_score = int(critic.get("readiness_score", 55))
    new_score = max(20, min(88, old_score + delta + 3))  # net +1/-2 after mitigation plan added
    recommendation = "Conditional Go" if new_score >= 55 else "No-Go until key risks are tested"

    history = list(critic.get("objection_history", []))
    history.insert(0, {"objection": cleaned, "mitigation": new_risk["mitigation"], "new_score": new_score})

    critic["risks"] = risks
    critic["readiness_score"] = new_score
    critic["recommendation"] = recommendation
    critic["objection_history"] = history
    critic["readiness_summary"] = (
        f"Updated readiness is {new_score}/100 after addressing live challenge: \"{cleaned}\". "
        f"Mitigation added: {new_risk['mitigation']}"
    )
    updated["critic"] = critic
    return updated


def run_startup_crew(
    idea: str, on_event: Callable[[str], None] | None = None
) -> dict[str, Any]:
    cleaned_idea = " ".join(idea.strip().split())
    if len(cleaned_idea) < 8:
        raise ValueError("Enter a startup idea with at least 8 characters.")

    def report(message: str) -> None:
        if on_event is not None:
            on_event(message)

    started = time.monotonic()
    category = _category(cleaned_idea)
    brand = _brand(cleaned_idea, category)
    features = _features(cleaned_idea, category)
    tagline = _tagline(cleaned_idea, category)

    report("Market Research Strategist · scanning Indian competitors, customer pain points, and city-tier demand.")
    market = _market_research(cleaned_idea, category, on_event)
    report("Market Research Strategist · mapped Indian alternatives, UPI/mobile assumptions, and market gaps.")

    report("Product Architect · creating an India-first brand, MVP, and concept-card direction.")
    product = {
        "brand_name": brand,
        "tagline": tagline,
        "usp": f"{brand} brings {', '.join(features[:2]).lower()} together for {market['target_audience'].lower()}.",
        "mvp_features": features,
        "image_concept": describe_visual_concept(cleaned_idea, category),
        "design_direction": "High-contrast command-deck concept with saffron, cyan, and emerald accents; India-first use context and practical materials.",
        "mockup_prompt": f"{cleaned_idea}; brand {brand}; tagline {tagline}",
    }
    image_path = generate_product_mockup(
        brand_name=brand,
        tagline=tagline,
        feature_highlights=features[:3],
        product_type=category,
        idea=cleaned_idea,
    )
    product["image_path"] = str(image_path)
    report(f"Product Architect · saved the local Pillow concept card for {brand}.")

    report("FinOps Quant · estimating INR unit economics, GST/logistics, and 12 quarters.")
    financials = _financial_projection(category)
    report("FinOps Quant · reconciled GST-exclusive revenue, operating costs, funding ask, and net profit.")

    report("Risk & Bharat Growth · auditing Indian launch risks and building the distribution playbook.")
    critic = _risk_assessment(cleaned_idea, category, market, financials)
    startup_india = _startup_india_advisor(cleaned_idea, category, financials)
    report(
        f"Risk & Bharat Growth · readiness {critic['readiness_score']}/100; "
        f"{critic['recommendation']}."
    )

    results = {
        "idea": cleaned_idea,
        "category": category,
        "market": market,
        "product": product,
        "financials": financials,
        "critic": critic,
        "startup_india": startup_india,
        "execution_seconds": round(time.monotonic() - started, 2),
        "execution_mode": "local",
    }
    report(f"Local simulation complete · {results['execution_seconds']:.2f} seconds.")
    return results


def generate_shark_tank_panel(
    results: dict[str, Any], founder_reply: str = ""
) -> dict[str, Any]:
    """Generate 3 Indian VC persona critiques, tough questions, and dynamic INR deal offers."""
    idea = str(results.get("idea", "your startup"))
    category = str(results.get("category", "generic"))
    product = results.get("product", {})
    financials = results.get("financials", {})
    critic = results.get("critic", {})

    brand = str(product.get("brand_name", "the venture"))
    gross_margin = float(financials.get("gross_margin_percent", 45.0))
    contribution = float(financials.get("contribution_margin_percent", 35.0))
    cac = float(financials.get("cac", 500.0))
    logistics = float(financials.get("logistics_per_unit", 0.0))
    funding_ask_lakhs = max(25.0, round(float(financials.get("funding_ask_inr", 5_000_000)) / 100_000, 1))
    readiness = int(critic.get("readiness_score", 55))

    reply_text = founder_reply.strip()
    lowered_reply = reply_text.casefold()
    signal_terms = (
        "margin", "cac", "ltv", "unit", "pilot", "fpo", "upi", "whatsapp",
        "retention", "repeat", "patent", "moat", "bharat", "tier", "revenue",
        "gst", "cohort", "customer", "break-even", "breakeven", "distribution",
    )
    matched_signals = sum(1 for term in signal_terms if term in lowered_reply)
    has_numbers = bool(re.search(r"\d", reply_text))
    boost_pct = 0
    if len(reply_text) >= 15:
        boost_pct = min(45, 8 + matched_signals * 6 + (10 if has_numbers else 0))

    # Base valuation anchored from funding ask and readiness
    base_equity = 12.0 if readiness >= 60 else 16.0
    adjusted_equity = round(max(4.0, base_equity * (1.0 - boost_pct / 160.0)), 1)
    boosted_offer_lakhs = round(funding_ask_lakhs * (1.0 + boost_pct / 200.0), 1)
    valuation_lakhs = round((boosted_offer_lakhs / adjusted_equity) * 100, 1)

    sharks = [
        {
            "persona": "Unit-Economics Hawk",
            "name": "Vikram Mehta",
            "title": "Margin & Payback Partner",
            "critique": (
                f"{brand} shows a {gross_margin:.1f}% gross margin and {contribution:.1f}% contribution margin "
                f"with ₹{cac:,.0f} CAC. I worry ₹{logistics:,.0f}/unit logistics and marketplace discounts will squeeze net profit."
            ),
            "tough_question": (
                f"How many repeat orders or months does it take {brand} to recover ₹{cac:,.0f} CAC without burning cash?"
            ),
            "offer_lakhs": round(boosted_offer_lakhs * 0.9, 1),
            "equity_percent": round(min(25.0, adjusted_equity + 2.0), 1),
            "stance": "Convinced by your numbers — willing to sharpen terms." if boost_pct >= 20 else "Show me payback discipline first.",
        },
        {
            "persona": "Bharat Tier-2 Scale Investor",
            "name": "Ananya Deshmukh",
            "title": "Bharat Growth Fund",
            "critique": (
                f"For '{idea}', urban early adopters are easy, but real scale in India comes from Tier-2/3 trust, "
                "regional-language onboarding, and low-friction UPI conversion."
            ),
            "tough_question": (
                f"If you launch {brand} in a Tier-2 district tomorrow, what is your zero-burn distribution channel?"
            ),
            "offer_lakhs": boosted_offer_lakhs,
            "equity_percent": adjusted_equity,
            "stance": "Love the Bharat distribution clarity!" if any(w in lowered_reply for w in ("upi", "whatsapp", "fpo", "tier", "bharat", "pilot")) else "Prove Tier-2 pull beyond metros.",
        },
        {
            "persona": "Product Purist",
            "name": "Rohan Kulkarni",
            "title": "Deep-Product Ventures",
            "critique": (
                f"In the {category} space, copycats appear on Amazon.in within 90 days. {brand} needs a defensible product moat "
                "beyond surface-level branding."
            ),
            "tough_question": (
                f"What makes {brand} 10x harder to copy than a generic marketplace substitute?"
            ),
            "offer_lakhs": round(boosted_offer_lakhs * 1.05, 1),
            "equity_percent": round(max(3.5, adjusted_equity - 0.5), 1),
            "stance": "Strong product moat defense — increasing offer!" if any(w in lowered_reply for w in ("moat", "patent", "data", "ai", "tech", "custom", "design")) else "Differentiation needs sharper proof.",
        },
    ]

    for shark in sharks:
        shark["valuation_crore"] = round((float(shark["offer_lakhs"]) / float(shark["equity_percent"])), 2)

    return {
        "sharks": sharks,
        "boost_percent": boost_pct,
        "best_offer_lakhs": boosted_offer_lakhs,
        "best_equity_percent": adjusted_equity,
        "implied_valuation_crore": round(valuation_lakhs / 100, 2),
        "founder_reply_analyzed": bool(reply_text),
    }
