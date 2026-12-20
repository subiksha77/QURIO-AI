from pathlib import Path
from urllib.parse import urlparse

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException

from . import config


class StorageUnavailable(RuntimeError):
    pass


def get_s3_client():
    try:
        import boto3
    except ImportError as error:
        raise StorageUnavailable("S3 storage requires boto3.") from error
    return boto3.client("s3", region_name=config.AWS_REGION)


def store_document(local_path: Path, user_id: str, document_id: str) -> str:
    if config.DOCUMENT_STORAGE_BACKEND == "local":
        return str(local_path)
    if not config.S3_BUCKET:
        raise StorageUnavailable("S3 storage is enabled but S3_BUCKET is not configured.")
    key = f"users/{user_id}/documents/{document_id}/{local_path.name}"
    try:
        get_s3_client().put_object(
            Bucket=config.S3_BUCKET,
            Key=key,
            Body=local_path.read_bytes(),
            ServerSideEncryption="AES256",
        )
    except (BotoCoreError, ClientError) as error:
        raise StorageUnavailable("The document could not be stored in the configured S3 bucket.") from error
    return f"s3://{config.S3_BUCKET}/{key}"


def _owned_s3_location(storage_path: str, user_id: str) -> tuple[str, str]:
    location = urlparse(storage_path)
    bucket = location.netloc
    key = location.path.lstrip("/")
    if (
        location.scheme != "s3"
        or bucket != config.S3_BUCKET
        or not key.startswith(f"users/{user_id}/documents/")
    ):
        raise HTTPException(status_code=404, detail="Document not found.")
    return bucket, key


def local_document_path(storage_path: str) -> Path:
    path = Path(storage_path).resolve()
    try:
        path.relative_to(config.UPLOAD_DIR.resolve())
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Document not found.") from error
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Document file not found.")
    return path


def read_document(storage_path: str, user_id: str) -> bytes:
    if not storage_path.startswith("s3://"):
        return local_document_path(storage_path).read_bytes()

    bucket, key = _owned_s3_location(storage_path, user_id)
    try:
        body = get_s3_client().get_object(Bucket=bucket, Key=key)["Body"]
        try:
            return body.read()
        finally:
            body.close()
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in {"NoSuchKey", "404", "NotFound"}:
            raise HTTPException(status_code=404, detail="Document file not found.") from error
        raise HTTPException(status_code=503, detail="The document storage service is unavailable.") from error
    except BotoCoreError as error:
        raise HTTPException(status_code=503, detail="The document storage service is unavailable.") from error


def delete_document(storage_path: str, user_id: str) -> None:
    if not storage_path.startswith("s3://"):
        path = Path(storage_path).resolve()
        try:
            path.relative_to(config.UPLOAD_DIR.resolve())
        except ValueError as error:
            raise StorageUnavailable("The local document path is outside the configured upload directory.") from error
        path.unlink(missing_ok=True)
        return

    bucket, key = _owned_s3_location(storage_path, user_id)
    try:
        get_s3_client().delete_object(Bucket=bucket, Key=key)
    except (BotoCoreError, ClientError) as error:
        raise StorageUnavailable("The document could not be deleted from the configured S3 bucket.") from error
