"""ERP の請求登録 API を模したもの。登録内容は JSON Lines に追記する。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .. import config


class DuplicateInvoiceError(RuntimeError):
    pass


class ErpMock:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (config.RUNTIME / "erp_registered.jsonl")

    def list(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return [json.loads(x) for x in self.path.read_text(encoding="utf-8").splitlines() if x.strip()]

    def register(self, invoice: dict[str, Any], approved_by: str | None = None) -> dict[str, Any]:
        existing = self.list()
        key = (invoice.get("supplier"), invoice.get("document_number"))
        if any((r["supplier"], r["document_number"]) == key for r in existing):
            raise DuplicateInvoiceError(f"二重登録です: {key}")
        rec = {
            "erp_id": f"ERP-{len(existing) + 1:06d}",
            "document_number": invoice.get("document_number"),
            "supplier": invoice.get("supplier"),
            "currency": invoice.get("currency"),
            "total_amount": invoice.get("total_amount"),
            "kind": invoice.get("kind"),
            "approved_by": approved_by or "auto",
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return {"status": "registered", **rec}
