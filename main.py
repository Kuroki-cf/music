import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from supabase import create_client, Client
import google.generativeai as genai  # 👈 追加

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Renderの環境変数からAPIキーを読み込み
genai.configure(api_key=os.getenv("GEMINI_API_KEY")) # 👈 追加
model = genai.GenerativeModel('gemini-1.5-flash')    # 👈 追加

SUPABASE_URL = "https://eqmvlcsgenjidbqqshxr.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImVxbXZsY3NnZW5qaWRicXFzaHhyIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzI5NDM4OTQsImV4cCI6MjA4ODUxOTg5NH0.Exud8W0VErb0PxQ1perkYD_BjqUHSRA0In4MCFmEaCs"

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

@app.get("/")
def read_root():
    return {"message": "FastAPIとSupabaseが連携しました！"}

@app.get("/artists")
def get_artists(name: str = None):
    query = supabase.table("artists").select("*")
    
    if name:
        # 🔍 修正ポイント：名前(name)だけでなく、AIが作ったキーワード(search_name)も同時に探す！
        artist_res = supabase.table("artists").select("id").or_(
            f"name.ilike.%{name}%,search_name.ilike.%{name}%"
        ).execute()
        artist_ids = [a["id"] for a in artist_res.data]
        
        # 曲名からの検索（前回分）
        song_res = supabase.table("songs").select("artist_id").ilike("title", f"%{name}%").execute()
        song_artist_ids = [s["artist_id"] for s in song_res.data]
        
        total_ids = list(set(artist_ids + song_artist_ids))
        
        if total_ids:
            query = query.in_("id", total_ids)
        else:
            return []
    
    response = query.execute()
    return response.data

@app.post("/artists")
def create_artist(name: str):
    # 🤖 AIへの命令（プロンプト）をさらに短く、シンプルに。
    # 余計な言葉を一切出さないように指定します。
    prompt = f"{name} の読み仮名（ひらがな）、カタカナ、英語、略称をコンマ区切りで。説明不要。"
    
    try:
        # タイムアウトを防ぐために、短時間で答えを出すよう促す
        response = model.generate_content(prompt)
        # AIの回答から余計な改行や空白を徹底的に排除
        search_keywords = response.text.replace('\n', '').replace('\r', '').strip()
        
        # もしAIが何も返さなかった時のためのバックアップ
        if not search_keywords:
            search_keywords = name 
    except Exception as e:
        print(f"AI生成エラー: {e}")
        search_keywords = name # エラー時はとりあえず名前を入れておく

    # 保存
    response = supabase.table("artists").insert({
        "name": name, 
        "search_name": search_keywords
    }).execute()
    
    return response.data

# --- 以下、既存の個別取得や曲登録API（変更なし） ---

@app.get("/artists/{artist_id}")
def get_artist(artist_id: str):
    response = supabase.table("artists").select("*").eq("id", artist_id).execute()
    return response.data[0] if response.data else None

@app.get("/artists/{artist_id}/songs")
def get_songs(artist_id: str):
    response = supabase.table("songs").select("*").eq("artist_id", artist_id).execute()
    return response.data

@app.post("/artists/{artist_id}/songs")
def create_song(artist_id: str, title: str):
    response = supabase.table("songs").insert({
        "artist_id": artist_id, 
        "title": title
    }).execute()
    return response.data

@app.get("/search")
def search_keyword(q: str):
    artists = supabase.table("artists").select("*").ilike("name", f"%{q}%").execute()
    if len(artists.data) > 0:
        return {"found": True, "artist_id": artists.data[0]["id"], "match_type": "artist"}
    songs = supabase.table("songs").select("artist_id").ilike("title", f"%{q}%").execute()
    if len(songs.data) > 0:
        return {"found": True, "artist_id": songs.data[0]["artist_id"], "match_type": "song"}
    return {"found": False}