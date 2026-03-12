import csv
from supabase import create_client

# 🔑 設定
SUPABASE_URL = "https://eqmvlcsgenjidbqqshxr.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImVxbXZsY3NnZW5qaWRicXFzaHhyIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzI5NDM4OTQsImV4cCI6MjA4ODUxOTg5NH0.Exud8W0VErb0PxQ1perkYD_BjqUHSRA0In4MCFmEaCs"

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

def import_from_csv():
    filename = "artists_to_update.csv"
    print(f"🚀 {filename} のデータをSupabaseに反映します...")

    try:
        with open(filename, mode='r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                name = row['artist_name']
                keywords = row['keywords']
                
                if not keywords:
                    continue

                # 名前が一致するアーティストの search_name を更新
                res = supabase.table("artists").update({"search_name": keywords}).eq("name", name).execute()
                
                if res.data:
                    print(f"✅ 更新完了: {name} -> {keywords}")
                else:
                    print(f"⚠️ スキップ: {name} (データベースに見つかりませんでした)")
                    
    except FileNotFoundError:
        print(f"❌ エラー: {filename} が見つかりません。")

if __name__ == "__main__":
    import_from_csv()