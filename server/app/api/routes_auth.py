import re
import secrets
from datetime import datetime, timezone
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from app.api.deps import find_tenant_record_or_404, get_current_user, get_database, require_roles
from app.core.constants import ROLE_ADMIN, ROLE_REVIEWER
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.schemas.auth import (
    AuthSessionOut,
    CreateMemberRequest,
    LoginRequest,
    OrganizationOut,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    UpdateMemberRoleRequest,
    UserOut,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/auth", tags=["auth"])


def _clean_email(raw_email: str) -> str:
    """Trim, lowercase, and verify basic email structure."""
    email = raw_email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a valid email address.",
        )
    return email


def _slugify(name: str) -> str:
    """Create a URL-friendly unique organization slug."""
    base = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-") or "workspace"
    return f"{base}-{secrets.token_hex(3)}"


def _serialize_user(user_doc: dict) -> UserOut:
    """Convert a MongoDB user document into the API UserOut schema."""
    return UserOut(
        id=str(user_doc["_id"]),
        name=user_doc["name"],
        email=user_doc["email"],
        role=user_doc["role"],
        organization_id=user_doc["organizationId"],
    )


def _serialize_org(org_doc: dict) -> OrganizationOut:
    """Convert a MongoDB organization document into the API OrganizationOut schema."""
    return OrganizationOut(
        id=str(org_doc["_id"]),
        name=org_doc["name"],
        slug=org_doc["slug"],
    )


async def _issue_session(db, user_doc: dict, org_doc: dict) -> AuthSessionOut:
    """Generate new access/refresh tokens, store the refresh hash, and return the session."""
    user_id = str(user_doc["_id"])
    org_id = user_doc["organizationId"]

    access_token = create_access_token(
        user_id=user_id,
        organization_id=org_id,
        role=user_doc["role"],
        email=user_doc["email"],
    )
    refresh_token = create_refresh_token(user_id=user_id, organization_id=org_id)

    await db["users"].update_one(
        {"_id": user_doc["_id"], "organizationId": org_id},
        {"$set": {"refreshTokenHash": hash_token(refresh_token), "updatedAt": datetime.now(timezone.utc)}},
    )

    return AuthSessionOut(
        user=_serialize_user(user_doc),
        organization=_serialize_org(org_doc),
        tokens=TokenPair(access_token=access_token, refresh_token=refresh_token),
    )


@router.post("/register", response_model=AuthSessionOut, status_code=status.HTTP_201_CREATED)
async def register_organization(payload: RegisterRequest, db=Depends(get_database)):
    """Create a new organization and its initial admin user account."""
    email = _clean_email(payload.email)
    existing = await db["users"].find_one({"email": email})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = datetime.now(timezone.utc)
    org_oid = ObjectId()
    org_id = str(org_oid)
    org_doc = {
        "_id": org_oid,
        "name": payload.organization_name.strip(),
        "slug": _slugify(payload.organization_name),
        "settings": {
            "allowedMimeTypes": [
                "application/pdf",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ],
            "maxFileSizeMb": 15,
        },
        "createdAt": now,
    }
    await db["organizations"].insert_one(org_doc)

    user_oid = ObjectId()
    user_doc = {
        "_id": user_oid,
        "name": payload.name.strip(),
        "email": email,
        "passwordHash": hash_password(payload.password),
        "role": ROLE_ADMIN,
        "organizationId": org_id,
        "isActive": True,
        "refreshTokenHash": None,
        "createdAt": now,
        "updatedAt": now,
    }
    await db["users"].insert_one(user_doc)

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_id=str(user_oid),
        action="auth.register",
        resource_type="organization",
        resource_id=org_id,
        metadata={"email": email},
    )

    return await _issue_session(db, user_doc, org_doc)


@router.post("/login", response_model=AuthSessionOut)
async def login(payload: LoginRequest, db=Depends(get_database)):
    """Verify email/password credentials and return a new JWT session."""
    email = _clean_email(payload.email)
    user_doc = await db["users"].find_one({"email": email})
    if not user_doc or not verify_password(payload.password, user_doc["passwordHash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user_doc.get("isActive", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled.",
        )

    org_doc = await db["organizations"].find_one({"_id": ObjectId(user_doc["organizationId"])})
    if not org_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found.",
        )

    await record_audit_log(
        db,
        organization_id=user_doc["organizationId"],
        actor_id=str(user_doc["_id"]),
        action="auth.login",
        resource_type="user",
        resource_id=str(user_doc["_id"]),
    )

    return await _issue_session(db, user_doc, org_doc)


@router.post("/refresh", response_model=AuthSessionOut)
async def refresh_session(payload: RefreshRequest, db=Depends(get_database)):
    """Rotate refresh tokens and issue a fresh access/refresh token pair."""
    decoded = decode_token(payload.refresh_token, token_type="refresh")
    user_id = decoded.get("sub", "")
    org_id = decoded.get("org_id", "")

    if not ObjectId.is_valid(user_id) or not org_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token subject.",
        )

    user_doc = await db["users"].find_one({"_id": ObjectId(user_id), "organizationId": org_id})
    if not user_doc or not user_doc.get("isActive", True):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account not found or inactive.",
        )

    stored_hash = user_doc.get("refreshTokenHash")
    if not stored_hash or stored_hash != hash_token(payload.refresh_token):
        await db["users"].update_one(
            {"_id": user_doc["_id"], "organizationId": org_id},
            {"$set": {"refreshTokenHash": None}},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token revoked or reused.",
        )

    org_doc = await db["organizations"].find_one({"_id": ObjectId(org_id)})
    if not org_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found.",
        )

    return await _issue_session(db, user_doc, org_doc)


@router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(current_user: dict = Depends(get_current_user), db=Depends(get_database)):
    """Revoke the user's stored refresh token hash and log the logout event."""
    await db["users"].update_one(
        {"_id": ObjectId(current_user["id"]), "organizationId": current_user["organizationId"]},
        {"$set": {"refreshTokenHash": None, "updatedAt": datetime.now(timezone.utc)}},
    )

    await record_audit_log(
        db,
        organization_id=current_user["organizationId"],
        actor_id=current_user["id"],
        action="auth.logout",
        resource_type="user",
        resource_id=current_user["id"],
    )
    return {"status": "logged_out"}


@router.get("/me")
async def get_me(current_user: dict = Depends(get_current_user), db=Depends(get_database)):
    """Return the currently authenticated user and organization details."""
    org_doc = await db["organizations"].find_one({"_id": ObjectId(current_user["organizationId"])})
    return {
        "user": UserOut(
            id=current_user["id"],
            name=current_user["name"],
            email=current_user["email"],
            role=current_user["role"],
            organization_id=current_user["organizationId"],
        ),
        "organization": _serialize_org(org_doc) if org_doc else None,
    }


@router.get("/members", response_model=list[UserOut])
async def list_organization_members(
    current_user: dict = Depends(require_roles(ROLE_ADMIN, ROLE_REVIEWER)),
    db=Depends(get_database),
):
    """List all member accounts belonging to the current organization."""
    members = await (
        db["users"]
        .find({"organizationId": current_user["organizationId"]})
        .sort("createdAt", -1)
        .limit(100)
        .to_list(length=100)
    )
    return [_serialize_user(member) for member in members]


@router.post("/members", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_organization_member(
    payload: CreateMemberRequest,
    current_user: dict = Depends(require_roles(ROLE_ADMIN)),
    db=Depends(get_database),
):
    """Create a new user inside the admin's organization."""
    email = _clean_email(payload.email)
    existing = await db["users"].find_one({"email": email})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = datetime.now(timezone.utc)
    member_oid = ObjectId()
    org_id = current_user["organizationId"]
    member_doc = {
        "_id": member_oid,
        "name": payload.name.strip(),
        "email": email,
        "passwordHash": hash_password(payload.password),
        "role": payload.role,
        "organizationId": org_id,
        "isActive": True,
        "refreshTokenHash": None,
        "createdAt": now,
        "updatedAt": now,
    }
    await db["users"].insert_one(member_doc)

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_id=current_user["id"],
        action="auth.member_created",
        resource_type="user",
        resource_id=str(member_oid),
        metadata={"role": payload.role, "email": email},
    )

    return _serialize_user(member_doc)


@router.patch("/members/{member_id}/role", response_model=UserOut)
async def update_member_role(
    member_id: str,
    payload: UpdateMemberRoleRequest,
    current_user: dict = Depends(require_roles(ROLE_ADMIN)),
    db=Depends(get_database),
):
    """Update a team member's role within the organization."""
    org_id = current_user["organizationId"]
    member_doc = await find_tenant_record_or_404(db, "users", member_id, org_id, label="member")

    if str(member_doc["_id"]) == current_user["id"] and payload.role != ROLE_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admins cannot demote themselves.",
        )

    await db["users"].update_one(
        {"_id": member_doc["_id"], "organizationId": org_id},
        {"$set": {"role": payload.role, "updatedAt": datetime.now(timezone.utc)}},
    )
    member_doc["role"] = payload.role

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_id=current_user["id"],
        action="auth.member_role_updated",
        resource_type="user",
        resource_id=member_id,
        metadata={"newRole": payload.role},
    )

    return _serialize_user(member_doc)
