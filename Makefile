# オントロジー型 請求書照合エージェント
SHELL := /bin/bash
UV ?= uv
RUN := $(UV) run --quiet
export PYTHONWARNINGS := ignore::DeprecationWarning
# オントロジーのファイルは domain.yaml の ontology から取る（例 ontology/trade.yaml → generated/trade.*）
ONTO := $(shell sed -n 's/^ontology:[[:space:]]*//p' domain.yaml)
ONAME := $(basename $(notdir $(ONTO)))

.PHONY: requirements setup gen gen-schema _gen-schema gen-rules samples test lint fmt eval eval-update loop-check loop mine review-ui demo clean-runtime

setup:  ## 依存を入れる（PDF 読み取りの Docling は任意: uv sync --extra pdf）
	$(UV) sync --quiet

gen: gen-schema gen-rules  ## generated/ を作り直す（手編集禁止）

gen-schema:
	@mkdir -p generated
	@if [ ! -f $(ONTO) ]; then echo "$(ONTO) がまだないので生成をとばします"; exit 0; fi; \
	$(MAKE) --no-print-directory _gen-schema

_gen-schema:
	$(RUN) gen-owl --no-metadata $(ONTO) > generated/$(ONAME).owl.ttl 2>/dev/null
	$(RUN) gen-shacl --no-metadata $(ONTO) > generated/$(ONAME).shacl.ttl 2>/dev/null
	$(RUN) gen-pydantic --meta None $(ONTO) > generated/$(ONAME)_pydantic.py 2>/dev/null
	@if [ -f rules/_schema.yaml ]; then $(RUN) gen-pydantic --meta None rules/_schema.yaml > generated/rules_pydantic.py 2>/dev/null; fi

gen-rules:
	@if [ ! -d src/invoice_agent/compiler ]; then echo "ルールコンパイラがまだないので生成をとばします"; exit 0; fi; \
	$(RUN) python -m invoice_agent.compiler

samples:  ## 合成サンプルと評価ケースを作り直す
	$(RUN) python data/samples/generate.py

requirements:  ## Streamlit Community Cloud 用の requirements.txt を uv.lock から作り直す
	$(UV) export --quiet --no-dev --no-hashes --no-emit-project --format requirements-txt -o requirements.txt

lint:
	$(RUN) ruff check .

fmt:
	$(RUN) ruff check --fix .
	$(RUN) ruff format .

test:
	$(RUN) pytest -q

eval:  ## 評価を実行してベースラインと比べる
	$(RUN) python eval/run_eval.py --compare eval/baseline.json

eval-update:  ## 評価が下がっていなければベースラインを更新する
	$(RUN) python eval/run_eval.py --compare eval/baseline.json --update-baseline

loop-check:  ## 1周の最後に必ず実行する検証
	bash scripts/loop_check.sh

mine:  ## 規程・会議録からルール候補を出す
	$(RUN) invoice-agent mine data/samples/docs/支払規程_v3.txt data/samples/meetings/*.txt

review-ui:
	$(RUN) streamlit run ui/review_app.py

demo:  ## サンプル請求書を処理して結果を表示する
	$(RUN) invoice-agent process data/samples/invoices/F01.txt data/samples/invoices/F03.txt

clean-runtime:
	rm -rf data/runtime
