# 秘書Bot プログラム仕様書

文書版: 1.0

対象実装: 2026-08-14時点の完成版
対象リポジトリ: `kazunori-Ohashi/sewasees-bot`

## 1. 目的

本プログラムは、所有者がDiscordへ投稿した音声メッセージを一次資料として保全し、AIによる文字起こし・知的応答・構造化索引を作成して、後から検索・比較・発展できる思考記録へ変換する個人用Discord Botである。

中心要件は「発話の原型を失わないこと」である。AI出力は原音声の代替ではなく、原音声から生成された版管理可能な派生物として扱う。

### 1.1 主な利用目的

- 眠気、酔い、移動中などに生まれた未完成な連想の保存
- 発話内容に対する共同研究者型の知的応答
- 命題、区別、因果関係、含意、反証、概念、変数、タグへのコード化
- 同一テーマへの追加発話による思考の継続
- 完全版Markdownのメール配送
- 保存した材料の記事化、要約、投稿文作成

### 1.2 非対象

- Discordボイスチャンネルの常時録音
- 周囲の会話や端末マイクのバックグラウンド収集
- 医療・法律・会計等の専門判断の自動確定
- Xへの無確認自動投稿
- 複数一般ユーザー向けの課金・権限管理
- 原音声の自動削除

## 2. システム構成

```text
Discord音声メッセージ
        │
        ▼
所有者判定 ──拒否──> 所有者以外
        │
        ▼
原音声の先行保存 + SHA-256 + SQLite索引
        │
        ▼
Whisper文字起こし
        │
        ▼
gpt-5.4: 自由形式の知的応答
        │
        ▼
gpt-5.4-mini: 構造化索引JSON
        │
        ├──> 版付き派生ファイル群
        ├──> Discord要約
        └──> SMTPメール本文 + Markdown添付
```

### 2.1 実行構成

- 言語: Python 3.11以上
- Discordライブラリ: discord.py 2.x
- AI API: OpenAI Python SDK 1.x
- 音声認識: OpenAI Audio Transcriptions API
- メタデータ索引: SQLite
- ユーザー設定: YAML
- キャッシュ・送信履歴: JSON
- 音声・派生物: ローカルファイルシステム
- 音声・動画変換: FFmpeg
- 本番実行: Docker Compose、単一Botコンテナ

HTTP受信ポートは持たない。Discord Gateway、OpenAI API、SMTPサーバーへ外向き接続する。

## 3. モジュール仕様

| モジュール | 責務 |
| --- | --- |
| `tdd_bot.py` | Bot起動、所有者認証、スラッシュコマンド、ファイル処理、メール、リアクション |
| `voice_thoughts.py` | 音声思考の受付から保存・生成・通知までのオーケストレーション |
| `mind_store.py` | 原音声の先行保存、派生物の追記、SQLite索引、メッセージと思考の関連付け |
| `thought_pipeline.py` | 知的応答と構造化索引の二段階OpenAI呼び出し |
| `mind_engine_v4.py` | 現行プロンプト、JSON Schema、入力構築、索引検証 |
| `mind_engine_v3.py` | 完全版MarkdownとDiscord要約のレンダリング |
| `prompts.yaml` | 記事、要約、Markdown整形、X投稿支援のプロンプト |
| `ops/` | 復旧、実送信、モデル比較、スモークテスト、Docker導入補助 |

`mind_engine.py`、`mind_engine_v2.py`、`mind_engine_v3.py`、`thought_completion.py` の一部は、プロンプト設計の変遷と回帰テストのため残している。音声思考の本番経路は `mind_engine_v4.py` と `thought_pipeline.py` を使用する。

## 4. 設定仕様

### 4.1 必須環境変数

| 変数 | 内容 | 検証 |
| --- | --- | --- |
| `DISCORD_TOKEN` | Discord Botトークン | 起動時に空値・プレースホルダーを拒否 |
| `OPENAI_API_KEY` | OpenAI APIキー | 起動時に空値・プレースホルダーを拒否 |
| `OWNER_USER_ID` | 利用を許可するDiscordユーザーID | 数字であることを起動時に検証 |
| `DISCORD_GUILD_ID` | コマンドを登録するDiscordサーバーID | 数字であることを起動時に検証 |

### 4.2 AI・保存設定

| 変数 | 既定値 | 用途 |
| --- | --- | --- |
| `OPENAI_MODEL` | `gpt-5.4-mini` | 記事、要約、整形、X投稿文 |
| `THOUGHT_REASONING_MODEL` | `gpt-5.4` | 音声思考の知的応答 |
| `THOUGHT_CODING_MODEL` | `gpt-5.4-mini` | 音声思考の構造化索引 |
| `OPENAI_TRANSCRIPTION_MODEL` | `whisper-1` | 音声認識 |
| `VOICE_SOURCE_MAX_MB` | `100` | 音声思考モードの原音声上限 |
| `STATE_DIR` | `.` | 永続データの基点。Composeでは `/var/lib/sewasees-bot` |
| `BOT_ID` | `tdd_bot` | メール登録と履歴を区別する識別子 |

### 4.3 SMTP・運用設定

| 変数 | 既定値 | 用途 |
| --- | --- | --- |
| `SMTP_HOST` | `localhost` | SMTPホスト |
| `SMTP_PORT` | `25` | SMTPポート |
| `SMTP_USER` | 空 | SMTP認証ユーザー |
| `SMTP_PASS` | 空 | SMTP認証パスワード |
| `EMAIL_SENDER` | `SMTP_USER` | Fromアドレス |
| `LOG_LEVEL` | `INFO` | 標準出力ログレベル |
| `DEBUG_FILE_LOG` | `false` | 個人情報を含み得るファイルログの有効化 |
| `MODERATOR_CHANNEL_ID` | 空 | 任意のモデレーターログチャンネル |
| `DAILY_RATE_LIMIT` | `5` | 非Premium用の日次上限 |
| `PREMIUM_ROLE_NAME` | `premium` | 互換設定。現行個人運用では所有者判定を優先 |

SMTPユーザーとパスワードの両方が設定されている場合、STARTTLS後に認証する。音声思考の送信先は環境変数で固定せず、Discord上で認証済みとなったアドレスを使う。

## 5. アクセス制御

### 5.1 所有者限定

次の入力は `OWNER_USER_ID` と一致する利用者だけが実行できる。

- 全スラッシュコマンド
- 通常メッセージ
- 音声メッセージ
- リアクション処理

所有者以外のスラッシュコマンドには非公開メッセージで拒否を通知する。通常メッセージとリアクションは処理せずログへ記録する。

### 5.2 Premium判定

現行の `is_premium_user()` は `is_owner_user()` と同一である。このため唯一の所有者は常にPremium扱いとなり、日次使用回数制限を受けない。複数ユーザーへの課金提供は現行仕様に含まれない。

### 5.3 Discordサーバー範囲

`DISCORD_GUILD_ID` が設定されている場合、起動時にそのサーバーへスラッシュコマンドを同期し、過去に残ったグローバルコマンドを削除する。

## 6. 音声思考処理

### 6.1 入力判定

メッセージ添付のContent-Typeが `audio/*`、または拡張子が次のいずれかなら音声思考として処理する。

```text
.aac .flac .m4a .mp3 .mpga .oga .ogg .opus .wav
```

メッセージ内に複数添付がある場合、最初に一致した音声添付を対象とする。添付サイズが `VOICE_SOURCE_MAX_MB` を超える場合は保存せず拒否する。

### 6.2 新規・継続判定

- 返信先Discordメッセージが所有者の既存思考へ関連付けられている: 継続
- 返信先がない、または関連付けが見つからない: 新規

新規思考IDは `MS-YYYYMMDD-HHMMSS-XXXXXX`、発話IDは `UT-XXXXXXXXXXXX` 形式で生成する。同一思考の最大8件の文字起こしを古い順にAIへ渡す。

### 6.3 保存順序

1. 添付全体を読み取る
2. 原音声を原子書き込みする
3. `manifest.json` を保存する
4. SQLiteへ思考、発話、Discordメッセージの索引を追加する
5. Discordへ保存済み通知を返す
6. 原音声から文字起こしを生成し、`transcript_raw` を保存する
7. 二段階AI処理を行う
8. 派生物を種類別に保存する
9. 認証済みメールへ完全版を送信する
10. Discord通知を最終結果へ更新する

原音声をAI処理より先に保存するため、文字起こしや生成処理が失敗しても一次資料は残る。

### 6.4 二段階AI処理

#### 第1段階: 知的応答

- 既定モデル: `gpt-5.4`
- reasoning effort: `medium`
- 出力: 700〜1200字を目安にした自由形式の日本語本文
- 役割: 要約ではなく、重要な区別・機序・帰結・反証を加える共同研究者
- 禁止: 空疎な相槌、既成形式の機械適用、英語識別子への置換、儀礼的な質問
- 受入条件: 200文字以上
- 再試行: 最大2回。出力上限は5,000、次に7,000 completion tokens
- タイムアウト: 150秒/回

#### 第2段階: 構造化索引

- 既定モデル: `gpt-5.4-mini`
- 出力: strict JSON Schema
- 役割: 第1段階の本文を変更せず、後日検索・比較できるメタデータを抽出
- 再試行: 最大2回。最初はlow/3,200、次にmedium/5,000 completion tokens
- タイムアウト: 120秒/回

### 6.5 構造化出力

| フィールド | 型 | 内容 |
| --- | --- | --- |
| `faithful_rendering` | string | 現在の発話を読みやすくした忠実整形 |
| `transcription_corrections` | string[] | 明示的に補正した音声認識箇所 |
| `record_type` | enum | observation / hypothesis / problem / decision / question / mixed |
| `title` | string | 記録タイトル |
| `thesis` | string | 中心命題 |
| `distinctions` | string[] | 発見した重要な区別 |
| `causal_or_logical_model` | string[] | 因果・論理モデル |
| `derived_implications` | string[] | 導出される含意 |
| `counterpoints` | string[] | 反証、競合仮説、不足変数 |
| `codes.concepts` | string[] | 概念索引 |
| `codes.variables` | string[] | 変数索引 |
| `codes.relations` | string[] | 比較可能な関係 |
| `codes.tags` | string[] | 検索タグ |
| `connection_to_prior` | string | 過去の発話との接続 |
| `next_probe` | string | 判定に有効な追加観測。不要なら空文字 |

第1段階の本文は `intellectual_response` としてこの索引へ結合するが、構造化モデルに書き直させない。

### 6.6 Discord出力

Discordの2,000文字制限を考慮し、表示は1,990文字以下へ切り詰める。表示内容は次のとおり。

- 思考IDと新規・継続状態
- 原音声と生の文字起こしを別保存した旨
- タイトルと命題
- 音声認識補正
- 知的応答の先頭部分
- 区別、含意、再利用コード、必要な場合の次の観測
- メール送信状態
- 返信音声で継続できる案内

完全版はファイルおよびメールに保持されるため、Discord上の切り詰めは保存内容へ影響しない。

## 7. 永続化仕様

### 7.1 ディレクトリ

```text
STATE_DIR/
├── thoughts/
│   ├── thoughts.sqlite3
│   └── items/
│       └── MS-.../
│           └── utterances/
│               └── UT-.../
│                   ├── source.<元拡張子>
│                   ├── manifest.json
│                   ├── transcript_raw.vN.txt
│                   ├── faithful_rendering.vN.md
│                   ├── intellectual_response.vN.md
│                   ├── analysis_response.vN.json
│                   └── interpretation.vN.md
├── data/user_settings/<Discord user ID>.yaml
├── cache/email_history.json
├── temp_files/
└── logs/
```

ディレクトリ権限は0700、SQLiteと保存ファイルは0600を基本とする。ファイルは同一ディレクトリへ一時書き込み、`fsync` 後に `os.replace()` する。

### 7.2 SQLite

| テーブル | 役割 |
| --- | --- |
| `thoughts` | 思考ID、所有者、チャンネル、ルートメッセージ、作成・更新時刻 |
| `utterances` | 発話ID、思考ID、原音声パス、SHA-256、文字起こし、返信関係 |
| `artifacts` | 派生物の種別、版、パス、生成モデル、原音声SHA-256 |
| `message_links` | DiscordメッセージIDと思考IDの対応、新規・継続判定 |

SQLiteはforeign keyを有効化し、`PRAGMA synchronous = FULL` を使用する。Discordの同一メッセージを再処理した場合は既存発話を返し、重複保存を避ける。

### 7.3 派生物の版管理

派生物は発話ID・種別ごとに最大版を取得し、`vN` を1増やして新規ファイルへ保存する。既存版は上書きしない。

### 7.4 自動削除

14日より古い `temp_files/` の一時ファイルだけを削除対象とする。`thoughts/` の原音声・派生物・SQLiteは自動削除しない。

## 8. メール仕様

### 8.1 アドレス登録

1. `/register_email` が8文字の確認トークンを生成
2. 仮登録内容をユーザー設定YAMLへ保存
3. 入力アドレスへ認証メールを送信
4. `/confirm_email` がトークンを検証
5. `verified.email.<BOT_ID>` へ認証済みアドレスを保存

コマンド応答はephemeralとし、アドレスやトークンを他の利用者へ表示しない。

### 8.2 音声思考の自動送信

- 件名: `[秘書Bot] <タイトル> (<思考ID>)`
- 本文: タイトル、思考ID、完全版MarkdownをHTMLエスケープして表示
- 添付: `<思考ID>.md`
- 送信時期: 派生物の保存完了後、Discord最終通知前
- 送信履歴: `cache/email_history.json`

送信失敗は音声思考処理全体を失敗させない。Discordには「送信失敗（記録は保存済み）」と表示する。認証済みアドレスがなければ「送信先未登録」と表示する。

### 8.3 再送

`/resend_result` は直近履歴から件名、本文、保存済み添付パスを復元して送信する。添付ファイルが見つからない場合は、利用可能な本文だけを送信する。

## 9. その他の機能

### 9.1 `/insert`

実行後の次の所有者テキストを1回だけMarkdownへ整形し、`.md` をDiscordへ添付する。認証済みメールがある場合は同じ結果をメール送信する。待受状態はメモリ内に保存され、Bot再起動で失われる。

### 9.2 `/article`

テキスト、PDF、音声、動画を読み取り、PREP法またはPAS法のMarkdown記事を生成する。`include_tldr=true` の場合は要約も生成する。所有者はPremium扱いで最大50MB。生成ファイルをDiscordへ添付し、登録済みメールがあれば送信する。

### 9.3 `/tldr`

対応ファイルを読み取り、3〜5項目・200文字以内を目標に要約する。所有者は最大50MB。結果をDiscordへ添付し、登録済みメールがあれば送信する。

### 9.4 添付の文字起こし

所有者が音声・動画添付メッセージへ `🎤` または `🎙️` を付けると、文字起こし結果をテキストファイルとしてDiscordへ返す。この経路は音声思考アーカイブとは別機能である。

### 9.5 X投稿支援

所有者がBotの生成メッセージへ `❤️` を付けると、内容を最大140文字へ整形し、編集ボタンとX Intent URLを返す。APIによる自動投稿は行わない。

## 10. 対応ファイルと制限

| 分類 | 拡張子 | 処理 |
| --- | --- | --- |
| text | `.txt`, `.md` | テキストとして直接読込 |
| pdf | `.pdf` | pdfminer.sixで抽出 |
| audio | `.mp3`, `.wav`, `.m4a`, `.ogg` | OpenAI音声認識 |
| video | `.mp4`, `.webm` | FFmpegで音声抽出後に音声認識 |

`.exe`, `.bat`, `.cmd`, `.scr`, `.com`, `.pif` は明示的に拒否する。記事・要約の所有者上限は50MB、音声思考は既定100MBである。

## 11. 並行性・再試行・障害時動作

- 同一思考IDの音声処理は `asyncio.Lock` で直列化する。
- OpenAI音声認識とAI派生処理は、原音声保存後に実行する。
- 知的応答と索引化は、それぞれ内容検証を伴う最大2回の試行を行う。
- Discord通常メッセージは最大1,990文字へ制限する。
- Bot自身のメッセージは無視し、フィードバックループを防ぐ。
- 同じDiscord音声メッセージIDはSQLiteのunique制約により重複登録しない。
- メール障害は保存成功と分離する。
- 派生処理失敗時はDiscordへ原型保存済みであることを通知する。
- 原音声の保存自体に失敗した場合だけ、再送を依頼する。

## 12. Docker・VPS運用

### 12.1 コンテナ

- ベース: `python:3.11-slim`
- 追加OSパッケージ: `ca-certificates`, `ffmpeg`
- 実行ユーザー: UID/GID 10001の非root `bot`
- 停止シグナル: SIGTERM
- 再起動ポリシー: `unless-stopped`
- capabilities: 全削除
- `no-new-privileges`: 有効
- ログローテーション: 10MB × 3ファイル
- 外部公開ポート: なし

### 12.2 永続ボリューム

Composeの `bot-state` を `/var/lib/sewasees-bot` へマウントする。`docker compose down` では残るが、`docker compose down -v` は全保存データを削除するため通常運用では禁止する。

### 12.3 更新

```bash
git pull --ff-only
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 bot
```

## 13. 運用スクリプト

| スクリプト | 用途 |
| --- | --- |
| `ops/recover_thought.py <MS-ID>` | 保存済み文字起こしから派生物を再生成し、Discord表示を更新 |
| `ops/email_latest_thought.py` | 最新の完全版を本番メール経路で送信 |
| `ops/smoke_test_two_stage_pipeline.py` | 現行二段階AI経路の実API確認 |
| `ops/compare_thought_models.py` | 同一発話に対するモデル応答比較 |
| `ops/compare_structured_thought_models.py` | strict JSON条件下のモデル比較 |
| `ops/install-docker-ubuntu.sh` | Ubuntu 24.04へ公式Docker Engineを導入 |

実API・実メール・Discord更新を伴うスクリプトは、本番環境変数を必要とする。重複送信や既存Discordメッセージの更新に注意して手動実行する。

## 14. テスト仕様

通常テストは外部APIをフェイクに置き換え、次を検証する。

- 原音声の先行保存、SHA-256、manifest、ファイル権限
- 新規思考と返信による継続
- 派生物の版追加とSQLite索引
- 文字起こし・AI失敗後も原音声が残ること
- 現行JSON Schemaの検証
- 二段階AI処理のモデル分離、再試行、本文保持
- Discord要約の内容と長さ
- 完全版メールの本文・添付
- SMTP失敗が保存結果へ影響しないこと
- ファイル形式、レート制限、記事生成の既存回帰

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m py_compile tdd_bot.py voice_thoughts.py mind_store.py thought_pipeline.py mind_engine_v4.py
```

## 15. セキュリティ・プライバシー

- `.env` はGit対象外とし、権限0600で管理する。
- 原音声、文字起こし、メールアドレス、AI出力、ログは公開リポジトリへ含めない。
- 所有者IDとサーバーIDは本番 `.env` だけに置く。
- ファイル名の拡張子は英数字10文字以下へ正規化し、それ以外は `.bin` とする。
- 派生物種別は安全な識別子の正規表現で制限する。
- SMTP認証情報、Discordトークン、OpenAI APIキーをログへ出力しない。
- デバッグファイルログは発話やアドレスを含み得るため、通常は無効にする。

## 16. 既知の制約と今後の改善候補

- DockerボリュームだけではVPS障害や誤削除から保護できない。VPS外への暗号化バックアップが必要。
- 保存した複数思考を横断検索・統合する専用UIはまだない。
- 音声認識の正確さは入力音質とWhisperに依存する。
- `temp_files/` 以外の保持期間・利用者からの削除要求フローは未実装。
- SMTPはユーザー名・パスワードがある場合にSTARTTLSを使う構成であり、SMTPプロバイダー固有要件は個別設定が必要。
- Botは個人所有者向けであり、第三者へ公開する前に同意、保持期限、削除、監査、課金を再設計する必要がある。

## 17. 完成版の受入条件

- 所有者のDiscord音声メッセージをコマンドなしで受け付ける。
- 原音声をAI処理前に永続保存する。
- 新規思考と返信による継続を区別する。
- 文字起こし、知的応答、構造化索引、完全版Markdownを別々に保存する。
- Discordへ要点を返し、認証済みメールへ完全版を送る。
- AIまたはSMTP障害時も、保存済み原音声を失わない。
- 所有者以外からの利用を拒否する。
- Docker ComposeでVPS上に常時稼働できる。
- 自動テストが成功し、秘密情報がGit管理対象に入っていない。
