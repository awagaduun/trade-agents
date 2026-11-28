"""M5: 新しい請求パターンに、ルールYAMLの追加だけで対応できる（コードは変えない）。

git の差分で src/ が変わっていないことは scripts/verify_no_code_change.sh で確かめる。
ここでは「YAML を足すだけで判定が変わる」ことを確かめる。
"""

import yaml

from conftest import make_deps
from invoice_agent.agent.runner import AgentRunner

NEW_PATTERN = """INVOICE / 請求書
種類: 運賃請求書
請求番号: INV-T01
請求日: 2026-11-01
請求元: 架空海運B
通貨: USD
発注番号: PO-F03
B/L番号: BL-F03
コンテナ: TGHU0311111, TGHU0322222
総重量(kg): 18200
--- 明細（費目 | 数量 | 単価 | 金額） ---
O/F | 1 | 1,000.00 | 1,000.00
BAF | 1 | 200.00 | 200.00
THC | 1 | 300.00 | 300.00
---
合計: 1,500.00
"""

NEW_RULE = [{
    "id": "R-REQ-950",
    "name": "運賃請求書は契約番号が必要",
    "applies_to": "FreightInvoice",
    "check": {"required": ["invoice.contract_number", "contract"]},
    "on_violation": "hold_for_review",
    "source": {"meeting": "2026-11-27 テスト", "quote": "契約番号のない運賃請求は THC の単価を確かめられない"},
}]


def test_rule_yaml_alone_changes_the_decision(store, tmp_path, tmp_rules):
    before = AgentRunner(make_deps(store, tmp_path, rules_dir=tmp_rules, dry_run=True), persistent=False)
    assert before.process(text=NEW_PATTERN)["violations"] == []

    (tmp_rules / "extra.yaml").write_text(yaml.safe_dump(NEW_RULE, allow_unicode=True), encoding="utf-8")
    after = AgentRunner(make_deps(store, tmp_path, rules_dir=tmp_rules, dry_run=True), persistent=False)
    assert after.process(text=NEW_PATTERN)["violations"] == ["R-REQ-950"]
