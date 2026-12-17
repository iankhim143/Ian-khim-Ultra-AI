"""Pydantic schemas for persistent application settings."""

from pydantic import BaseModel, Field


class SettingsMapResponse(BaseModel):
    settings: dict[str, str]


class SettingsUpdateRequest(BaseModel):
    settings: dict[str, str] = Field(min_length=1, max_length=100)
