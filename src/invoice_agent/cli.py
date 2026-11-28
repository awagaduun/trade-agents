"""invoice-agent コマンド。

    invoice-agent process <請求書...>        照合して登録または確認キューへ
    invoice-agent queue                      確認キューの一覧
    invoice-agent review <thread> approve|reject --reason "..."  人の判断で再開
    invoice-agent mine <文書・会議録...>     ルール候補を rules/_candidates/ に出す
    invoice-agent candidates                 ルール候補の一覧
    invoice-agent approve <候補ファイル>     候補を rules/ に反映（コンパイルし直す）
    invoice-agent reject <候補ファイル>      候補を却下
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import config


def _print(obj: object) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def _runner(args: argparse.Namespace):
    from .agent.deps import AgentDeps
    from .agent.runner import AgentRunner
    from .llm import get_llm

    return AgentRunner(AgentDeps.default(llm=get_llm(args.llm), dry_run=getattr(args, "dry_run", False)))


def cmd_process(args: argparse.Namespace) -> int:
    runner = _runner(args)
    for f in args.files:
        res = runner.process(f)
        print(f"■ {f}  → {res['decision']}  (thread {res['thread_id']})")
        print("  " + (res["explanation"] or "").replace("\n", "\n  "))
        if res["registration"]:
            print(f"  登録: {res['registration']}")
    return 0


def cmd_queue(args: argparse.Namespace) -> int:
    _print(_runner(args).queue())
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    mappings = dict(m.split("=", 1) for m in args.map or [])
    res = _runner(args).resume(args.thread, args.decision, reason=args.reason, reviewer=args.reviewer, mappings=mappings)
    _print({k: res[k] for k in ("thread_id", "status", "decision", "review", "registration", "candidates", "errors")})
    return 0


def cmd_mine(args: argparse.Namespace) -> int:
    from .llm import get_llm
    from .rule_miner import mine_file

    llm = get_llm(args.llm)
    for f in args.files:
        print(f"■ {f}")
        for r in mine_file(Path(f), llm):
            print(f"  [{r['status']}] {r.get('path') or r.get('of') or r.get('errors')}  「{r['quote']}」")
    return 0


def cmd_candidates(args: argparse.Namespace) -> int:
    from .candidates import list_candidates

    for c in list_candidates():
        print(f"{c.path.name}\t{c.kind}\t{c.id}\t{c.data.get('name') or c.data.get('label') or ''}")
    return 0


def cmd_approve(args: argparse.Namespace) -> int:
    from .candidates import approve_candidate

    _print(approve_candidate(Path(args.file)))
    return 0


def cmd_reject(args: argparse.Namespace) -> int:
    from .candidates import reject_candidate

    print(reject_candidate(Path(args.file), args.reason))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="invoice-agent", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--llm", choices=["mock", "anthropic"], default=None, help="LLM（既定は環境変数 INVOICE_AGENT_LLM）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("process")
    p.add_argument("files", nargs="+")
    p.add_argument("--dry-run", action="store_true", help="ERP 登録・確認キュー保存をしない")
    p.set_defaults(func=cmd_process)

    sub.add_parser("queue").set_defaults(func=cmd_queue)

    p = sub.add_parser("review")
    p.add_argument("thread")
    p.add_argument("decision", choices=["approve", "reject"])
    p.add_argument("--reason", default="")
    p.add_argument("--reviewer", default="担当者")
    p.add_argument("--map", action="append", help="辞書未登録の表記の対応付け 例: 'Peak Season Surcharge=charge:baf'")
    p.set_defaults(func=cmd_review)

    p = sub.add_parser("mine")
    p.add_argument("files", nargs="+")
    p.set_defaults(func=cmd_mine)

    sub.add_parser("candidates").set_defaults(func=cmd_candidates)

    p = sub.add_parser("approve")
    p.add_argument("file")
    p.set_defaults(func=cmd_approve)

    p = sub.add_parser("reject")
    p.add_argument("file")
    p.add_argument("--reason", default="")
    p.set_defaults(func=cmd_reject)

    args = ap.parse_args(argv)
    config.RUNTIME.mkdir(parents=True, exist_ok=True)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
