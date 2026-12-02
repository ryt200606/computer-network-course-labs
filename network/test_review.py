"""Regression checks for semantic changes that archive hashes cannot exercise."""

import json
import os
import pathlib
import unittest

from course.archive import read_evidence
from course.catalog import lesson
from network.live import Run, summarize_pairs, validate
from network.packets import dhcp_cycle, fragments, packets
from network.review import captured, review


class NetworkCourseTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("NETLAB_ARCHIVE"), "requires separately supplied private archive")
    def test_all_network_archive_reviews(self):
        for count in range(1, 15):
            lab = f"{count:02}"
            with self.subTest(lab=lab):
                result = review(lab, read_evidence(lesson(lab)))
                self.assertTrue(result["assertions"])
                self.assertEqual([], [a for a in result["assertions"] if not a["passed"]])

    @unittest.skipUnless(os.environ.get("NETLAB_ARCHIVE"), "requires separately supplied private archive")
    def test_last_route_observation_overrides_scrolled_history(self):
        evidence = read_evidence(lesson("03"))
        selected = next(n for n in evidence if n.endswith("11_RIP_RouterA_最终路由和探测.txt"))
        evidence[
            selected
        ] += b"\r\nRouterA#show ip route\r\nRouterA#ping 172.16.50.1\r\nSuccess rate is 0 percent (0/5)\r\n"
        assertions = review("03", evidence)["assertions"]
        self.assertTrue(any(not a["passed"] and a["label"].startswith("A") for a in assertions))

    @unittest.skipUnless(os.environ.get("NETLAB_ARCHIVE"), "requires separately supplied private archive")
    def test_dhcp_changed_xid_and_missing_reply(self):
        evidence = read_evidence(lesson("08"))
        original = list(packets(captured(evidence, "W4-DHCP完整再申请.pcapng")))
        for p in original:
            p.data = p.data[:4] + bytes(v ^ 0x7F for v in p.data[4:8]) + p.data[8:]
            p.frame += 27
        self.assertEqual(len(dhcp_cycle(original)), 11)
        self.assertFalse(dhcp_cycle(original[:-1]))

    @unittest.skipUnless(os.environ.get("NETLAB_ARCHIVE"), "requires separately supplied private archive")
    def test_reassembly_handles_reordering_and_reports_a_fragment_gap(self):
        evidence = read_evidence(lesson("07"))
        original = list(packets(captured(evidence, "实验3-UDP5000分片自抓.pcapng")))
        original.reverse()
        self.assertEqual(len(fragments(original)), 2)
        missing = next(p for p in original if p.offset > 0 and p.more)
        self.assertEqual(len(fragments([p for p in original if p != missing])), 1)

    def test_missing_capture_never_passes(self):
        self.assertFalse(review("08", {})["assertions"][0]["passed"])

    def test_live_parameters(self):
        self.assertEqual({"pairs": 10, "low_mbps": 10, "high_mbps": 20}, validate("shaping", {}))
        self.assertEqual(
            {"pairs": 1, "low_mbps": 5, "high_mbps": 100},
            validate("shaping", {"pairs": 1, "low_mbps": 5, "high_mbps": 100}),
        )
        for scenario, params in (
            ("netpath", {"pairs": 1}),
            ("shaping", {"pairs": True}),
            ("shaping", {"pairs": 11}),
            ("shaping", {"low_mbps": False}),
            ("shaping", {"low_mbps": 4}),
            ("shaping", {"low_mbps": 20}),
            ("shaping", {"high_mbps": 10}),
            ("shaping", {"high_mbps": 101}),
            ("shaping", {"high_mbps": 20.5}),
            ("netpath", {"host": "example.org"}),
        ):
            with self.assertRaises(ValueError):
                validate(scenario, params)

    def test_custom_rate_summary_uses_actual_pairs(self):
        run = Run(None, None)
        rows = []
        for server in ("course", "reference"):
            for pair, slow, fast in ((1, 30, 59), (2, 28, 57)):
                for rate, value in ((35, slow), (75, fast)):
                    rows.append({"server": server, "pair": pair, "rate_mbps": rate, "goodput_mbps": value})
        summarize_pairs(run, rows, 2, 35, 75)
        self.assertTrue(all(a["passed"] for a in run.result["assertions"]))
        metric = {m["label"]: m["value"] for m in run.result["metrics"]}
        self.assertEqual(29, metric["course · 35 Mbit/s 整次请求吞吐中位数"])
        self.assertEqual(58, metric["reference · 75 Mbit/s 整次请求吞吐中位数"])
        self.assertEqual(round((59 / 30 + 57 / 28) / 2, 4), metric["course · 75/35 配对吞吐比中位数"])
        missing = Run(None, None)
        summarize_pairs(missing, rows[1:], 2, 35, 75)
        self.assertFalse(missing.result["assertions"][0]["passed"])

    def test_paired_artifacts_and_actual_shaper_state(self):
        folder = pathlib.Path(__file__).parent / "evidence" / "shaping"
        if not folder.exists():
            self.skipTest("paired evidence not bundled")
        rows = [json.loads(s) for s in (folder / "measurements.jsonl").read_text().splitlines()]
        state = json.loads((folder / "shaper.json").read_text())
        self.assertEqual(40, len(rows))
        self.assertEqual(20, len(state))
        self.assertEqual(1, len({r["sha256"] for r in rows}))
        for q in state:
            active = next(s for s in q["state"] if s["kind"] == "tbf" and s["root"])
            self.assertEqual(q["rate_mbps"] * 1000000, 8 * active["options"]["rate"])
        for pair in range(1, 11):
            self.assertEqual(
                {(rate, arm) for arm in ("course", "reference") for rate in (10, 20)},
                {(r["rate_mbps"], r["server"]) for r in rows if r["pair"] == pair and r["ok"]},
            )


if __name__ == "__main__":
    unittest.main()
