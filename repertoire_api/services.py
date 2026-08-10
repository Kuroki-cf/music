import logging
import re
from typing import Any

from google import genai

logger = logging.getLogger(__name__)
SEARCH_CONTROL_CHARACTERS = re.compile(r"[\x00-\x1f\x7f]+")


def clean_optional_text(value: str | None) -> str | None:
    cleaned = (value or "").strip()
    return cleaned or None


def normalize_search_term(value: str | None) -> str:
    cleaned = SEARCH_CONTROL_CHARACTERS.sub(" ", value or "")
    cleaned = cleaned.replace("%", " ").replace("_", " ")
    return " ".join(cleaned.split())


class KeywordGenerator:
    def __init__(self, api_key: str | None, model: str) -> None:
        self._client: Any | None = None
        self._model = model
        if api_key:
            self._client = genai.Client(api_key=api_key)

    def generate(self, artist_name: str) -> str:
        if not self._client:
            return artist_name

        prompt = (
            f"アーティスト名「{artist_name}」の読み仮名（ひらがな）、"
            "カタカナ、英語表記、略称をコンマ区切りの1行で出力してください。"
            "説明は不要です。"
        )
        try:
            response = self._client.models.generate_content(
                model=self._model,
                contents=prompt,
            )
            keywords = (response.text or "").replace("\n", " ").strip()
            return keywords or artist_name
        except Exception:
            logger.exception("AI keyword generation failed")
            return artist_name
