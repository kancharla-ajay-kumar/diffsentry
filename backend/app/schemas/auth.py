from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=128)
    organization_name: Optional[str] = Field(default=None, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=128)
    preferences_json: Optional[dict[str, Any]] = None


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    avatar_url: Optional[str] = None
    github_username: Optional[str] = None
    is_active: bool
    is_verified: bool
    preferences_json: dict[str, Any] = {}
    created_at: datetime

    model_config = {"from_attributes": True}


class OrganizationResponse(BaseModel):
    id: str
    name: str
    slug: str
    plan: str
    role: str = "viewer"
    settings_json: dict[str, Any] = {}
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse
    organizations: list[OrganizationResponse] = []


class OrganizationCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=128)
    slug: Optional[str] = Field(default=None, max_length=128)


class OrganizationUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=128)
    settings_json: Optional[dict[str, Any]] = None


class MemberInviteRequest(BaseModel):
    email: EmailStr
    role: str = Field(default="developer", pattern="^(owner|admin|developer|viewer)$")


class MemberRoleUpdateRequest(BaseModel):
    role: str = Field(pattern="^(owner|admin|developer|viewer)$")


class MemberResponse(BaseModel):
    id: str
    user_id: str
    email: str
    full_name: str
    avatar_url: Optional[str] = None
    role: str
    created_at: datetime


class TeamCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=128)
    description: Optional[str] = None
    member_ids: list[str] = []


class TeamResponse(BaseModel):
    id: str
    organization_id: str
    name: str
    slug: str
    description: Optional[str] = None
    member_ids_json: list[str] = []
    created_at: datetime

    model_config = {"from_attributes": True}
