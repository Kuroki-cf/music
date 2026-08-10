from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

SongRequestStatus = Literal["open", "singing", "done", "skipped"]


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ArtistCreate(RequestModel):
    name: str = Field(min_length=1, max_length=120)


class SongCreate(RequestModel):
    title: str = Field(min_length=1, max_length=160)


class SongRequestCreate(RequestModel):
    artist_id: UUID | None = None
    artist_name: str = Field(min_length=1, max_length=120)
    song_id: UUID | None = None
    song_title: str = Field(min_length=1, max_length=160)
    viewer_name: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=240)
    source: str = Field(default="tiktok", min_length=1, max_length=40)


class SongRequestStatusUpdate(RequestModel):
    status: SongRequestStatus


class AdminIdentity(BaseModel):
    user_id: str
    email: str | None = None
