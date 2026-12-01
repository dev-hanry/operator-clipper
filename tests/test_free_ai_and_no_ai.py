"""Unit tests for OpenAI-compatible free AI providers, model discovery, vision routing, and No-AI mode."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from clipper import ai, config, connect, doctor, trends


class TestFreeAIAndNoAI(unittest.TestCase):
    def _cfg(self, tmp: Path):
        cfg = config.load(tmp / "nonexistent.toml", overrides=False)
        cfg.data_dir = tmp
        return cfg

    def test_opencode_free_filter_and_vision_labels(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = self._cfg(Path(td))
            fake_models = {
                "data": [
                    {"id": "gpt-4o", "pricing": {"prompt": "0.005", "completion": "0.015"}},
                    {"id": "qwen-2.5-72b-free", "pricing": {"prompt": "0.001", "completion": "0.002"}},
                    {"id": "llama-4-scout-vision", "pricing": {"prompt": "0", "completion": "0"}},
                    {"id": "whisper-large-v3", "pricing": {"prompt": "0", "completion": "0"}},
                ]
            }
            with mock.patch.object(ai, "_http_json", return_value=fake_models):
                models = ai.discover_models(cfg, "opencode")
            ids = [m["id"] for m in models]
            self.assertNotIn("gpt-4o", ids)
            self.assertNotIn("whisper-large-v3", ids)
            self.assertIn("qwen-2.5-72b-free", ids)
            self.assertIn("llama-4-scout-vision", ids)
            by_id = {m["id"]: m for m in models}
            self.assertTrue(by_id["llama-4-scout-vision"]["vision"])
            self.assertIn("[Vision]", by_id["llama-4-scout-vision"]["label"])
            self.assertFalse(by_id["qwen-2.5-72b-free"]["vision"])
            self.assertIn("[Text-only]", by_id["qwen-2.5-72b-free"]["label"])

    def test_openai_two_model_routing_and_image_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            cfg = self._cfg(tmp)
            cfg.ai.backend = "ollama"
            cfg.ai.openai_model = "llama3.1:8b"
            cfg.ai.openai_vision_model = "llava:13b"
            img = tmp / "frame.jpg"
            img.write_bytes(b"\xff\xd8\xff")
            calls = []

            def fake_http(url, method="GET", body=None, key=None, timeout=30.0):
                calls.append(body)
                if len(calls) == 1:
                    raise RuntimeError("HTTP 400: image_url not supported")
                return {"choices": [{"message": {"content": '{"post": true, "score": 7}'}}]}

            with mock.patch.object(ai, "_http_json", side_effect=fake_http):
                res = ai.run_claude(cfg, "judge this", image=img)
            self.assertEqual(res["score"], 7)
            self.assertEqual(calls[0]["model"], "llava:13b")
            self.assertIsInstance(calls[0]["messages"][0]["content"], list)
            self.assertEqual(calls[1]["model"], "llama3.1:8b")
            self.assertIsInstance(calls[1]["messages"][0]["content"], str)

    def test_no_ai_mode_doctor_trends_and_heuristics(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = self._cfg(Path(td))
            cfg.ai.enabled = False
            chk = doctor.check_ai(cfg)
            self.assertEqual(chk.level, doctor.OK)
            self.assertIn("No-AI mode", chk.detail)

            res = {"status": "pending"}
            trends._ai_step(cfg, res, [], [], {}, {}, "2026-11-30", "auto")
            self.assertEqual(res["status"], "skipped")

            ctx = {
                "display_name": "Streamer",
                "handle": "streamer",
                "platform": "twitch",
                "game": "GTA 6",
                "url": "https://twitch.tv/streamer",
                "window_len": 60.0,
                "spike_rel": 30.0,
                "senses_peak": 32.0,
                "spike": {"source": "chat"},
                "timeline": [{"t": 30.0, "count": 50, "audio_z": 4.0}],
                "senses_lines": ["t=32 laughter 0.85"],
                "words": [],
            }
            st, en = ai.heuristic_range(ctx, cfg)
            self.assertLess(st, en)
            self.assertGreaterEqual(ai.heuristic_score(ctx), 6.0)
            self.assertIn("chat went crazy", ai.fallback_hook(ctx))

    def test_provider_key_validation(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = self._cfg(Path(td))
            with mock.patch.object(connect.secrets, "set") as mset, mock.patch.object(connect.secrets, "delete") as mdel:
                connect.set_key(cfg, "groq", "gsk_1234567890abcdef")
                mset.assert_called_with("groq:api_key", "gsk_1234567890abcdef")
                connect.set_key(cfg, "gemini", "AQ.Ab8RN6TestKey1234567890abcdef")
                mset.assert_called_with("gemini:api_key", "AQ.Ab8RN6TestKey1234567890abcdef")
                connect.set_key(cfg, "gemini", "AIzaSyTestKey1234567890abcdef123456")
                mset.assert_called_with("gemini:api_key", "AIzaSyTestKey1234567890abcdef123456")
                with self.assertRaises(connect.ConnectError):
                    connect.set_key(cfg, "groq", "bad_key")
                connect.remove_key(cfg, "groq")
                mdel.assert_called_with("groq:api_key")


if __name__ == "__main__":
    unittest.main()
