"""Automated tests for all 15 Next-Gen Features & 7-Agent AI Development Studio."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from jarvis.nextgen import multi_agent, personality_debate, studio_extras, vision_gestures


class TestNextGen15(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="jarvis_ng_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_7_agent_mk_green_plus_website_builder(self) -> None:
        res = multi_agent.run_multi_agent_website_builder(
            "MK Green Plus ke liye professional website banao",
            output_parent_dir=self.tmp,
            create_zip=True,
        )
        self.assertTrue(res["success"])
        self.assertEqual(len(res["agent_log"]), 7)
        self.assertTrue(Path(res["index_html"]).exists())
        self.assertTrue(Path(res["zip_path"]).exists())
        self.assertEqual(res["palette"]["primary"], "#16a34a")

    def test_personality_debate_client_translator(self) -> None:
        self.assertIn("teacher", personality_debate.PERSONALITIES)
        deb = personality_debate.run_debate("HTML vs React")
        self.assertGreaterEqual(len(deb["approaches"]), 3)
        cli = personality_debate.simulate_client_reply("We focus on mobile responsive quality and deliver Phase 1 with advance.")
        self.assertGreaterEqual(cli["negotiation_score"], 75)
        tr = personality_debate.translate_text("namaste")
        self.assertEqual(tr["translated"], "Hello")

    def test_gestures_air_mouse_and_whiteboard(self) -> None:
        # Mock 21 landmarks for index finger extended up (index_move)
        pts = [(0.5, 0.8)] * 21
        pts[4], pts[8] = (0.2, 0.7), (0.5, 0.2)
        pts[6], pts[10], pts[12] = (0.5, 0.5), (0.5, 0.5), (0.5, 0.7)
        pts[14], pts[16], pts[18], pts[20] = (0.5, 0.5), (0.5, 0.7), (0.5, 0.5), (0.5, 0.7)
        self.assertEqual(vision_gestures.classify_hand_gesture(pts), "index_move")
        self.assertEqual(vision_gestures.map_air_mouse_coords(0.5, 0.25, 1920, 1080), (960, 270))
        wb = vision_gestures.wireframe_to_code("[Navbar]\n[Hero]\n[Card 1][Card 2]\n[Footer]")
        self.assertEqual(wb["blocks_parsed"], 4)
        self.assertIn("wb-grid", wb["html"])

    def test_code_viz_mobile_demo_resources_graph_smarthome(self) -> None:
        viz = studio_extras.visualize_java_memory('int x = 10;\nStringBuilder sb = new StringBuilder("Hi");')
        self.assertEqual(len(viz["stack"]), 2)
        self.assertEqual(len(viz["heap"]), 1)
        self.assertIn("<svg", viz["svg"])

        mob = studio_extras.generate_mobile_pairing_info()
        self.assertEqual(len(mob["pairing_pin"]), 6)

        demo = studio_extras.create_demo_storyboard("MK Green Plus", output_dir=self.tmp / "demo")
        self.assertTrue(Path(demo["srt_path"]).exists())
        self.assertTrue(Path(demo["storyboard_html"]).exists())

        rm = studio_extras.analyze_resources()
        self.assertTrue(rm["success"])

        kg = studio_extras.build_knowledge_graph()
        self.assertIn("<svg", kg["svg"])

        sh = studio_extras.control_smart_home("light", "on", require_confirm=False)
        self.assertEqual(sh["mode"], "mock_simulation")
        self.assertEqual(sh["state"], "on")


if __name__ == "__main__":
    unittest.main(verbosity=2)
