import csv
from supabase import create_client

# 🔑 設定（ご自身のものに書き換えてください）
SUPABASE_URL = "https://eqmvlcsgenjidbqqshxr.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImVxbXZsY3NnZW5qaWRicXFzaHhyIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzI5NDM4OTQsImV4cCI6MjA4ODUxOTg5NH0.Exud8W0VErb0PxQ1perkYD_BjqUHSRA0In4MCFmEaCs"

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

def export_to_csv():
    # 1. search_name が空（名前と同じかEMPTY）のアーティストを取得
    # もしくは単純に全件取得して手元で整理でもOKです
    print("🔄 Supabaseからデータを取得中...")
    response = supabase.table("artists").select("name").execute()
    
    artists = response.data
    if not artists:
        print("⚠️ アーティストが見つかりませんでした。")
        return

    # 2. CSVファイルに書き出し
    filename = "artists_to_update.csv"
    with open(filename, mode='w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["artist_name", "keywords"]) # ヘッダー
        
        for artist in artists:
            # ひとまず「アーティスト名」だけを1列目に書き出し、2列目は空にする
            writer.writerow([artist['name'], ""])
            
    print(f"✅ {filename} を作成しました！")
    print("このファイルをExcelやスプレッドシートで開き、2列目にキーワードを入力してください。")

if __name__ == "__main__":
    export_to_csv()