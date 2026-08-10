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


def import_from_csv():
    filename = "artists_to_update.csv"
    print(f"{filename} のデータをSupabaseに反映します...")

    try:
        with open(filename, encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                name = row["artist_name"]
                keywords = row["keywords"]

                if not keywords:
                    continue

                res = (
                    supabase.table("artists")
                    .update({"search_name": keywords})
                    .eq("name", name)
                    .execute()
                )

                if res.data:
                    print(f"更新完了: {name} -> {keywords}")
                else:
                    print(f"スキップ: {name} (データベースに見つかりませんでした)")

    except FileNotFoundError:
        print(f"エラー: {filename} が見つかりません。")


if __name__ == "__main__":
    import_from_csv()
