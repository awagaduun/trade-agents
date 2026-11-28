"""ontology/trade.yaml から docs/ontology.md（クラス図・クラス一覧・項目一覧）を作る。

`make diagram` から呼ぶ。docs/ontology.md は生成物なので手で編集しない。
"""

from __future__ import annotations

import sys
from pathlib import Path

from linkml_runtime.utils.schemaview import SchemaView

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "ontology" / "trade.yaml"
OUT = ROOT / "docs" / "ontology.md"


def _cell(text: str | None) -> str:
    return (text or "").replace("\n", " ").replace("|", "\\|").strip()


def _type_label(sv: SchemaView, slot_name: str) -> str:
    slot = sv.get_slot(slot_name)
    rng = slot.range or sv.schema.default_range or "string"
    return f"{rng}[]" if slot.multivalued else rng


def render(sv: SchemaView) -> str:
    classes = sorted(sv.all_classes(), key=lambda n: n)
    class_names = set(classes)
    out: list[str] = []
    w = out.append

    w("<!-- 自動生成: `make diagram`（scripts/gen_ontology_doc.py）。手で編集しない -->")
    w(f"# {sv.schema.title}\n")
    w(f"{(sv.schema.description or '').strip()}\n")
    w("元ファイル: `ontology/trade.yaml`\n")

    w("## クラス図\n")
    w("各クラスには、そのクラスで宣言した項目だけを載せる。親クラスの項目は継承（白抜き矢印）で引き継ぐ。\n")
    w("```mermaid")
    w("classDiagram")
    for name in classes:
        c = sv.get_class(name)
        w(f"    class {name} {{")
        if c.abstract:
            w("        <<abstract>>")
        for s in c.slots:
            w(f"        +{_type_label(sv, s)} {s}")
        w("    }")
    for name in classes:
        c = sv.get_class(name)
        if c.is_a:
            w(f"    {c.is_a} <|-- {name}")
    for name in classes:
        for s in sv.get_class(name).slots:
            rng = sv.get_slot(s).range
            if rng in class_names:
                card = '"*"' if sv.get_slot(s).multivalued else '"0..1"'
                w(f"    {name} --> {card} {rng} : {s}")
    w("```\n")

    w("## クラス一覧\n")
    w("| クラス | 親 | 説明 | 宣言した項目 |")
    w("|---|---|---|---|")
    for name in classes:
        c = sv.get_class(name)
        slots = ", ".join(f"`{s}`" for s in c.slots)
        abstract = "（抽象）" if c.abstract else ""
        w(f"| `{name}`{abstract} | {f'`{c.is_a}`' if c.is_a else ''} | {_cell(c.description)} | {slots} |")
    w("")

    w("## 項目（スロット）一覧\n")
    w("| 項目 | 型 | 説明 | 使うクラス |")
    w("|---|---|---|---|")
    used: dict[str, list[str]] = {}
    for name in classes:
        for s in sv.get_class(name).slots:
            used.setdefault(s, []).append(name)
    for s in sorted(sv.all_slots()):
        users = ", ".join(f"`{n}`" for n in used.get(s, []))
        w(f"| `{s}` | `{_type_label(sv, s)}` | {_cell(sv.get_slot(s).description)} | {users} |")
    w("")

    if sv.all_enums():
        w("## 列挙型\n")
        for name in sorted(sv.all_enums()):
            vals = ", ".join(f"`{v}`" for v in sv.get_enum(name).permissible_values)
            w(f"- `{name}`: {vals}")
        w("")
    return "\n".join(out)


def main() -> int:
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(render(SchemaView(str(SRC))), encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)} を作りました", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
