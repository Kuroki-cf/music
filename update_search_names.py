import os

from dotenv import load_dotenv
from google import genai
from supabase import create_client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = (
    os.getenv("SUPABASE_SECRET_KEY")
    or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    or os.getenv("SUPABASE_KEY")
)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")

if not SUPABASE_URL or not SUPABASE_KEY or not GEMINI_API_KEY:
    raise RuntimeError(
        "SUPABASE_URL, SUPABASE_SECRET_KEY, and GEMINI_API_KEY are required"
    )

client = genai.Client(api_key=GEMINI_API_KEY)
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


def update_all_artists():
    artists = supabase.table("artists").select("*").execute()

    for artist in artists.data:
        name = artist["name"]
        print(f"{name} のキーワードを生成中...")

        try:
            prompt = (
                f"アーティスト名「{name}」の読み仮名（ひらがな）、カタカナ、"
                "別名をコンマ区切りの1行で出力してください。説明不要。"
            )
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
            )
            keywords = response.text.strip()

            supabase.table("artists").update({"search_name": keywords}).eq(
                "id", artist["id"]
            ).execute()
            print(f"完了: {keywords}")

        except Exception as exc:
            print(f"エラー ({name}): {exc}")


if __name__ == "__main__":
    update_all_artists()
