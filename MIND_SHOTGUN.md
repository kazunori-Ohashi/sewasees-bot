# 音声思考モード

このモードの目的は口述筆記ではなく、本人の発話に現れた思考の原型を失わずに保存し、AIで構造化・増幅することです。

## 操作

1. 所有者がDiscordへ音声メッセージを送る
2. Botが原音声を保存し、`MS-...`形式の思考IDを返す
3. Botがgpt-5.4で知的応答本文を生成し、gpt-5.4-miniが命題・概念・変数・関係・タグを索引化する
4. 完全版Markdownを登録済みメールへ自動送信する
5. Botの返答へ音声で返信すると、同じ思考IDへ続きを追加する
6. 返信せず新しく音声を送ると、新しい思考として保存する

## 保存原則

- 原音声が一次資料であり、文字起こしは派生物である
- 原音声を再圧縮、上書き、自動削除しない
- 逐語記録、忠実整形、AI解釈、AI発展を別ファイルにする
- 派生物を再生成した場合は既存ファイルを置換せず、版を追加する
- DiscordメッセージIDと思考IDの対応だけをSQLiteで索引化する
- AI処理に失敗しても、先に保存した原音声は維持する

## VPS上の配置

Docker Composeでは、すべてのデータが永続ボリューム内の次の場所へ保存されます。

```text
/var/lib/sewasees-bot/thoughts/
├── thoughts.sqlite3
└── items/
    └── MS-.../
        └── utterances/
            └── UT-.../
                ├── source.ogg
                ├── manifest.json
                ├── transcript_raw.v1.txt
                ├── faithful_rendering.v1.md
                ├── intellectual_response.v1.md
                ├── analysis_response.v1.json
                └── interpretation.v1.md
```

`cleanup_old_files()`が削除するのはメール再送用の一時ファイル領域だけです。`thoughts/`は対象外です。

## バックアップ

DockerボリュームはVPS障害までは防げません。「原型を失わない」を完成させるには、`thoughts/`を暗号化してVPS外へ定期バックアップする必要があります。外部保存先の認証情報が必要になるため、保存先を決めてから別途設定します。
