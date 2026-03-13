import os
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from supabase import create_client, Client
import google.generativeai as genai

# 1. .envファイルを読み込む (ローカル用)
# Render等の本番環境では、ダッシュボードの設定値が優先されます
load_dotenv()

# 2. 環境変数から設定を取得
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# 3. 各種サービスの初期化
# 直接URLやKeyを書かずに、変数（os.getenvで取得したもの）を使います
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-1.5-flash')

app = FastAPI()

# 4. CORSの設定
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"message": "FastAPIとSupabaseが連携しました！"}

@app.get("/artists")
def get_artists(name: str = None, sort_order: str = "asc"):
    # クエリの基本形を作成
    query = supabase.table("artists").select("*")
    
    # 1. 検索機能 (既存のロジック)
    if name:
        artist_res = supabase.table("artists").select("id").or_(
            f"name.ilike.%{name}%,search_name.ilike.%{name}%"
        ).execute()
        artist_ids = [a["id"] for a in artist_res.data]
        
        song_res = supabase.table("songs").select("artist_id").ilike("title", f"%{name}%").execute()
        song_artist_ids = [s["artist_id"] for s in song_res.data]
        
        total_ids = list(set(artist_ids + song_artist_ids))
        
        if total_ids:
            query = query.in_("id", total_ids)
        else:
            return []
    
    # 2. 並べ替え機能 (追加)
    # search_name（ひらがな/カタカナ等）を基準にソートすると五十音順が綺麗になります
    # ascending=True なら A→Z (昇順), False なら Z→A (降順)
    is_asc = True if sort_order == "asc" else False
    query = query.order("search_name", ascending=is_asc)
    
    response = query.execute()
    return response.data

@app.post("/artists")
def create_artist(name: str):
    prompt = f"{name} の読み仮名（ひらがな）、カタカナ、英語、略称をコンマ区切りで。説明不要。"
    
    try:
        response = model.generate_content(prompt)
        search_keywords = response.text.replace('\n', '').replace('\r', '').strip()
        
        if not search_keywords:
            search_keywords = name 
    except Exception as e:
        print(f"AI生成エラー: {e}")
        search_keywords = name

    response = supabase.table("artists").insert({
        "name": name, 
        "search_name": search_keywords
    }).execute()
    
    return response.data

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