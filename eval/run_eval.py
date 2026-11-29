"""評価: eval/cases/*.yaml の請求書をエージェントに通し、期待判定と比べる。

    uv run python eval/run_eval.py                         # 結果を表示し eval/results/latest.json に保存
    uv run python eval/run_eval.py --compare eval/baseline.json   # ベースラインより下がったら終了コード1
    uv run python eval/run_eval.py --compare eval/baseline.json --update-baseline

LLM は常にモックを使う（--llm anthropic は課金が発生するので、人の確認なしに使わない）。
ERP 登録と確認キューへの保存はしない（dry run）。ケースが0件でも動く。

指標:
    match_rate          判定・違反ルール・ガイドライン・unmapped がすべて期待どおりのケースの割合（一致率）
    decision_accuracy   自動登録／確認キューの振り分けが期待どおりの割合
    false_alarms        期待は自動登録なのに確認キューに回したケース数（誤検知）
    misses              期待は確認キューなのに自動登録したケース数（見逃し）
    rule_fp / rule_fn   ルール単位の誤検知・見逃しの件数
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(os.environ.get("INVOICE_AGENT_ROOT", Path(__file__).resolve().parents[1]))  # 評価するプロジェクト
CASES = ROOT / "eval" / "cases"
RESULTS = ROOT / "eval" / "results"
HIGHER_IS_BETTER = ("match_rate", "decision_accuracy")
LOWER_IS_BETTER = ("false_alarms", "misses", "rule_fp", "rule_fn")


def load_cases(cases_dir: Path = CASES) -> list[dict]:
    cases = []
    for f in sorted(cases_dir.glob("*.yaml")):
        c = yaml.safe_load(f.read_text(encoding="utf-8"))
        c.setdefault("id", f.stem)
        exp = c.setdefault("expected", {})
        for k in ("violations", "guidelines", "unmapped"):
            exp[k] = sorted(exp.get(k) or [])
        cases.append(c)
    return cases


def run(cases: list[dict], llm_name: str = "mock") -> dict:
    results = []
    if cases:
        from invoice_agent.agent.deps import AgentDeps
        from invoice_agent.agent.runner import AgentRunner
        from invoice_agent.llm import get_llm

        runner = AgentRunner(AgentDeps.default(llm=get_llm(llm_name), dry_run=True), persistent=False)
        for c in cases:
            res = runner.process(ROOT / c["input"], thread_id=f"eval-{c['id']}")
            got = {
                "decision": res["decision"],
                "violations": res["violations"],
                "guidelines": res["guidelines"],
                "unmapped": res["unmapped"],
            }
            results.append({"id": c["id"], "expected": c["expected"], "got": got, "match": got == c["expected"]})

    n = len(results)
    exact = sum(r["match"] for r in results)
    dec_ok = sum(r["got"]["decision"] == r["expected"]["decision"] for r in results)
    false_alarms = sum(r["expected"]["decision"] == "auto_register" and r["got"]["decision"] != "auto_register" for r in results)
    misses = sum(r["expected"]["decision"] != "auto_register" and r["got"]["decision"] == "auto_register" for r in results)
    fp = sum(len(set(r["got"]["violations"]) - set(r["expected"]["violations"])) for r in results)
    fn = sum(len(set(r["expected"]["violations"]) - set(r["got"]["violations"])) for r in results)
    return {
        "metrics": {
            "cases": n,
            "match_rate": round(exact / n, 4) if n else None,
            "decision_accuracy": round(dec_ok / n, 4) if n else None,
            "false_alarms": false_alarms,
            "misses": misses,
            "rule_fp": fp,
            "rule_fn": fn,
        },
        "cases": results,
    }


def compare(cur: dict, base: dict) -> list[str]:
    """ベースラインより悪くなった指標を返す。ケースが増えたときの一致率は割合で比べる。"""
    worse = []
    for k in HIGHER_IS_BETTER:
        a, b = cur.get(k), base.get(k)
        if a is not None and b is not None and a < b:
            worse.append(f"{k}: {b} → {a}")
        if a is None and b is not None and cur.get("cases", 0) == 0 and base.get("cases", 0) > 0:
            worse.append(f"cases: {base['cases']} → 0")
    for k in LOWER_IS_BETTER:
        a, b = cur.get(k, 0), base.get(k, 0)
        if a > b:
            worse.append(f"{k}: {b} → {a}")
    return worse


def table(cur: dict, base: dict | None) -> str:
    rows = ["| 指標 | ベースライン | 今回 |", "|---|---|---|"]
    for k in ("cases", *HIGHER_IS_BETTER, *LOWER_IS_BETTER):
        rows.append(f"| {k} | {'' if base is None else base.get(k)} | {cur.get(k)} |")
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--compare", type=Path, help="比べるベースライン JSON")
    ap.add_argument("--update-baseline", action="store_true", help="下がっていなければベースラインを書き換える")
    ap.add_argument("--llm", default="mock", choices=["mock", "anthropic"])
    ap.add_argument("--cases", type=Path, default=CASES)
    args = ap.parse_args(argv)

    t0 = time.time()
    out = run(load_cases(args.cases), args.llm)
    out["elapsed_sec"] = round(time.time() - t0, 2)
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "latest.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    m = out["metrics"]
    base = None
    if args.compare and args.compare.exists():
        base = json.loads(args.compare.read_text(encoding="utf-8")).get("metrics", {})
    print(table(m, base))
    for r in out["cases"]:
        if not r["match"]:
            print(f"✗ {r['id']}: 期待 {r['expected']} / 結果 {r['got']}")

    if base is not None:
        worse = compare(m, base)
        if worse:
            print("ベースラインより悪化: " + "; ".join(worse), file=sys.stderr)
            return 1
    if args.update_baseline and args.compare:
        args.compare.write_text(json.dumps({"metrics": m}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"ベースラインを更新しました: {args.compare}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
