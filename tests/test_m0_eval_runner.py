"""M0: 評価ランナーはケース0件でも動く。"""

import importlib.util
import json

from conftest import REPO, ROOT

spec = importlib.util.spec_from_file_location("run_eval", REPO / "eval" / "run_eval.py")
run_eval = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_eval)


def test_zero_cases(tmp_path):
    out = run_eval.run(run_eval.load_cases(tmp_path))
    assert out["metrics"]["cases"] == 0
    assert out["metrics"]["match_rate"] is None


def test_compare_detects_regression():
    base = {"cases": 30, "match_rate": 1.0, "decision_accuracy": 1.0, "misses": 0}
    assert run_eval.compare({"cases": 30, "match_rate": 0.9, "decision_accuracy": 1.0, "misses": 0}, base)
    assert run_eval.compare({"cases": 30, "match_rate": 1.0, "decision_accuracy": 1.0, "misses": 1}, base)
    assert not run_eval.compare({"cases": 31, "match_rate": 1.0, "decision_accuracy": 1.0, "misses": 0}, base)


def test_baseline_is_valid_json():
    data = json.loads((ROOT / "eval" / "baseline.json").read_text(encoding="utf-8"))
    assert "metrics" in data
