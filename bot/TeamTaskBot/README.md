# TeamTaskBot

Discordのチーム用タスク管理Bot。日本時間の毎日08:00と21:00に、設定した報告チャンネルへ自動投稿します。

## コマンド

- `/task_add title [assignee] [due_date]` タスク追加（担当者・期限は省略可）
- `/task_list [status]` タスク一覧
- `/task_start task_id` 進行中にする
- `/task_done task_id` 完了にする
- `/task_assign task_id member` 担当者を設定
- `/task_edit task_id title` タスク名を変更
- `/task_delete task_id` タスク削除

## かんたん起動（Windows）

1. `setup.bat` をダブルクリック（初回のみ。トークンとチャンネルIDを聞かれます）
2. `start.bat` をダブルクリックでBot起動

## Windowsでのテスト（手動）

1. Python 3.11以上をインストール
2. このフォルダでターミナルを開く
3. `py -m venv .venv`
4. `.venv\Scripts\activate`
5. `pip install -r requirements.txt`
6. `.env.example` を `.env` にコピーし、Botトークンと報告チャンネルIDを設定
7. `py bot.py`

## Discord側の設定

1. https://discord.com/developers/applications でアプリを作成
2. Botを追加し、Bot Tokenを発行（トークンは絶対に他人へ共有しない）
3. Privileged Gateway Intents で **Server Members Intent** を有効化
4. OAuth2 URL Generatorで `bot` と `applications.commands` を選択
5. Bot権限は `View Channels`, `Send Messages`, `Read Message History` を付与して招待
6. 開発者モードを有効にし、報告先チャンネルを右クリックしてIDをコピー

## 定期報告

- 朝8:00：未完了タスク、期限超過、未割り当てメンバー
- 夜21:00：当日完了、未完了、期限超過、未割り当てメンバー
- 報告済み記録をSQLiteに保存し、二重投稿を防止

## 注意

- `tasks.db` は永続ストレージに置き、定期的にバックアップしてください。
- 無料クラウド枠の条件は変わるため、デプロイ前に最新条件を確認してください。
