"""python -m invoice_agent.compiler : rules/*.yaml を generated/ にコンパイルする。"""

from __future__ import annotations

import argparse
import json
import sys

from .. import config
from .loader import RuleError, load_ruleset
from .shacl import compile_to_shacl


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="検証だけ行い、ファイルは書かない")
    args = ap.parse_args(argv)
    try:
        rs = load_ruleset()
    except RuleError as e:
        print(f"ルールのエラー: {e}", file=sys.stderr)
        return 1
    g = compile_to_shacl(rs)
    ttl = "# 自動生成ファイル（手で編集しない）: python -m invoice_agent.compiler\n" + g.serialize(format="turtle")
    index = json.dumps(rs.index(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if not args.check:
        config.GENERATED.mkdir(exist_ok=True)
        config.RULE_SHAPES.write_text(ttl, encoding="utf-8")
        config.RULE_INDEX.write_text(index, encoding="utf-8")
    print(f"ルール {len(rs.rules)} 件、ガイドライン {len(rs.guidelines)} 件をコンパイルしました")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
