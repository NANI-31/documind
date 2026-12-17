from pathlib import Path
from urllib.parse import urlparse
import boto3
from botocore.config import Config
from app.core.config import settings

LOCAL_UPLOAD_DIR = Path(__file__).resolve().parents[2] / "storage" / "uploads"


def is_r2_configured() -> bool:
    """Check whether all Cloudflare R2 storage credentials are set."""
    return bool(
        settings.r2_endpoint
        and settings.r2_bucket
        and settings.r2_access_key_id
        and settings.r2_secret_access_key
    )


def get_storage_mode() -> str:
    """Return 'r2' when Cloudflare R2 is active, otherwise 'local'."""
    return "r2" if is_r2_configured() else "local"


def _get_r2_client():
    """Build a boto3 S3-compatible client configured for Cloudflare R2."""
    parsed = urlparse(settings.r2_endpoint.strip())
    if parsed.scheme and parsed.netloc:
        endpoint = f"{parsed.scheme}://{parsed.netloc}"
    else:
        endpoint = settings.r2_endpoint.strip().rstrip("/")

    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key,
        region_name="auto",
        config=Config(signature_version="s3v4"),
    )


def _get_local_path(key: str) -> Path:
    """Resolve and safely validate a local fallback storage path."""
    LOCAL_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    target = (LOCAL_UPLOAD_DIR / key).resolve()
    if not str(target).startswith(str(LOCAL_UPLOAD_DIR.resolve())):
        raise ValueError("Invalid storage key path.")
    return target


def upload_file(key: str, data: bytes, content_type: str):
    """Save file bytes to Cloudflare R2 or local fallback disk."""
    if is_r2_configured():
        client = _get_r2_client()
        client.put_object(
            Bucket=settings.r2_bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
        )
    else:
        target = _get_local_path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def download_file(key: str) -> bytes:
    """Read file bytes back from Cloudflare R2 or local fallback disk."""
    if is_r2_configured():
        client = _get_r2_client()
        response = client.get_object(Bucket=settings.r2_bucket, Key=key)
        return response["Body"].read()
    return _get_local_path(key).read_bytes()


def get_download_url(key: str, filename: str, expires_in: int = 300) -> str:
    """Generate a temporary pre-signed Cloudflare R2 download URL."""
    if not is_r2_configured():
        return ""
    client = _get_r2_client()
    return client.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": settings.r2_bucket,
            "Key": key,
            "ResponseContentDisposition": f'attachment; filename="{filename}"',
        },
        ExpiresIn=expires_in,
    )


def delete_file(key: str):
    """Delete an uploaded file object from Cloudflare R2 or local disk."""
    if is_r2_configured():
        client = _get_r2_client()
        client.delete_object(Bucket=settings.r2_bucket, Key=key)
    else:
        target = _get_local_path(key)
        if target.exists():
            target.unlink()
