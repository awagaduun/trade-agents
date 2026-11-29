"""合成サンプル（架空の取引先・金額）と評価ケースを作るスクリプト。

    uv run python data/samples/generate.py

各ケースの「期待判定」は、そのケースに仕込んだ異常から人が決めたもの（実装の出力から作っていない）。
出力:
    data/samples/{po,bl,contracts,declarations}/*.json  照合相手の書類
    data/samples/invoices/*.txt                          請求書（PDF をテキスト化した体裁）
    eval/cases/*.yaml                                    評価ケース（入力と期待判定）
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

CONTRACTS = {
    "CT-F-A": {"supplier": "party:kaiun_a", "incoterms": "FOB", "currency": "USD", "rates": {"thc": 300}},
    "CT-F-B": {"supplier": "party:kaiun_b", "incoterms": "FOB", "currency": "USD", "rates": {"thc": 300}},
    "CT-F-C": {"supplier": "party:forwarder_c", "incoterms": "FOB", "currency": "USD", "rates": {"thc": 300}},
    "CT-F-CIF": {"supplier": "party:kaiun_b", "incoterms": "CIF", "currency": "USD", "rates": {"thc": 300}},
    "CT-C-E": {"supplier": "party:trading_e", "incoterms": "FOB", "currency": "USD", "rates": {}},
    "CT-C-D": {"supplier": "party:shoji_d", "incoterms": "CIF", "currency": "USD", "rates": {}},
    "CT-K-F": {"supplier": "party:tsukan_f", "incoterms": "CIF", "currency": "JPY",
               "rates": {"customs_clearance_fee": 11800, "delivery_fee": 25000}},
    "CT-K-G": {"supplier": "party:tsukan_g", "incoterms": "FOB", "currency": "JPY",
               "rates": {"customs_clearance_fee": 11800, "delivery_fee": 25000}},
    "CT-K-DDP": {"supplier": "party:tsukan_f", "incoterms": "DDP", "currency": "JPY",
                 "rates": {"customs_clearance_fee": 11800}},
}

# 運賃請求書 ----------------------------------------------------------------------
FREIGHT = [
    # id, 請求元表記, 日付, 契約, PO額, 明細, B/Lコンテナ, 請求コンテナ, B/L重量, 請求重量, 期待
    dict(n="F01", sup="架空海運A株式会社", date="2026-06-10", ct="CT-F-A", po=1650,
         lines=[("O/F", 1200), ("BAF", 150), ("THC", 300)], expect=("auto_register", []),
         note="正常。金額・コンテナ・重量すべて一致"),
    dict(n="F02", sup="Kakuu Kaiun B", date="2026-06-18", ct="CT-F-B", po=2000,
         lines=[("Ocean Freight", 1516), ("Bunker Adjustment Factor", 200), ("THC", 300)],
         inv_weight=19000, expect=("hold_for_review", ["R-TOL-005"]),
         note="金額差0.8%（許容内）だが請求重量がB/L比+4.4%"),
    dict(n="F03", sup="架空海運B", date="2026-07-02", ct="CT-F-B", po=1500,
         lines=[("O/F", 1080), ("BAF", 150), ("THC", 300)], expect=("hold_for_review", ["R-TOL-001"]),
         note="金額差2.0%（許容1%超過）"),
    dict(n="F04", sup="KAIUN-A LINE", date="2026-11-05", ct="CT-F-A", po=2000,
         lines=[("O/F", 1500), ("燃油サーチャージ", 250), ("THC", 300)], expect=("auto_register", []),
         note="A社・2026-10-15以降。金額差2.5%は上書きルールR-TOL-001-A（3%）で許容"),
    dict(n="F05", sup="架空海運A", date="2026-09-20", ct="CT-F-A", po=2000,
         lines=[("O/F", 1500), ("BAF", 250), ("THC", 300)], expect=("hold_for_review", ["R-TOL-001"]),
         note="A社だが上書きルールの有効開始（2026-10-15）前なので1%が適用"),
    dict(n="F06", sup="Forwarder C Logistics", date="2026-07-15", ct="CT-F-C", po=1750,
         lines=[("Sea Freight", 1300), ("BAF", 150), ("Terminal Handling Charge", 300)],
         inv_containers=["TGHU1111111", "TGHU9999999"], expect=("hold_for_review", ["R-MAT-002"]),
         note="請求書のコンテナ番号の1本がB/Lにない"),
    dict(n="F07", sup="架空海運B", date="2026-08-01", ct="CT-F-CIF", po=1600,
         lines=[("O/F", 1300), ("THC", 300)], expect=("hold_for_review", ["R-INC-001"]),
         note="CIF契約（運賃は売主負担）なのに買主宛に海上運賃を請求"),
    dict(n="F08", sup="架空フォワーダーC", date="2026-08-12", ct="CT-F-C", po=1800,
         lines=[("O/F", 1300), ("BAF", 150), ("THC", 350)], expect=("hold_for_review", ["R-TOL-007"]),
         note="THC 350 が契約単価 300 を超過（合計は発注額と一致）"),
    dict(n="F09", sup="架空海運A", date="2026-11-12", ct="CT-F-A", po=2100,
         lines=[("O/F", 1200), ("THC", 300), ("Demurrage", 600)], expect=("hold_for_review", [], ["G-001"]),
         note="滞船料あり。違反はないがガイドラインG-001で確認推奨"),
    dict(n="F10", sup="架空海運B", date="2026-09-03", ct="CT-F-B", po=1700,
         lines=[("O/F", 1200), ("THC", 300), ("Peak Season Surcharge", 200)],
         expect=("hold_for_review", [], [], ["Peak Season Surcharge"]),
         note="辞書にない費目名（PSS）があるため unmapped で確認"),
    # M5-2 で追加した新しい請求パターン（2026-11-20 定例: B社は 2026-12-01 から2%まで許容）
    dict(n="F11", sup="架空海運B", date="2026-12-05", ct="CT-F-B", po=2000,
         lines=[("O/F", 1480), ("BAF", 250), ("THC", 300)], expect=("auto_register", []),
         note="B社・2026-12-01以降。金額差1.5%は2%以内"),
    dict(n="F12", sup="架空海運B", date="2026-12-10", ct="CT-F-B", po=2000,
         lines=[("O/F", 1500), ("BAF", 250), ("THC", 300)], expect=("hold_for_review", ["R-TOL-001-B"]),
         note="B社・2026-12-01以降。金額差2.5%は2%超過（上書きルールで違反）"),
    # adopt-4（sample-trade）で追加: J-014（A社3%許容）に違反になるケースがなかった
    dict(n="F13", sup="架空海運A", date="2026-11-18", ct="CT-F-A", po=2000,
         lines=[("O/F", 1520), ("燃油サーチャージ", 250), ("THC", 300)], expect=("hold_for_review", ["R-TOL-001-A"]),
         note="A社・2026-10-15以降。金額差3.5%は上書きルールR-TOL-001-A（3%）も超過（合成）"),
]

# 商業請求書 ----------------------------------------------------------------------
COMMERCIAL = [
    dict(n="C01", sup="Fictional Trading E Ltd.", date="2026-05-20", ct="CT-C-E", po=48000, qty=1200,
         lines=[("Goods", 1200, 40.0)], expect=("auto_register", []), note="正常（FOB）"),
    dict(n="C02", sup="架空商事D", date="2026-06-05", ct="CT-C-D", po=52500, qty=1500,
         lines=[("商品代金", 1500, 35.0)], expect=("auto_register", []), note="正常（CIF）"),
    dict(n="C03", sup="Kakuu Trading D Co., Ltd.", date="2026-06-25", ct="CT-C-D", po=35000, qty=1000,
         lines=[("Goods", 1000, 34.2), ("Cargo Insurance", 1, 800)], expect=("hold_for_review", ["R-INC-005"]),
         note="CIF なのに保険料を別建て（合計は発注額と一致）"),
    dict(n="C04", sup="Fictional Trading E", date="2026-07-08", ct="CT-C-E", po=40000, qty=1000,
         lines=[("Goods", 1000, 40.4)], expect=("hold_for_review", ["R-TOL-002"]), note="金額差1.0%（許容0.5%超過）"),
    dict(n="C05", sup="架空トレーディングE", date="2026-07-21", ct="CT-C-E", po=40000, qty=1000, bl_qty=980,
         lines=[("Goods", 1000, 40.0)], expect=("hold_for_review", ["R-TOL-003"]), note="請求数量1000、B/L数量980"),
    dict(n="C06", sup="Fictional Trading E Ltd.", date="2026-08-04", ct="CT-C-E", po=40000, qty=1000,
         lines=[("Goods", 1000, 40.0), ("Ocean Freight", 1, 1500)],
         expect=("hold_for_review", ["R-INC-002", "R-TOL-002"]),
         note="FOB なのに輸出者が海上運賃を請求。合計も発注額超過"),
    dict(n="C07", sup="Fictional Trading E Ltd.", date="2026-08-19", ct="CT-C-E", po=40000, qty=1000,
         inv_incoterms="CIF", lines=[("Goods", 1000, 40.0)], expect=("hold_for_review", ["R-INC-003"]),
         note="請求書の貿易条件CIFが契約（FOB）と不一致"),
    dict(n="C08", sup="架空商事D", date="2026-09-09", ct="CT-C-D", po=35000, qty=1000, origin=None,
         lines=[("Goods", 1000, 35.0)], expect=("hold_for_review", ["R-REQ-003"]), note="原産国の記載なし"),
    dict(n="C09", sup="架空商事D", date="2026-09-30", ct="CT-C-D", po=35000, qty=1000, inv_currency="EUR",
         lines=[("Goods", 1000, 35.0)], expect=("hold_for_review", ["R-MAT-001"]), note="請求通貨EURが発注通貨USDと不一致"),
    dict(n="C10", sup="Fictional Trading E Ltd.", date="2026-10-14", ct="CT-C-E", po=None, qty=500,
         po_number="PO-C-999", lines=[("Goods", 500, 40.0)], expect=("hold_for_review", ["R-REQ-006"]),
         note="発注番号 PO-C-999 に対応する発注がない"),
]

# 通関業者請求書 --------------------------------------------------------------------
CUSTOMS = [
    dict(n="K01", sup="架空通関F株式会社", date="2026-06-12", ct="CT-K-F", duty=84000, tax=0,
         lines=[("通関料", 11800), ("関税立替金", 84000)], expect=("auto_register", []), note="正常"),
    dict(n="K02", sup="Customs Broker G", date="2026-06-30", ct="CT-K-G", duty=52000, tax=96000,
         lines=[("Customs Clearance Fee", 11800), ("Duty Advance", 52000), ("輸入消費税", 96000)],
         expect=("auto_register", []), note="正常（輸入消費税立替あり）"),
    dict(n="K03", sup="架空通関F", date="2026-07-10", ct="CT-K-F", duty=30000, tax=0,
         lines=[("通関料", 15000), ("関税", 30000)], expect=("hold_for_review", ["R-TOL-004"]),
         note="通関料 15,000 が契約単価 11,800 を超過"),
    dict(n="K04", sup="架空通関G", date="2026-07-28", ct="CT-K-G", duty=41000, tax=0,
         lines=[("通関料", 11800), ("関税立替金", 41500)], expect=("hold_for_review", ["R-TOL-006"]),
         note="関税立替金 41,500 が申告の関税額 41,000 と不一致"),
    dict(n="K05", sup="架空通関F", date="2026-08-08", ct="CT-K-F", duty=20000, tax=0, reg=None,
         lines=[("通関料", 11800), ("関税立替金", 20000)], expect=("hold_for_review", ["R-REQ-005"]),
         note="登録番号の記載なし"),
    dict(n="K06", sup="架空通関F", date="2026-08-22", ct="CT-K-DDP", duty=60000, tax=0,
         lines=[("通関料", 11800), ("関税立替金", 60000)], expect=("hold_for_review", ["R-INC-004"]),
         note="DDP（関税は売主負担）なのに関税立替金を当社に請求"),
    dict(n="K07", sup="架空通関G", date="2026-09-11", ct="CT-K-G", duty=25000, tax=0, inv_bl="BL-K07-X",
         lines=[("通関料", 11800), ("関税立替金", 25000)], expect=("hold_for_review", ["R-MAT-003"]),
         note="請求書のB/L番号が輸入申告のB/L番号と不一致"),
    dict(n="K08", sup="架空通関F", date="2026-09-25", ct="CT-K-F", duty=None, tax=0,
         decl_number="ID-999999", lines=[("通関料", 11800), ("関税立替金", 18000)],
         expect=("hold_for_review", ["R-REQ-004"]), note="申告番号に対応する輸入申告がない"),
    dict(n="K09", sup="架空通関G", date="2026-10-06", ct="CT-K-G", duty=33000, tax=0,
         lines=[("通関料", 11800), ("関税立替金", 33000), ("雑費", 2500)], expect=("hold_for_review", [], ["G-002"]),
         note="雑費あり。違反はないがガイドラインG-002で確認推奨"),
    dict(n="K10", sup="架空通関H", date="2026-10-20", ct="CT-K-F", duty=27000, tax=0,
         lines=[("通関料", 11800), ("関税立替金", 27000)],
         expect=("hold_for_review", ["R-REQ-001"], [], ["架空通関H"]),
         note="取引先が辞書にない（unmapped）。請求元が確定しないため基本項目も欠ける"),
    # M5-1 で追加した新しい請求パターン
    dict(n="K11", sup="架空通関F", date="2026-11-10", ct="CT-K-F", duty=40000, tax=0,
         lines=[("通関料", 11800), ("関税立替金", 40000), ("配送料", 30000)],
         expect=("hold_for_review", ["R-TOL-008"]),
         note="配送料 30,000 が契約単価 25,000 を超過（規程 p.15 の新しい条項）"),
]


def write_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def money(x: float) -> str:
    return f"{x:,.2f}"


def render(kind: str, head: list[tuple[str, object]], lines: list[tuple[str, float, float]]) -> str:
    out = ["INVOICE / 請求書", f"種類: {kind}"]
    for k, v in head:
        if v is not None:
            out.append(f"{k}: {v}")
    out.append("--- 明細（費目 | 数量 | 単価 | 金額） ---")
    total = 0.0
    for label, qty, price in lines:
        amt = round(qty * price, 2)
        total += amt
        out.append(f"{label} | {qty:g} | {money(price)} | {money(amt)}")
    out.append("---")
    out.append(f"合計: {money(total)}")
    return "\n".join(out) + "\n"


def expected(spec: dict) -> dict:
    e = spec["expect"]
    return {
        "decision": e[0],
        "violations": sorted(e[1]),
        "guidelines": sorted(e[2]) if len(e) > 2 else [],
        "unmapped": sorted(e[3]) if len(e) > 3 else [],
    }


def write_case(spec: dict, invoice_file: str) -> None:
    case = {
        "id": spec["n"],
        "description": spec["note"],
        "input": invoice_file,
        "expected": expected(spec),
    }
    path = ROOT / "eval" / "cases" / f"{spec['n']}.yaml"
    path.write_text(yaml.safe_dump(case, allow_unicode=True, sort_keys=False), encoding="utf-8")


def main() -> None:
    for cid, c in CONTRACTS.items():
        write_json(HERE / "contracts" / f"{cid}.json", {
            "id": f"doc:contract/{cid}", "document_number": cid, "document_date": "2026-04-01",
            "supplier": c["supplier"], "incoterms": c["incoterms"], "currency": c["currency"],
            "rates": [{"charge_type": f"charge:{k}", "amount": v} for k, v in sorted(c["rates"].items())],
        })

    for s in FREIGHT:
        n = s["n"]
        c = CONTRACTS[s["ct"]]
        containers = [f"TGHU{n[1:]}{i}{i}{i}{i}{i}{i}"[:11] for i in (1, 2)]
        if n == "F06":
            containers = ["TGHU1111111", "TGHU2222222"]
        weight = 18200
        write_json(HERE / "po" / f"PO-{n}.json", {
            "id": f"doc:po/PO-{n}", "document_number": f"PO-{n}", "document_date": s["date"][:8] + "01",
            "supplier": c["supplier"], "currency": "USD", "total_amount": s["po"], "contract_number": s["ct"],
        })
        write_json(HERE / "bl" / f"BL-{n}.json", {
            "id": f"doc:bl/BL-{n}", "document_number": f"BL-{n}", "document_date": s["date"][:8] + "01",
            "containers": containers, "gross_weight": weight, "total_quantity": 2,
        })
        head = [
            ("請求番号", f"INV-{n}"), ("請求日", s["date"]), ("請求元", s["sup"]), ("通貨", "USD"),
            ("発注番号", f"PO-{n}"), ("B/L番号", f"BL-{n}"), ("契約番号", s["ct"]),
            ("コンテナ", ", ".join(s.get("inv_containers", containers))),
            ("総重量(kg)", s.get("inv_weight", weight)),
        ]
        text = render("運賃請求書", head, [(lab, 1, amt) for lab, amt in s["lines"]])
        f = HERE / "invoices" / f"{n}.txt"
        f.parent.mkdir(exist_ok=True)
        f.write_text(text, encoding="utf-8")
        write_case(s, f"data/samples/invoices/{n}.txt")

    for s in COMMERCIAL:
        n = s["n"]
        c = CONTRACTS[s["ct"]]
        if s["po"] is not None:
            write_json(HERE / "po" / f"PO-{n}.json", {
                "id": f"doc:po/PO-{n}", "document_number": f"PO-{n}", "document_date": s["date"][:8] + "01",
                "supplier": c["supplier"], "currency": "USD", "total_amount": s["po"],
                "total_quantity": s["qty"], "contract_number": s["ct"],
            })
        write_json(HERE / "bl" / f"BL-{n}.json", {
            "id": f"doc:bl/BL-{n}", "document_number": f"BL-{n}", "document_date": s["date"],
            "containers": [f"MSCU{n[1:]}00001"], "gross_weight": 12000, "total_quantity": s.get("bl_qty", s["qty"]),
        })
        head = [
            ("請求番号", f"INV-{n}"), ("請求日", s["date"]), ("請求元", s["sup"]),
            ("通貨", s.get("inv_currency", "USD")), ("発注番号", s.get("po_number", f"PO-{n}")),
            ("B/L番号", f"BL-{n}"), ("契約番号", s["ct"]),
            ("インコタームズ", s.get("inv_incoterms", c["incoterms"])),
            ("原産国", s.get("origin", "VN")), ("品目分類", "家具部材"), ("数量合計", s["qty"]),
        ]
        text = render("商業請求書", head, s["lines"])
        (HERE / "invoices" / f"{n}.txt").write_text(text, encoding="utf-8")
        write_case(s, f"data/samples/invoices/{n}.txt")

    for s in CUSTOMS:
        n = s["n"]
        if s["duty"] is not None:
            write_json(HERE / "declarations" / f"ID-{n}.json", {
                "id": f"doc:declaration/ID-{n}", "document_number": f"ID-{n}", "document_date": s["date"],
                "bl_number": f"BL-{n}", "currency": "JPY", "duty_amount": s["duty"],
                "consumption_tax_amount": s["tax"],
            })
        head = [
            ("請求番号", f"INV-{n}"), ("請求日", s["date"]), ("請求元", s["sup"]),
            ("登録番号", s.get("reg", "T9" + n[1:].rjust(12, "0"))), ("通貨", "JPY"),
            ("申告番号", s.get("decl_number", f"ID-{n}")), ("B/L番号", s.get("inv_bl", f"BL-{n}")),
            ("契約番号", s["ct"]),
        ]
        text = render("通関業者請求書", head, [(lab, 1, amt) for lab, amt in s["lines"]])
        (HERE / "invoices" / f"{n}.txt").write_text(text, encoding="utf-8")
        write_case(s, f"data/samples/invoices/{n}.txt")

    print("サンプルと評価ケースを書き出しました")


if __name__ == "__main__":
    main()
