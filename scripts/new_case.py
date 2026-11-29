"""新しい案件を始める: サンプル（貿易請求書照合）を消し、最小のオントロジー・空のルール・0件の評価にする。

    make new-case NAME=<案件名>                 # 消す内容を表示して確認してから実行
    uv run python scripts/new_case.py <案件名> --yes

残すもの: エンジン（src/）、skill（.claude/skills/）、スクリプト、テストと固定データ（tests/fixtures/）、
         rules/_schema.yaml、vocab/currencies.skos.ttl、UI、文書
消すもの: data/samples/、adoption/ の既存の案件、eval/cases/、rules/ のルール・候補、ontology/ の既存のオントロジー、
         generated/、取引先と明細区分の辞書の中身、loop/ の記録
テンプレートは templates/new_case/ にある。
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TEMPLATES = REPO / "templates" / "new_case"


def plan(root: Path) -> list[Path]:
    """消す（作り直す）ファイルとフォルダ。"""
    targets = [root / "data" / "samples", root / "data" / "runtime", root / "eval" / "results", root / "generated"]
    targets += sorted((root / "adoption").glob("*")) if (root / "adoption").exists() else []
    targets += sorted((root / "eval" / "cases").glob("*.yaml"))
    targets += [p for p in sorted((root / "rules").glob("*.yaml")) if p.name != "_schema.yaml"]
    targets += [p for p in sorted((root / "rules" / "_candidates").glob("*")) if p.name != ".gitkeep"]
    targets += sorted((root / "ontology").glob("*.yaml"))
    targets += [root / "vocab" / "charge_types.skos.ttl", root / "vocab" / "parties.skos.ttl"]
    targets += [root / "domain.yaml", root / "loop" / "journal.md", root / "loop" / "backlog.md"]  # ひな形で置き換える
    return [p for p in targets if p.exists()]


def _render(text: str, name: str) -> str:
    today = dt.date.today().isoformat()
    return (text.replace("{{name_id}}", name.replace("-", "_"))
            .replace("{{name}}", name).replace("{{date}}", today))


def _write(src: Path, dst: Path, name: str) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(_render(src.read_text(encoding="utf-8"), name), encoding="utf-8")


def generate(root: Path, ontology: Path) -> None:
    """generated/ を作る（make gen と同じ内容）。"""
    env = {**os.environ, "INVOICE_AGENT_ROOT": str(root)}
    gen = root / "generated"
    gen.mkdir(exist_ok=True)
    bindir = Path(sys.executable).parent
    stem = ontology.stem
    for tool, args, out in (
        ("gen-owl", ["--no-metadata"], f"{stem}.owl.ttl"),
        ("gen-shacl", ["--no-metadata"], f"{stem}.shacl.ttl"),
        ("gen-pydantic", ["--meta", "None"], f"{stem}_pydantic.py"),
        ("gen-pydantic", ["--meta", "None"], "rules_pydantic.py"),
    ):
        src = root / "rules" / "_schema.yaml" if out == "rules_pydantic.py" else ontology
        with open(gen / out, "w", encoding="utf-8") as f:
            subprocess.run([str(bindir / tool), *args, str(src)], stdout=f, stderr=subprocess.DEVNULL, check=True, env=env)
    subprocess.run([sys.executable, "-m", "invoice_agent.compiler"], check=True, env=env)


def new_case(root: Path, name: str) -> None:
    for p in plan(root):
        shutil.rmtree(p) if p.is_dir() else p.unlink()

    t = TEMPLATES
    _write(t / "domain.yaml", root / "domain.yaml", name)
    onto = root / "ontology" / f"{name}.yaml"
    _write(t / "ontology" / "core.yaml", onto, name)
    for f in (t / "vocab").glob("*.ttl"):
        _write(f, root / "vocab" / f.name, name)
    for f in (t / "rules").glob("*.yaml"):
        _write(f, root / "rules" / f.name, name)
    for f in (t / "loop").glob("*.md"):
        _write(f, root / "loop" / f.name, name)
    _write(t / "adoption" / "scope.yaml", root / "adoption" / name / "scope.yaml", name)

    for d in ("rules/_candidates", "eval/cases", "data/reference"):
        (root / d).mkdir(parents=True, exist_ok=True)
        (root / d / ".gitkeep").touch()
    (root / "data" / "private").mkdir(parents=True, exist_ok=True)  # 実データの置き場所（.gitignore 済み）
    empty = {"cases": 0, "match_rate": None, "decision_accuracy": None,
             "false_alarms": 0, "misses": 0, "rule_fp": 0, "rule_fn": 0}
    (root / "eval" / "baseline.json").write_text(
        json.dumps({"metrics": empty}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    generate(root, onto)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name", help="案件名（英小文字・数字・ハイフン。例 expense-check）")
    ap.add_argument("--root", type=Path, default=Path(os.environ.get("INVOICE_AGENT_ROOT", REPO)))
    ap.add_argument("--yes", action="store_true", help="確認せずに実行する")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,40}", a.name):
        print("案件名は英小文字で始まる英小文字・数字・ハイフン（2〜41文字）にしてください", file=sys.stderr)
        return 2
    targets = plan(a.root)
    print(f"案件 {a.name} を始めます。次を削除し、ひな形を置きます（{a.root}）:")
    for p in targets:
        print(f"  - {p.relative_to(a.root)}")
    if not a.yes:
        if input("実行しますか？ [y/N] ").strip().lower() != "y":
            print("中止しました")
            return 1
    new_case(a.root, a.name)
    print(f"完了。次は /adopt {a.name}（Claude Code）か、adoption/{a.name}/scope.yaml を埋めてください")
    return 0


if __name__ == "__main__":
    sys.exit(main())
