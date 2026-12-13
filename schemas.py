
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


#Existing Item schemas - retained temporarily
class ItemBase(BaseModel):
    name: str
    description: str | None = None


class ItemCreate(ItemBase):
    pass


class Item(ItemBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


#User registration
class UserCreate(BaseModel):
    username: str = Field(
        min_length=3,
        max_length=30,
        pattern=r"^[a-zA-Z0-9_]+$"
    )

    email: str = Field(
        min_length=5,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )

    password: str = Field(min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, value):
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password cannot exceed 72 UTF-8 bytes")
        return value


#User response - never expose password_hash
class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


#login request
class LoginRequest(BaseModel):
    identifier: str
    password: str


#JWT response
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class ReactionAttemptCreate(BaseModel):
    reaction_time_ms: int = Field(gt=0, le=60000)


class ReactionAttemptResponse(BaseModel):
    id: int
    reaction_time_ms: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ReactionBestResponse(BaseModel):
    best_reaction_time_ms: int | None


class LeaderboardEntry(BaseModel):
    rank: int
    username: str
    best_reaction_time_ms: int


class DashboardResponse(BaseModel):
    total_attempts: int
    best_reaction_time_ms: int | None
    average_reaction_time_ms: float | None
    recent_attempts: list[ReactionAttemptResponse]