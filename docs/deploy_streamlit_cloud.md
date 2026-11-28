# Streamlit Community Cloud で動かす

レビュー画面（`ui/review_app.py`）を Streamlit Community Cloud に載せて、ブラウザから試せるようにする手順。

## 用意してあるもの
| ファイル | 役割 |
|---|---|
| `requirements.txt` | 依存（`uv.lock` から `make requirements` で生成。`scripts/loop_check.sh` が一致を確かめる） |
| `.streamlit/config.toml` | 画面の設定 |
| `.streamlit/secrets.toml.example` | Secrets の書き方の例（実 LLM を使うときだけ） |
| `ui/review_app.py` | エントリポイント。パッケージを入れなくても `src/` を読み込んで動く |

## 手順
1. https://share.streamlit.io に GitHub アカウントでログインする（private リポジトリを読む許可を求められたら許可する）
2. 「Create app」→ GitHub のリポジトリから作る
   - Repository: `awagaduun/trade-agents`
   - Branch: `main`
   - Main file path: `ui/review_app.py`
3. 「Advanced settings」で Python のバージョンを **3.12** にする（3.12 で動作確認している）
4. Secrets は空のままでよい（モック LLM で動き、課金は発生しない）
5. 「Deploy」。初回は依存のインストールに数分かかる

## 試し方
1. サイドバーの「選んだ請求書を処理」→ 自動登録と確認キュー行きに分かれる
2. 「確認キュー」タブで理由を書いて「承認して登録」→ 理由からルール候補が作られる
3. 「ルール候補」タブで候補を承認 → ルールに追記される
4. サイドバーの「請求書のテキストを貼り付けて処理」で同じ請求書をもう一度処理 → 今度は自動登録になる
5. サイドバーの「規程・会議録からルール候補を出す」で、規程と会議録から候補を出せる

## 注意
- **保存したものは消える。** 承認したルール・確認キュー・登録はアプリのファイルに書かれ、再起動や再デプロイで GitHub の状態に戻る。
  残したいルールは「ルール候補」タブの YAML をコピーし、リポジトリの `rules/` に入れてコミットする
- **見られる人の範囲。** 公開範囲は Community Cloud のアプリ設定（Sharing）で確かめること。この画面にはログイン機能がなく、
  見られる人は誰でもルールの承認や登録ができる。サンプルデータはすべて架空
- **実 LLM を使う場合。** アプリ設定の Secrets に `.streamlit/secrets.toml.example` の2行（`INVOICE_AGENT_LLM` と `ANTHROPIC_API_KEY`）を書く。
  書かない限り、キーがあってもモック LLM を使う（公開した画面から意図せず課金 API を呼ばないため）
- **共有状態。** 同時に開いた人どうしで確認キューとルールを共有する（デモ用の作り）
