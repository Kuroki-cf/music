# Repertoire Live API

Repertoire Live の FastAPI バックエンドです。公開カタログとリクエスト受付、認証済み配信者向けのカタログ・キュー管理を提供します。

## 構成

- `main.py`: デプロイ用エントリーポイント
- `repertoire_api/config.py`: 環境設定
- `repertoire_api/models.py`: API入力モデル
- `repertoire_api/security.py`: Supabaseセッションと管理者権限の検証
- `repertoire_api/services.py`: 検索正規化と検索キーワード生成
- `repertoire_api/app.py`: ルートとDBユースケース
- `supabase_schema.sql`: テーブル、索引、RLS、原子的投票関数
- `tests/`: 認証境界のAPIテスト

## セットアップ

Python 3.11 を使用します。

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
```

Supabase SQL Editor で `supabase_schema.sql` を適用してから起動します。既存DBに重複アーティスト名・曲名がある場合、ユニーク索引の作成は安全のため失敗します。重複を確認して統合してから再適用してください。

```bash
uvicorn main:app --reload
ruff check .
python -m unittest discover -v
```

## 必須のセキュリティ設定

- `SUPABASE_SECRET_KEY` はAPIサーバーだけに設定し、ブラウザへ公開しない。
- Legacy API keys を使う既存プロジェクトでは `SUPABASE_SERVICE_ROLE_KEY` も利用できるが、Supabase側でLegacy keysが無効化されている場合は `Project Settings > API Keys` の `Secret key` を使う。
- `ADMIN_USER_IDS`、`ADMIN_EMAILS`、または Supabase ユーザーの `app_metadata.role`（`admin` / `streamer`）で管理者を指定する。
- `ALLOW_ORIGINS` は本番Webの正確なオリジンに限定する。
- 以前コミットやログに露出したキーがある場合は、コードから消すだけでなくSupabase/Gemini側でローテーションする。

管理操作はブラウザのログイン表示だけに依存せず、API側でもBearerトークンと管理者権限を検証します。公開クライアントはカタログ閲覧・リクエスト作成・投票のみ利用できます。
