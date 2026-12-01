from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from crew import (
    apply_audience_objection,
    generate_shark_tank_panel,
    run_startup_crew,
    simulate_what_if_financials,
)
from tools import image_tool
from tools.pdf_exporter import export_startup_report
from tools.ppt_exporter import export_startup_deck
from tools.search_tool import search_competitors
from tools.voice_pitch import build_elevator_pitch, synthesize_pitch_audio


class LocalExecutionTests(unittest.TestCase):
    def test_simulation_generates_idea_specific_outputs_offline(self) -> None:
        idea = "Solar-powered smart backpack for hikers"
        events: list[str] = []
        with tempfile.TemporaryDirectory() as temporary_directory:
            mockup_path = Path(temporary_directory) / "product_mockup.png"
            with (
                patch.object(image_tool, "DEFAULT_IMAGE_PATH", mockup_path),
                patch(
                    "crew.search_competitors",
                    return_value=([], "Offline test fallback"),
                ),
            ):
                results = run_startup_crew(idea, on_event=events.append)

            self.assertEqual(results["execution_mode"], "local")
            self.assertEqual(results["idea"], idea)
            self.assertEqual(results["product"]["brand_name"], "SuryaPath")
            self.assertIn("solar", results["product"]["usp"].lower())
            self.assertEqual(
                results["product"]["image_concept"],
                "Solar-charging hiking backpack",
            )
            self.assertEqual(len(results["market"]["competitor_comparison"]), 3)
            self.assertEqual(len(results["critic"]["risks"]), 5)
            self.assertGreaterEqual(len(results["critic"]["advantages"]), 3)
            self.assertGreaterEqual(len(results["critic"]["disadvantages"]), 3)
            self.assertTrue(any("solar" in item.lower() for item in results["critic"]["advantages"]))
            self.assertEqual(len(results["critic"]["idea_accuracy_breakdown"]), 5)
            self.assertGreaterEqual(results["critic"]["idea_accuracy_score"], 30)
            self.assertLessEqual(results["critic"]["idea_accuracy_score"], 95)
            self.assertTrue(mockup_path.is_file())
            self.assertLess(results["execution_seconds"], 5)
            with Image.open(mockup_path) as mockup:
                self.assertEqual(mockup.format, "PNG")
                self.assertEqual(mockup.size, (1024, 768))
            self.assertTrue(any("Market Research Strategist" in event for event in events))
            self.assertTrue(any("Product Architect" in event for event in events))
            self.assertTrue(any("FinOps Quant" in event for event in events))
            self.assertTrue(any("Risk & Bharat Growth" in event for event in events))

    def test_financial_model_has_twelve_reconciled_quarters(self) -> None:
        with (
            tempfile.TemporaryDirectory() as temporary_directory,
            patch.object(
                image_tool,
                "DEFAULT_IMAGE_PATH",
                Path(temporary_directory) / "product_mockup.png",
            ),
            patch("crew.search_competitors", return_value=([], "Offline")),
        ):
            results = run_startup_crew("A scheduling app for independent tutors")

        quarters = results["financials"]["quarterly_projections"]
        self.assertEqual(len(quarters), 12)
        self.assertEqual(
            [(row["year"], row["quarter"]) for row in quarters],
            [(year, quarter) for year in range(1, 4) for quarter in range(1, 5)],
        )
        for quarter in quarters:
            self.assertAlmostEqual(
                quarter["net_profit"],
                quarter["revenue"] - quarter["costs"],
                places=2,
            )
        self.assertEqual(results["financials"]["retail_price"], 599.0)
        self.assertEqual(results["financials"]["currency"], "INR")

    def test_indian_agri_economics_and_bharat_playbook_are_idea_specific(self) -> None:
        with (
            tempfile.TemporaryDirectory() as temporary_directory,
            patch.object(
                image_tool,
                "DEFAULT_IMAGE_PATH",
                Path(temporary_directory) / "product_mockup.png",
            ),
            patch("crew.search_competitors", return_value=([], "Offline")),
        ):
            results = run_startup_crew("Solar Cold-Storage Box for Indian Farmers")

        financials = results["financials"]
        self.assertEqual(results["category"], "agri")
        self.assertEqual(results["product"]["brand_name"], "KisanKool")
        self.assertEqual(financials["currency"], "INR")
        self.assertTrue(financials["retail_price_includes_gst"])
        self.assertGreater(financials["logistics_per_unit"], 0)
        self.assertGreater(financials["tam_inr_crore"], 0)
        self.assertGreater(financials["funding_ask_inr"], 0)
        self.assertEqual(len(results["critic"]["bharat_growth_playbook"]), 5)
        self.assertTrue(any("FPO" in risk["mitigation"] for risk in results["critic"]["risks"]))

    def test_quick_launch_ideas_map_to_localized_categories(self) -> None:
        samples = {
            "Vernacular AI Tutor for Tier-2 Students": (
                "education",
                "VidyaSetu",
                "Regional-language AI tutor for students",
            ),
            "Solar Cold-Storage Box for Indian Farmers": (
                "agri",
                "KisanKool",
                "Solar cold-chain storage for farm produce",
            ),
            "Smart Ayurvedic Posture & Wellness Band": (
                "health",
                "ArogyaBand",
                "Ayurvedic posture and wellness band",
            ),
        }
        with (
            tempfile.TemporaryDirectory() as temporary_directory,
            patch.object(
                image_tool,
                "DEFAULT_IMAGE_PATH",
                Path(temporary_directory) / "product_mockup.png",
            ),
            patch("crew.search_competitors", return_value=([], "Offline")),
        ):
            for idea, expected in samples.items():
                with self.subTest(idea=idea):
                    results = run_startup_crew(idea)
                    self.assertEqual(
                        (
                            results["category"],
                            results["product"]["brand_name"],
                            results["product"]["image_concept"],
                        ),
                        expected,
                    )

    def test_local_pdf_contains_report_and_embeds_mockup(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            mockup_path = root / "mockup.png"
            with patch.object(image_tool, "DEFAULT_IMAGE_PATH", mockup_path):
                results = run_startup_crew(
                    "Solar-powered smart backpack for hikers",
                    on_event=None,
                )
            pdf_path = export_startup_report(
                results, mockup_path, root / "startup_war_room_report.pdf"
            )
            self.assertTrue(pdf_path.read_bytes().startswith(b"%PDF-"))
            self.assertGreater(pdf_path.stat().st_size, 10_000)
            self.assertIn(b"20B9", pdf_path.read_bytes().upper())

    def test_search_failure_returns_offline_fallback(self) -> None:
        from ddgs.exceptions import DDGSException

        with patch("tools.search_tool.DDGS") as mock_ddgs:
            mock_ddgs.return_value.text.side_effect = DDGSException("offline")
            results, status = search_competitors("sample product competitors")
        self.assertEqual(results, [])
        self.assertIn("offline category benchmarks", status)

    def test_what_if_simulator_and_shark_tank_and_pptx_and_voice_pitch(self) -> None:
        from pptx import Presentation

        with (
            tempfile.TemporaryDirectory() as temporary_directory,
            patch.object(
                image_tool,
                "DEFAULT_IMAGE_PATH",
                Path(temporary_directory) / "mockup.png",
            ),
            patch("crew.search_competitors", return_value=([], "Offline")),
        ):
            root = Path(temporary_directory)
            results = run_startup_crew("Solar Cold-Storage Box for Indian Farmers")

            # 1. What-If Financial Simulator
            sim = simulate_what_if_financials(
                results["financials"],
                retail_price=165000,
                cogs=70000,
                monthly_cac_budget=180000,
            )
            self.assertEqual(len(sim["quarterly_projections"]), 12)
            self.assertGreater(
                sim["gross_margin_percent"],
                results["financials"]["gross_margin_percent"],
            )
            self.assertTrue(sim["break_even_quarter"])

            # 2. Shark Tank India panel + founder reply valuation boost
            base_panel = generate_shark_tank_panel(results, founder_reply="")
            boosted_panel = generate_shark_tank_panel(
                results,
                founder_reply="Our FPO pilot cut spoilage 35%, UPI payback is 4 months, and we have a proprietary thermal moat.",
            )
            self.assertEqual(len(base_panel["sharks"]), 3)
            self.assertGreater(boosted_panel["boost_percent"], base_panel["boost_percent"])
            self.assertGreater(
                boosted_panel["implied_valuation_crore"],
                base_panel["implied_valuation_crore"],
            )

            # 3. 6-slide PPTX export + voice pitch fallback
            ppt_path = export_startup_deck(
                results, root / "mockup.png", root / "investor_deck.pptx"
            )
            self.assertTrue(ppt_path.is_file())
            prs = Presentation(str(ppt_path))
            self.assertEqual(len(prs.slides), 6)

            pitch = build_elevator_pitch(results)
            self.assertIn("KisanKool", pitch)
            audio_bytes, mime, _note = synthesize_pitch_audio(pitch)
            self.assertGreater(len(audio_bytes), 100)
            self.assertIn(mime, ("audio/mp3", "audio/wav"))

    def test_startup_india_advisor_and_audience_objection_resimulation(self) -> None:
        with (
            tempfile.TemporaryDirectory() as temporary_directory,
            patch.object(
                image_tool,
                "DEFAULT_IMAGE_PATH",
                Path(temporary_directory) / "mockup.png",
            ),
            patch("crew.search_competitors", return_value=([], "Offline")),
        ):
            results = run_startup_crew("Solar Cold-Storage Box for Indian Farmers")

        si = results["startup_india"]
        self.assertIn("DPIIT", si["dpiit_eligibility"])
        self.assertGreaterEqual(len(si["recommended_grants"]), 3)
        self.assertTrue(any("RKVY-RAFTAAR" in g["name"] for g in si["recommended_grants"]))
        self.assertGreaterEqual(len(si["compliance_checklist"]), 3)

        updated = apply_audience_objection(results, "Big competitors will copy this quickly")
        self.assertEqual(updated["critic"]["risks"][0]["category"], "Competitive Moat")
        self.assertIn("Big competitors will copy this quickly", updated["critic"]["readiness_summary"])
        self.assertEqual(len(updated["critic"]["objection_history"]), 1)


if __name__ == "__main__":
    unittest.main()
