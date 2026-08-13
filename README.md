# 秘書Bot（sewasees-bot）

Discordへ送った音声メッセージを一次資料として保存し、文字起こし、知的応答、検索・再利用用の構造化情報へ展開する、個人用の思考記録Botです。

単なる口述筆記ではなく、眠い時や酔った時などに生まれた未完成な連想を失わず、AIを共同研究者として使って後から育てられる記録にすることを目的としています。

> 現在のBotは `OWNER_USER_ID` に設定した所有者だけが利用できます。GitHubリポジトリの公開範囲と、Discord Botの利用範囲は別です。

## 現在できること

### 音声から思考を記録する

1. Discordアプリで音声メッセージを送る
2. Botが原音声を改変せず保存する
3. Whisperで生の文字起こしを作る
4. `gpt-5.4` が発話を材料に知的応答を作る
5. `gpt-5.4-mini` が命題・区別・因果関係・タグなどを索引化する
6. Discordへ短い結果を返し、完全版Markdownを登録済みメールへ送る

Botの返答へ音声で返信すると、同じ思考IDへ続きを追加します。返信せずに音声を送ると、新しい思考になります。

Botが取得するのはDiscordへ投稿された音声ファイルです。ボイスチャンネルや周囲の会話を常時録音する機能はありません。

### 原型を失わない

- 原音声をAI派生物より先に保存
- 原音声を再圧縮、上書き、自動削除しない
- 生の文字起こし、文脈補正済み原型、知的応答、構造化JSON、完全版Markdownを分離
- 派生物を再生成した場合は、既存ファイルを消さず新しい版として追加
- OpenAI処理やメール送信に失敗しても、保存済みの原音声を維持
- 音声ファイルのSHA-256を記録し、原本との対応を追跡

## Discordでの使い方

### 音声思考モード

スラッシュコマンドは不要です。Discordのメッセージ入力欄から、そのまま音声メッセージを投稿してください。

- 新規投稿: 新しい `MS-...` 思考IDを作成
- Botの結果への返信: 同じ思考IDへ続きを追加
- Discordの表示: 結果の要約とメール送信状態
- メール: 完全版Markdownを本文と `.md` 添付で自動送信

### スラッシュコマンド

| コマンド | 用途 |
| --- | --- |
| `/help` | Botの使い方を表示 |
| `/insert` | 次に送るテキストをMarkdownへ整形 |
| `/article` | テキスト、PDF、音声、動画からMarkdown記事を生成 |
| `/tldr` | 添付ファイルを短く要約 |
| `/usage` | 当日の使用回数を表示 |
| `/register_email` | 送信先メールアドレスを仮登録し、認証メールを送信 |
| `/confirm_email` | メールで届いたトークンを使って登録を確定 |
| `/resend_result` | 直近のメール送信結果を再送 |
| `/rate_stats` | レート制限統計を表示 |

所有者は常にPremium扱いとなるため、日次回数制限の対象外です。

### リアクション

- `🎤` / `🎙️`: 添付された音声・動画を文字起こし
- `❤️`: Botの生成結果から140文字以内のX投稿プレビューを作成

X関連機能は投稿文とIntent URLを作る支援機能です。BotがXへ自動投稿するわけではありません。

## メールを有効にする

`.env` にSMTP接続情報を設定したうえで、Discordから次の順に実行します。

1. `/register_email email:送信先アドレス`
2. 届いた認証メールからトークンを取得
3. `/confirm_email token:認証トークン`

以後、音声思考の処理が完了するたびに完全版が自動送信されます。SMTP送信に失敗しても、思考記録そのものは成功扱いです。

## 必要環境

- Discord Botアプリケーション
- OpenAI APIキー
- Python 3.11以上
- FFmpeg
- VPS運用ではDocker EngineとDocker Compose v2を推奨

Redisや外部データベースは必須ではありません。索引にはSQLite、設定や履歴にはローカルJSON/YAMLを使用します。

## セットアップ

### 1. Discord側

[Discord Developer Portal](https://discord.com/developers/applications) でBotを作成し、`Message Content Intent` を有効にします。Botには少なくとも次の権限が必要です。

- View Channels
- Send Messages
- Read Message History
- Attach Files
- Add Reactions
- Use Application Commands

### 2. 環境変数

```bash
cp .env.example .env
chmod 600 .env
```

最低限、次を設定します。

```dotenv
DISCORD_TOKEN=...
OPENAI_API_KEY=...
OWNER_USER_ID=...
DISCORD_GUILD_ID=...

OPENAI_MODEL=gpt-5.4-mini
THOUGHT_REASONING_MODEL=gpt-5.4
THOUGHT_CODING_MODEL=gpt-5.4-mini
OPENAI_TRANSCRIPTION_MODEL=whisper-1
VOICE_SOURCE_MAX_MB=100
```

メールを使う場合は次も設定します。

```dotenv
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USER=...
SMTP_PASS=...
EMAIL_SENDER=bot@example.com
```

実値を記載した `.env` はGitへ追加しないでください。

### 3. Docker Composeで起動

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 bot
```

Compose構成は外部ポートを公開しません。BotはDiscord Gatewayへ外向きに接続します。

### 4. Pythonで直接起動

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python tdd_bot.py
```

FFmpegは別途OSへインストールしてください。

## 保存データ

Docker運用では名前付きボリューム `bot-state` が `/var/lib/sewasees-bot` にマウントされます。

```text
/var/lib/sewasees-bot/
├── thoughts/
│   ├── thoughts.sqlite3
│   └── items/MS-.../utterances/UT-.../
│       ├── source.ogg
│       ├── manifest.json
│       ├── transcript_raw.v1.txt
│       ├── faithful_rendering.v1.md
│       ├── intellectual_response.v1.md
│       ├── analysis_response.v1.json
│       └── interpretation.v1.md
├── data/user_settings/
├── cache/
├── temp_files/
└── logs/
```

`temp_files/` の古い一時ファイルは削除対象ですが、`thoughts/` は自動削除されません。VPS障害に備えるには、DockerボリュームをVPS外へ定期バックアップしてください。

## 対応ファイル

| 種別 | 拡張子 |
| --- | --- |
| テキスト | `.txt`, `.md` |
| PDF | `.pdf` |
| 音声 | `.mp3`, `.wav`, `.m4a`, `.ogg` |
| 動画 | `.mp4`, `.webm` |

音声思考モードではDiscord音声メッセージのほか、`.aac`, `.flac`, `.mpga`, `.oga`, `.opus` も音声入力として認識します。所有者の `/article` と `/tldr` は最大50MB、音声思考の原音声は `VOICE_SOURCE_MAX_MB` で設定したサイズが上限です。

## テスト

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m py_compile tdd_bot.py voice_thoughts.py mind_store.py thought_pipeline.py mind_engine_v4.py
```

通常のテストはDiscordやOpenAIへ実接続せず、フェイクを使って保存・継続・失敗時保護・二段階生成・メール送信を検証します。`ops/smoke_test_*.py` はAPIを実際に使うため、必要な場合だけ実行してください。

## ドキュメント

- [プログラム仕様書](PROGRAM_SPECIFICATION.md)
- [音声思考モード設計](MIND_SHOTGUN.md)
- [VPS運用ガイド](VPS_DEPLOYMENT.md)
- [プロンプト調整ガイド](PROMPT_TUNING_GUIDE.md)

## セキュリティと運用上の注意

- `OWNER_USER_ID` 以外のコマンド、通常メッセージ、リアクションは拒否します。
- `DISCORD_GUILD_ID` を設定すると、スラッシュコマンドを指定サーバーだけへ登録します。
- コンテナは非rootユーザーで動作し、Linux capabilitiesをすべて削除します。
- `.env`、原音声、文字起こし、メールアドレス、生成結果はGitへ追加しません。
- このリポジトリには個人用Botのコードが含まれます。別の利用者へ提供する場合は、保存期間、同意、削除、アクセス制御を改めて設計してください。

## 現在の位置づけ

この版を、個人利用向けの最初の完成版とします。今後の主な改善候補は、プロンプトの継続調整、VPS外バックアップ、記録を横断して検索・統合する閲覧UIです。
