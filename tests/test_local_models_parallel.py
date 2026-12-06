"""Tests for hf.co GGUF tag parsing, non-chat model exclusion, and 6 GB VRAM parallel profiles."""
from __future__ import annotations

import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import analyze  # noqa: E402
import orchestrate  # noqa: E402
import verify  # noqa: E402


class LocalModelTagAndKindTests(unittest.TestCase):
    def test_parse_hf_tag_and_normalize_ollama_name(self):
        parsed = orchestrate.parse_hf_tag("hf.co/openbmb/MiniCPM5-2B-GGUF:Q4_K_M")
        self.assertEqual(parsed, {
            "host": "hf.co",
            "author": "openbmb",
            "repo": "MiniCPM5-2B-GGUF",
            "quant": "Q4_K_M",
        })
        self.assertIsNone(orchestrate.parse_hf_tag("lfm3:1.7b"))
        self.assertEqual(
            orchestrate.normalize_ollama_name("ollama/hf.co/openbmb/MiniCPM5-2B-GGUF:Q4_K_M"),
            "hf.co/openbmb/MiniCPM5-2B-GGUF:q4_k_m",
        )
        self.assertEqual(orchestrate.normalize_ollama_name("glm-ocr:latest"), "glm-ocr")
        self.assertTrue(orchestrate.same_model("hf.co/openbmb/MiniCPM5-2B-GGUF:Q4_K_M", "hf.co/openbmb/MiniCPM5-2B-GGUF:q4_k_m"))
        self.assertTrue(orchestrate.same_model("glm-ocr", "glm-ocr:latest"))

        info = {"models": ["hf.co/openbmb/MiniCPM5-2B-GGUF:q4_k_m", "glm-ocr:latest"]}
        self.assertTrue(orchestrate.is_installed("hf.co/openbmb/MiniCPM5-2B-GGUF:Q4_K_M", info))
        self.assertTrue(orchestrate.is_installed("glm-ocr", info))

        catalog = orchestrate.model_catalog()
        entry = orchestrate.catalog_entry("ollama", "hf.co/openbmb/MiniCPM5-2B-GGUF:q4_k_m", catalog)
        self.assertIsNotNone(entry)
        self.assertEqual(entry["id"], "hf.co/openbmb/MiniCPM5-2B-GGUF:Q4_K_M")

    def test_non_chat_kinds_excluded_from_chat_and_coverage(self):
        conf = copy.deepcopy(orchestrate.policy())
        catalog = {
            "models": [
                {"id": "lfm3:1.7b", "executor": "ollama", "cost": "local", "data": {"stores": "no", "trains": "no"}, "capabilities": ["tools"]},
                {"id": "glm-ocr", "executor": "ollama", "cost": "local", "data": {"stores": "no", "trains": "no"}, "capabilities": ["vision"], "kind": "ocr"},
                {"id": "d3:2b", "executor": "ollama", "cost": "local", "data": {"stores": "no", "trains": "no"}, "capabilities": [], "kind": "decision"},
                {"id": "hf.co/giladgd/Qwen3-Reranker-0.6B-GGUF:Q4_K_M", "executor": "ollama", "cost": "local", "data": {"stores": "no", "trains": "no"}, "capabilities": [], "kind": "reranker"},
                {"id": "embeddinggemma-2:440m", "executor": "ollama", "cost": "local", "data": {"stores": "no", "trains": "no"}, "capabilities": ["embedding", "vision"], "kind": "embedding"},
            ]
        }
        info = {
            "up": True,
            "url": "http://127.0.0.1:11434",
            "models": [
                "lfm3:1.7b",
                "glm-ocr:latest",
                "d3:2b",
                "hf.co/giladgd/Qwen3-Reranker-0.6B-GGUF:q4_k_m",
                "embeddinggemma-2:440m",
            ],
            "sizes": {
                "lfm3:1.7b": 1_100_000_000,
                "glm-ocr:latest": 2_655_000_000,
                "d3:2b": 2_000_000_000,
                "hf.co/giladgd/Qwen3-Reranker-0.6B-GGUF:q4_k_m": 500_000_000,
                "embeddinggemma-2:440m": 671_000_000,
            },
            "capabilities": {
                "lfm3:1.7b": ["completion", "tools"],
                "glm-ocr:latest": ["completion", "vision"],
                "d3:2b": ["completion"],
                "hf.co/giladgd/Qwen3-Reranker-0.6B-GGUF:q4_k_m": ["completion"],
                "embeddinggemma-2:440m": ["embedding", "vision"],
            },
            "remote": [],
            "loaded": [],
        }
        caps = {"ollama": info, "gpu": {"vram_total_mib": 6144}, "ram_bytes": 16 * 1024**3}

        for blocked in ("glm-ocr", "d3:2b", "hf.co/giladgd/Qwen3-Reranker-0.6B-GGUF:Q4_K_M", "embeddinggemma-2:440m"):
            self.assertTrue(orchestrate.is_embedding(blocked, conf["executors"]["ollama"], info, catalog), blocked)
            row = orchestrate.bench_chat("classify", "ollama", blocked, conf=conf, caps=info, local={}, catalog=catalog)
            self.assertIn("skipped", row, blocked)
            res = orchestrate.delegate_ollama("hello", model=blocked, conf=conf, caps=info, local={}, catalog=catalog)
            self.assertEqual(res["state"], "blocked", blocked)

        conf["executors"]["ollama"]["prefer"] = ["glm-ocr", "d3:2b", "hf.co/giladgd/Qwen3-Reranker-0.6B-GGUF:Q4_K_M", "lfm3:1.7b"]
        picked, _ = orchestrate.pick_ollama_model(conf["executors"]["ollama"], info, catalog=catalog)
        self.assertEqual(picked, "lfm3:1.7b")

        with tempfile.TemporaryDirectory() as tmp:
            old_home = os.environ.get("STANDARDS_HOME")
            os.environ["STANDARDS_HOME"] = tmp
            try:
                rows = analyze.local_coverage(conf, {}, caps, catalog, "local-only", Path(tmp), {})
            finally:
                if old_home is None:
                    os.environ.pop("STANDARDS_HOME", None)
                else:
                    os.environ["STANDARDS_HOME"] = old_home
        by_model = {orchestrate.normalize_ollama_name(r["model"]): r for r in rows}
        self.assertEqual(len(rows), 5)  # no duplicate not-installed rows for normalized hf.co / :latest
        self.assertEqual(by_model["glm-ocr"]["status"], "not-chat")
        self.assertEqual(by_model["d3:2b"]["status"], "not-chat")
        self.assertEqual(by_model["hf.co/giladgd/Qwen3-Reranker-0.6B-GGUF:q4_k_m"]["status"], "not-chat")
        self.assertEqual(by_model["embeddinggemma-2:440m"]["status"], "not-chat")
        self.assertEqual(by_model["lfm3:1.7b"]["status"], "eligible")


class ParallelProfileSelectionTests(unittest.TestCase):
    def test_select_parallel_profile_enforces_vram_budget_and_installed(self):
        conf = copy.deepcopy(orchestrate.policy())
        catalog = orchestrate.model_catalog()
        info = {
            "up": True,
            "models": [
                "lfm3:1.7b",
                "hf.co/mradermacher/DeepCoder-1.5B-Preview-GGUF:Q4_K_M",
                "qwen3-embedding:0.6b",
                "bonsai-2:9b",
            ],
            "sizes": {
                "lfm3:1.7b": 1_099_638_680,
                "hf.co/mradermacher/DeepCoder-1.5B-Preview-GGUF:Q4_K_M": 1_117_323_179,
                "qwen3-embedding:0.6b": 639_000_000,
                "bonsai-2:9b": 3_180_880_170,
            },
            "remote": [],
            "loaded": [],
        }
        gpu = {"vram_total_mib": 6144}
        agents_light = orchestrate.select_parallel_profile("agents-light", conf=conf, info=info, catalog=catalog, gpu=gpu)
        self.assertTrue(agents_light["ok"], agents_light)
        self.assertLessEqual(agents_light["estimated_vram_mib"], 5120)

        code_tools = orchestrate.select_parallel_profile("code-tools", conf=conf, info=info, catalog=catalog, gpu=gpu)
        self.assertFalse(code_tools["ok"])
        self.assertTrue(any("not installed" in r for r in code_tools["reasons"]))

        tight = copy.deepcopy(conf)
        tight["executors"]["ollama"]["parallel_profiles"]["vram_budget_mib"] = 2500
        over_budget = orchestrate.select_parallel_profile("agents-light", conf=tight, info=info, catalog=catalog, gpu=gpu)
        self.assertFalse(over_budget["ok"])
        self.assertTrue(any("exceeds 6 GB budget" in r for r in over_budget["reasons"]))

    def test_verify_settings_passes_with_updated_catalog_and_profiles(self):
        rows = {r["id"]: r for r in verify.check_settings(ROOT)}
        self.assertEqual(rows["S.model-catalog"]["status"], "PASS", rows["S.model-catalog"])
        self.assertEqual(rows["S.orchestration-policy"]["status"], "PASS", rows["S.orchestration-policy"])


if __name__ == "__main__":
    unittest.main()
