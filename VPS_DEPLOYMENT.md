# VPS運用ガイド（個人・所有者限定）

この構成は、Ubuntu/Debian系VPS上で `tdd_bot.py` をDocker Composeにより常時稼働させるためのものです。HTTPサーバーではないため、Bot用の受信ポートを公開する必要はありません。

## 前提

- 1 vCPU / 1GB RAM以上（音声・動画を扱うなら2GB以上を推奨）
- Docker EngineとDocker Compose v2
- Discord Botトークン
- OpenAI APIキー
- 自分のDiscordユーザーID
- Botを置くDiscordサーバーID

Discord Developer Portalでは、Botの `Message Content Intent` を有効にしてください。

## 1. VPSを準備する

Dockerは公式手順でEngineとComposeプラグインを導入し、起動しておきます。

```bash
sudo systemctl enable --now docker
docker --version
docker compose version
```

リポジトリは、例えば `/opt/sewasees-bot` に配置します。

```bash
sudo git clone https://github.com/kazunori-Ohashi/sewasees-bot.git /opt/sewasees-bot
sudo chown -R "$USER":"$USER" /opt/sewasees-bot
cd /opt/sewasees-bot
```

## 2. 環境変数を設定する

```bash
cp .env.example .env
chmod 600 .env
nano .env
```

最低限、次を実値へ変更します。

```dotenv
DISCORD_TOKEN=...
OPENAI_API_KEY=...
OWNER_USER_ID=123456789012345678
DISCORD_GUILD_ID=123456789012345678
STATE_DIR=/var/lib/sewasees-bot
BOT_ID=tdd_bot
LOG_LEVEL=INFO
DEBUG_FILE_LOG=false
```

`OWNER_USER_ID` 以外からのスラッシュコマンド、通常メッセージ、リアクションは拒否されます。`DISCORD_GUILD_ID` を設定すると、スラッシュコマンドはそのサーバーだけへ登録されます。

メール機能を使わない場合、SMTP関連のプレースホルダーは削除して構いません。

## 3. 起動する

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 bot
```

初回起動ログで以下を確認します。

- dependency checkが成功している
- Discordへ接続している
- 指定したサーバーへコマンドが同期されている
- コンテナが再起動を繰り返していない

VPSのファイアウォールはSSHだけを許可すれば十分です。Compose設定は外部ポートを公開しません。

## 4. データとログ

ユーザー設定、メール履歴、生成物、任意のデバッグログは `bot-state` Dockerボリュームへ保存されます。コンテナを作り直しても残ります。

通常ログは標準出力へ送り、Docker側で10MB×3ファイルにローテーションします。

```bash
docker compose logs -f bot
docker volume ls | grep bot-state
```

ファイルデバッグは個人情報を含み得るため、通常は `DEBUG_FILE_LOG=false` のままにしてください。

## 5. 更新する

```bash
cd /opt/sewasees-bot
git pull --ff-only
docker compose up -d --build
docker image prune -f
docker compose logs --tail=100 bot
```

## 6. バックアップ

次の例は永続データをカレントディレクトリへアーカイブします。

```bash
docker compose exec -T bot tar -C /var/lib/sewasees-bot -czf - . > "sewasees-backup-$(date +%Y%m%d).tar.gz"
```

`.env` はバックアップへ含まれません。秘密情報として別経路で安全に保管してください。

## 7. 停止・確認

```bash
docker compose stop
docker compose start
docker compose restart bot
docker compose down
```

`docker compose down` だけでは永続ボリュームは削除されません。`down -v` は保存データも削除するため、バックアップなしでは実行しないでください。
