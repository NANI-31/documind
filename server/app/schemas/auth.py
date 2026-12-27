from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field

RoleType = Literal["admin", "reviewer", "member"]


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., min_length=5, max_length=150)
    password: str = Field(..., min_length=8, max_length=128)
    organization_name: str = Field(..., min_length=2, max_length=100)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=150)
    password: str = Field(..., min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class CreateMemberRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., min_length=5, max_length=150)
    password: str = Field(..., min_length=8, max_length=128)
    role: RoleType = "member"


class UpdateMemberRoleRequest(BaseModel):
    role: RoleType


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    role: RoleType
    organization_id: str


class OrganizationOut(BaseModel):
    id: str
    name: str
    slug: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class AuthSessionOut(BaseModel):
    user: UserOut
    organization: OrganizationOut
    tokens: TokenPair


class AuditLogOut(BaseModel):
    id: str
    organization_id: str
    actor_id: str
    action: str
    resource_type: str
    resource_id: str
    metadata: dict
    timestamp: datetime
