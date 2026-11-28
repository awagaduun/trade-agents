---
description: 評価を実行し、前回（ベースライン）との差を表で出す
---

`uv run python eval/run_eval.py --compare eval/baseline.json` を実行し、出力された表（指標・ベースライン・今回）をそのまま示してください。
一致しなかったケースがあれば、ケースIDと期待・結果の差を1行ずつ示し、原因の見立てを添えてください。
ベースラインは更新しないでください（更新はループの1周の中で `make eval-update` を使って行う）。
