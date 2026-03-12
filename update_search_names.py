import os
import google.generativeai as genai
from supabase import create_client

# 🔑 手動で設定
SUPABASE_URL = "https://eqmvlcsgenjidbqqshxr.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImVxbXZsY3NnZW5qaWRicXFzaHhyIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzI5NDM4OTQsImV4cCI6MjA4ODUxOTg5NH0.Exud8W0VErb0PxQ1perkYD_BjqUHSRA0In4MCFmEaCs"
GEMINI_API_KEY = "AIzaSyAl7g-RFu4X0Dr6D2-e3Ja2PMLqHsPYurE"

# 初期設定
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-1.5-flash')
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

def update_all_artists():
    # 1. 全アーティストを取得
    artists = supabase.table("artists").select("*").execute()
    
    for artist in artists.data:
        name = artist['name']
        print(f"🔄 {name} のキーワードを生成中...")
        
        try:
            # 👇 ここに追加しました！ AIへのリクエスト開始を知らせます
            print(f"   👉 Gemini APIにリクエストを送信しています...")
            
            prompt = f"アーティスト名「{name}」の読み仮名（ひらがな）、カタカナ、別名をコンマ区切りの1行で出力してください。説明不要。"
            response = model.generate_content(prompt)
            keywords = response.text.strip()
            
            # 👇 AIからの返答が来たらここが表示されます
            print(f"   ✨ AIから回答が届きました。Supabaseを更新します...")
            
            # 2. Supabaseを更新
            supabase.table("artists").update({"search_name": keywords}).eq("id", artist['id']).execute()
            print(f"✅ 完了: {keywords}")
            
        except Exception as e:
            print(f"❌ エラー ({name}): {e}")

if __name__ == "__main__":
    update_all_artists()