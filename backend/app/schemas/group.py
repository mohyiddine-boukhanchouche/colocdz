from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class GroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)

    @field_validator("name")
    @classmethod
    def strip_and_require_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("name must not be blank")
        return stripped


class GroupRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    created_by: int
    created_at: datetime


class GroupMemberRead(BaseModel):
    user_id: int
    username: str
    joined_at: datetime


class GroupDetail(GroupRead):
    members: list[GroupMemberRead]


class AddMemberRequest(BaseModel):
    email: str = Field(min_length=1, max_length=320)

    @field_validator("email")
    @classmethod
    def normalise_email(cls, value: str) -> str:
        normalised = value.strip().lower()
        if not normalised:
            raise ValueError("email must not be blank")
        return normalised
