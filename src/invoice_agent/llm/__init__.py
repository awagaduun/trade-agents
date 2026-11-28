"""LLM の差し替え口。

INVOICE_AGENT_LLM=mock|anthropic で選ぶ。未設定なら、ANTHROPIC_API_KEY があれば anthropic、なければ mock。
"""

from __future__ import annotations

import os

from .base import LLM, ExtractedInvoice, ExtractedLine, MappingSuggestion
from .mock import MockLLM


def get_llm(name: str | None = None) -> LLM:
    name = name or os.environ.get("INVOICE_AGENT_LLM")
    if name is None:
        name = "anthropic" if os.environ.get("ANTHROPIC_API_KEY") else "mock"
    if name == "mock":
        return MockLLM()
    if name == "anthropic":
        from .anthropic_llm import AnthropicLLM

        return AnthropicLLM()
    raise ValueError(f"未知の LLM: {name}（mock か anthropic）")


__all__ = ["LLM", "ExtractedInvoice", "ExtractedLine", "MappingSuggestion", "MockLLM", "get_llm"]
