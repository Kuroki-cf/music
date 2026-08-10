import logging
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from supabase import Client, create_client

from .config import Settings
from .models import (
    AdminIdentity,
    ArtistCreate,
    SongCreate,
    SongRequestCreate,
    SongRequestStatus,
    SongRequestStatusUpdate,
)
from .security import require_admin
from .services import KeywordGenerator, clean_optional_text, normalize_search_term

logger = logging.getLogger(__name__)
public_router = APIRouter()
admin_router = APIRouter()


def database_error(exc: Exception) -> HTTPException:
    logger.exception("Database operation failed", exc_info=exc)
    return HTTPException(status_code=502, detail="Database operation failed")


def get_database(request: Request) -> Any:
    return request.app.state.database


def get_keyword_generator(request: Request) -> KeywordGenerator:
    return request.app.state.keyword_generator


Database = Annotated[Any, Depends(get_database)]
Keywords = Annotated[KeywordGenerator, Depends(get_keyword_generator)]
Admin = Annotated[AdminIdentity, Depends(require_admin)]


def _artist_ids_for_search(database: Any, keyword: str) -> list[str]:
    pattern = f"%{keyword}%"
    artist_ids: set[str] = set()
    for column in ("name", "search_name"):
        response = (
            database.table("artists")
            .select("id")
            .ilike(column, pattern)
            .limit(500)
            .execute()
        )
        artist_ids.update(str(artist["id"]) for artist in response.data)

    songs = (
        database.table("songs")
        .select("artist_id")
        .ilike("title", pattern)
        .limit(500)
        .execute()
    )
    artist_ids.update(str(song["artist_id"]) for song in songs.data)
    return list(artist_ids)


def _fetch_artists(
    database: Any,
    name: str | None,
    sort_order: Literal["asc", "desc"],
    limit: int,
) -> list[dict[str, Any]]:
    query = database.table("artists").select("*")
    keyword = normalize_search_term(name)
    if keyword:
        artist_ids = _artist_ids_for_search(database, keyword)
        if not artist_ids:
            return []
        query = query.in_("id", artist_ids)

    response = (
        query.order("search_name", desc=sort_order == "desc").limit(limit).execute()
    )
    return response.data


@public_router.get("/")
def read_root() -> dict[str, str]:
    return {"message": "Repertoire Live API is running"}


@public_router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@public_router.get("/artists")
def get_artists(
    database: Database,
    name: str | None = Query(default=None, max_length=120),
    sort_order: Literal["asc", "desc"] = "asc",
    limit: int = Query(default=200, ge=1, le=500),
) -> list[dict[str, Any]]:
    try:
        return _fetch_artists(database, name, sort_order, limit)
    except Exception as exc:
        raise database_error(exc) from exc


@admin_router.post("/artists", status_code=status.HTTP_201_CREATED)
def create_artist(
    payload: ArtistCreate,
    database: Database,
    keywords: Keywords,
    _admin: Admin,
) -> list[dict[str, Any]]:
    try:
        existing = (
            database.table("artists")
            .select("id")
            .ilike("name", payload.name)
            .limit(1)
            .execute()
        )
        if existing.data:
            raise HTTPException(status_code=409, detail="Artist already exists")

        response = (
            database.table("artists")
            .insert(
                {
                    "name": payload.name,
                    "search_name": keywords.generate(payload.name),
                }
            )
            .execute()
        )
        return response.data
    except HTTPException:
        raise
    except Exception as exc:
        raise database_error(exc) from exc


@public_router.get("/artists/{artist_id}")
def get_artist(artist_id: UUID, database: Database) -> dict[str, Any]:
    try:
        response = (
            database.table("artists")
            .select("*")
            .eq("id", str(artist_id))
            .limit(1)
            .execute()
        )
    except Exception as exc:
        raise database_error(exc) from exc

    if not response.data:
        raise HTTPException(status_code=404, detail="Artist not found")
    return response.data[0]


@public_router.get("/artists/{artist_id}/songs")
def get_songs(artist_id: UUID, database: Database) -> list[dict[str, Any]]:
    try:
        response = (
            database.table("songs")
            .select("*")
            .eq("artist_id", str(artist_id))
            .order("title")
            .execute()
        )
        return response.data
    except Exception as exc:
        raise database_error(exc) from exc


@admin_router.post(
    "/artists/{artist_id}/songs",
    status_code=status.HTTP_201_CREATED,
)
def create_song(
    artist_id: UUID,
    payload: SongCreate,
    database: Database,
    _admin: Admin,
) -> list[dict[str, Any]]:
    artist_key = str(artist_id)
    try:
        artist = (
            database.table("artists")
            .select("id")
            .eq("id", artist_key)
            .limit(1)
            .execute()
        )
        if not artist.data:
            raise HTTPException(status_code=404, detail="Artist not found")

        existing = (
            database.table("songs")
            .select("id")
            .eq("artist_id", artist_key)
            .ilike("title", payload.title)
            .limit(1)
            .execute()
        )
        if existing.data:
            raise HTTPException(status_code=409, detail="Song already exists")

        response = (
            database.table("songs")
            .insert({"artist_id": artist_key, "title": payload.title})
            .execute()
        )
        return response.data
    except HTTPException:
        raise
    except Exception as exc:
        raise database_error(exc) from exc


@public_router.get("/catalog")
def get_catalog(
    database: Database,
    q: str | None = Query(default=None, max_length=120),
) -> dict[str, Any]:
    try:
        artists = _fetch_artists(database, q, "asc", 500)
        if not artists:
            return {
                "artists": [],
                "songs": [],
                "stats": {"artist_count": 0, "song_count": 0},
            }

        artist_ids = [str(artist["id"]) for artist in artists]
        songs = (
            database.table("songs")
            .select("*")
            .in_("artist_id", artist_ids)
            .order("title")
            .execute()
            .data
        )
    except Exception as exc:
        raise database_error(exc) from exc

    songs_by_artist: dict[str, list[dict[str, Any]]] = {}
    for song in songs:
        songs_by_artist.setdefault(str(song["artist_id"]), []).append(song)

    enriched_artists = [
        {
            **artist,
            "song_count": len(songs_by_artist.get(str(artist["id"]), [])),
            "songs": songs_by_artist.get(str(artist["id"]), []),
        }
        for artist in artists
    ]
    return {
        "artists": enriched_artists,
        "songs": songs,
        "stats": {
            "artist_count": len(enriched_artists),
            "song_count": len(songs),
        },
    }


@public_router.get("/search")
def search_keyword(
    database: Database,
    q: str = Query(min_length=1, max_length=120),
) -> dict[str, Any]:
    keyword = normalize_search_term(q)
    if not keyword:
        return {"found": False}

    try:
        artist_ids = _artist_ids_for_search(database, keyword)
    except Exception as exc:
        raise database_error(exc) from exc

    return (
        {"found": True, "artist_id": artist_ids[0]} if artist_ids else {"found": False}
    )


@public_router.get("/requests")
def get_open_song_requests(
    database: Database,
    limit: int = Query(default=50, ge=1, le=100),
) -> list[dict[str, Any]]:
    try:
        response = (
            database.table("song_requests")
            .select(
                "id,artist_id,artist_name,song_id,song_title,viewer_name,"
                "source,status,votes,created_at,updated_at"
            )
            .in_("status", ["open", "singing"])
            .order("votes", desc=True)
            .order("created_at")
            .limit(limit)
            .execute()
        )
        return response.data
    except Exception as exc:
        raise database_error(exc) from exc


@admin_router.get("/admin/requests")
def get_admin_song_requests(
    database: Database,
    _admin: Admin,
    status_filter: Annotated[
        SongRequestStatus | Literal["all"],
        Query(alias="status"),
    ] = "all",
    limit: int = Query(default=200, ge=1, le=500),
) -> list[dict[str, Any]]:
    query = database.table("song_requests").select("*")
    if status_filter != "all":
        query = query.eq("status", status_filter)
    try:
        return query.order("created_at", desc=True).limit(limit).execute().data
    except Exception as exc:
        raise database_error(exc) from exc


@public_router.post(
    "/requests",
    status_code=status.HTTP_201_CREATED,
)
def create_song_request(
    payload: SongRequestCreate,
    database: Database,
) -> dict[str, Any]:
    artist_name = payload.artist_name
    song_title = payload.song_title
    artist_id = str(payload.artist_id) if payload.artist_id else None
    song_id = str(payload.song_id) if payload.song_id else None

    try:
        if song_id:
            song_response = (
                database.table("songs")
                .select("id,artist_id,title")
                .eq("id", song_id)
                .limit(1)
                .execute()
            )
            if not song_response.data:
                raise HTTPException(status_code=400, detail="Unknown song")
            song = song_response.data[0]
            if artist_id and str(song["artist_id"]) != artist_id:
                raise HTTPException(status_code=400, detail="Song and artist mismatch")
            artist_id = str(song["artist_id"])
            song_title = song["title"]

        if artist_id:
            artist_response = (
                database.table("artists")
                .select("id,name")
                .eq("id", artist_id)
                .limit(1)
                .execute()
            )
            if not artist_response.data:
                raise HTTPException(status_code=400, detail="Unknown artist")
            artist_name = artist_response.data[0]["name"]

        response = (
            database.table("song_requests")
            .insert(
                {
                    "artist_id": artist_id,
                    "artist_name": artist_name,
                    "song_id": song_id,
                    "song_title": song_title,
                    "viewer_name": clean_optional_text(payload.viewer_name),
                    "note": clean_optional_text(payload.note),
                    "source": payload.source,
                    "status": "open",
                    "votes": 1,
                }
            )
            .execute()
        )
        return response.data[0]
    except HTTPException:
        raise
    except Exception as exc:
        raise database_error(exc) from exc


@public_router.post("/requests/{request_id}/vote")
def vote_song_request(request_id: UUID, database: Database) -> dict[str, Any]:
    try:
        response = database.rpc(
            "increment_song_request_votes",
            {"p_request_id": str(request_id)},
        ).execute()
    except Exception as exc:
        raise database_error(exc) from exc

    data = response.data
    if isinstance(data, list):
        if not data:
            raise HTTPException(status_code=404, detail="Request not found")
        return data[0]
    if isinstance(data, dict):
        return data
    raise HTTPException(status_code=404, detail="Request not found")


@admin_router.patch("/requests/{request_id}")
def update_song_request_status(
    request_id: UUID,
    payload: SongRequestStatusUpdate,
    database: Database,
    _admin: Admin,
) -> dict[str, Any]:
    try:
        response = (
            database.table("song_requests")
            .update({"status": payload.status})
            .eq("id", str(request_id))
            .execute()
        )
    except Exception as exc:
        raise database_error(exc) from exc

    if not response.data:
        raise HTTPException(status_code=404, detail="Request not found")
    return response.data[0]


def create_app(
    settings: Settings | None = None,
    database: Client | Any | None = None,
) -> FastAPI:
    resolved_settings = settings or Settings.from_env()
    resolved_database = database or create_client(
        resolved_settings.supabase_url,
        resolved_settings.supabase_key,
    )

    app = FastAPI(title="Repertoire Live API", version="1.0.0")
    app.state.settings = resolved_settings
    app.state.database = resolved_database
    app.state.keyword_generator = KeywordGenerator(
        resolved_settings.gemini_api_key,
        resolved_settings.gemini_model,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved_settings.allowed_origins),
        allow_credentials="*" not in resolved_settings.allowed_origins,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(public_router)
    app.include_router(admin_router)
    return app
