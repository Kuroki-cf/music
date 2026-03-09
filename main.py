from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from supabase import create_client, Client

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    # localhost だけでなく、全てのURL（"*"）からのアクセスを許可するように変更すると確実です
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 👇 ここにご自身のSupabaseのURLとAPIキーを貼り付けます
SUPABASE_URL = "https://eqmvlcsgenjidbqqshxr.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImVxbXZsY3NnZW5qaWRicXFzaHhyIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzI5NDM4OTQsImV4cCI6MjA4ODUxOTg5NH0.Exud8W0VErb0PxQ1perkYD_BjqUHSRA0In4MCFmEaCs"

# Supabaseに接続するための「クライアント」を作成
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

@app.get("/")
def read_root():
    return {"message": "FastAPIとSupabaseが連携しました！"}

# データベースからアーティスト一覧を取得するAPI
# 🔍 修正：アーティスト名と曲名の両方から検索できるように強化！
@app.get("/artists")
def get_artists(name: str = None):
    # 基本となるクエリ（全件取得の準備）
    query = supabase.table("artists").select("*")
    
    if name:
        # 1. アーティスト名にキーワードが含まれるかチェック
        artist_res = supabase.table("artists").select("id").ilike("name", f"%{name}%").execute()
        artist_ids = [a["id"] for a in artist_res.data]
        
        # 2. 曲名にキーワードが含まれるかチェック
        # songsテーブルから、入力された名前に一致する曲を持つアーティストIDを拾ってくる
        song_res = supabase.table("songs").select("artist_id").ilike("title", f"%{name}%").execute()
        song_artist_ids = [s["artist_id"] for s in song_res.data]
        
        # 3. 両方の結果を合体させて、重複を取り除く
        total_ids = list(set(artist_ids + song_artist_ids))
        
        # 4. 該当するアーティストがいれば、そのIDで絞り込む
        if total_ids:
            query = query.in_("id", total_ids)
        else:
            # 1件もヒットしない場合は、空のリストを返すようにわざと存在しない条件を入れる
            return []
    
    response = query.execute()
    return response.data

# データベースに新しいアーティストを登録するAPI
@app.post("/artists")
def create_artist(name: str):
    # Supabaseの「artists」テーブルに名前を挿入（インサート）
    response = supabase.table("artists").insert({"name": name}).execute()
    return response.data

# --- （既存のコードの下にここから追加） ---

# ① 特定のアーティストの情報を1件だけ取得するAPI
@app.get("/artists/{artist_id}")
def get_artist(artist_id: str):
    # idが一致するアーティストを探す (.eq はイコールという意味です)
    response = supabase.table("artists").select("*").eq("id", artist_id).execute()
    # データがあれば最初の1件を、なければ空を返します
    return response.data[0] if response.data else None

# ② 特定のアーティストの楽曲一覧を取得するAPI
@app.get("/artists/{artist_id}/songs")
def get_songs(artist_id: str):
    # artist_idが一致する楽曲だけを探して取得
    response = supabase.table("songs").select("*").eq("artist_id", artist_id).execute()
    return response.data

# ③ 特定のアーティストに新しい楽曲を登録するAPI
@app.post("/artists/{artist_id}/songs")
def create_song(artist_id: str, title: str):
    # 楽曲テーブル(songs)に、誰の曲か(artist_id)と曲名(title)をセットで保存
    response = supabase.table("songs").insert({
        "artist_id": artist_id, 
        "title": title
    }).execute()
    return response.data

# --- （既存のコードの下にここから追加） ---

# ④ キーワードでアーティストや楽曲を検索するAPI
@app.get("/search")
def search_keyword(q: str):
    # 1. まず「アーティスト名」にキーワードが含まれているか（部分一致）を探す
    # ilike というのは、大文字小文字を区別せずに「〜を含む」を探す魔法の言葉です
    artists = supabase.table("artists").select("*").ilike("name", f"%{q}%").execute()
    
    # もしアーティストが見つかったら、そのアーティストのIDを返す
    if len(artists.data) > 0:
        return {"found": True, "artist_id": artists.data[0]["id"], "match_type": "artist"}

    # 2. アーティスト名で見つからなかった場合、「楽曲名」を探す
    songs = supabase.table("songs").select("artist_id").ilike("title", f"%{q}%").execute()
    
    # もし楽曲が見つかったら、その曲を歌っているアーティストのIDを返す
    if len(songs.data) > 0:
        return {"found": True, "artist_id": songs.data[0]["artist_id"], "match_type": "song"}

    # 3. どちらも該当しなかった場合は「見つかりませんでした(found: False)」と返す
    return {"found": False}