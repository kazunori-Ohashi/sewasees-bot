# テスト

## 実行方法

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

テスト開始時に `STATE_DIR` を専用の一時ディレクトリへ切り替えるため、開発者の `.env` やVPSの永続データには触れません。Discord、OpenAI、SMTPへも通常のpytestから実接続しません。

## 主な検証範囲

| 範囲 | 主なテスト |
| --- | --- |
| 原型保存 | 原音声の先行保存、SHA-256、manifest、権限、重複防止 |
| 思考継続 | 新規思考、Discord返信による継続、最大8発話の文脈 |
| 派生物 | 文字起こし、忠実整形、知的応答、JSON索引、完全版Markdown |
| AI処理 | gpt-5.4とminiの二段階分離、再試行、JSON Schema検証 |
| 障害保護 | 文字起こし、生成、SMTP失敗後も原音声と記録を維持 |
| メール | 完全版本文、Markdown添付、Discord上の送信状態 |
| 既存機能 | レート制限、記事プロンプト、ファイル形式、記事生成 |
| セキュリティ | 危険な実行形式の拒否、所有者向け処理の回帰 |

## 構成

```text
tests/
├── conftest.py
├── unit/
├── integration/
├── security/
├── system/
├── test_mind_store.py
├── test_thought_pipeline.py
├── test_voice_thoughts.py
└── test_voice_thought_email.py
```

`tests/system/k6_load.js` は負荷試験用の補助スクリプトで、pytestには含まれません。

## 実API確認

`ops/smoke_test_*.py` と `ops/compare_*.py` はOpenAI APIを実際に呼び出します。通常の回帰テストとは分離されており、APIキー、費用、重複処理を確認したうえで手動実行します。
