import os
from dataclasses import dataclass

from dotenv import load_dotenv

LOCAL_ORIGINS = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
)


def _csv_values(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(item.strip() for item in value.split(",") if item.strip())


def _supabase_server_key() -> str:
    return (
        os.getenv("SUPABASE_SECRET_KEY")
        or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        or os.getenv("SUPABASE_KEY")
        or ""
    ).strip()


def _enabled(value: str | None) -> bool:
    return (value or "").strip().casefold() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    supabase_url: str
    supabase_key: str
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.6-flash"
    allowed_origins: tuple[str, ...] = LOCAL_ORIGINS
    admin_user_ids: frozenset[str] = frozenset()
    admin_emails: frozenset[str] = frozenset()

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        supabase_url = os.getenv("SUPABASE_URL", "").strip()
        supabase_key = _supabase_server_key()

        missing = [
            name
            for name, value in (
                ("SUPABASE_URL", supabase_url),
                ("SUPABASE_SECRET_KEY or SUPABASE_SERVICE_ROLE_KEY", supabase_key),
            )
            if not value
        ]
        if missing:
            raise RuntimeError(f"Missing required settings: {', '.join(missing)}")
        if supabase_key.startswith("sb_publishable_"):
            raise RuntimeError(
                "SUPABASE_SECRET_KEY must be a Supabase secret key, "
                "not a publishable key"
            )

        configured_origins = _csv_values(os.getenv("ALLOW_ORIGINS"))
        gemini_api_key = os.getenv("GEMINI_API_KEY") or None
        return cls(
            supabase_url=supabase_url,
            supabase_key=supabase_key,
            gemini_api_key=gemini_api_key
            if _enabled(os.getenv("ENABLE_AI_KEYWORDS"))
            else None,
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.6-flash").strip(),
            allowed_origins=configured_origins or LOCAL_ORIGINS,
            admin_user_ids=frozenset(_csv_values(os.getenv("ADMIN_USER_IDS"))),
            admin_emails=frozenset(
                email.casefold() for email in _csv_values(os.getenv("ADMIN_EMAILS"))
            ),
        )
