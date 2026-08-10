import csv
import os

from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = (
    os.getenv("SUPABASE_SECRET_KEY")
    or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    or os.getenv("SUPABASE_KEY")
)

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("SUPABASE_URL and SUPABASE_SECRET_KEY are required")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


def export_to_csv():
    print("Supabaseからデータを取得中...")
    response = supabase.table("artists").select("name").execute()

    artists = response.data
    if not artists:
        print("アーティストが見つかりませんでした。")
        return

    filename = "artists_to_update.csv"
    with open(filename, mode="w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["artist_name", "keywords"])

        for artist in artists:
            writer.writerow([artist["name"], ""])

    print(f"{filename} を作成しました。")
    print("2列目に検索キーワードを入力してからインポートしてください。")


if __name__ == "__main__":
    export_to_csv()
