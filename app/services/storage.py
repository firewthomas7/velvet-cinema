
import uuid
from io import BytesIO

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from PIL import Image

from app.core.config import (
    S3_ENDPOINT_URL,
    S3_ACCESS_KEY,
    S3_SECRET_KEY,
    S3_BUCKET,
    S3_REGION,
)

MAX_FILE_SIZE = 5 * 1024 * 1024

ALLOWED_TYPES = {
    "image/jpeg": ("jpg", "JPEG"),
    "image/png": ("png", "PNG"),
    "image/webp": ("webp", "WEBP"),
}


def get_s3_client():
    if not all([
        S3_ENDPOINT_URL,
        S3_ACCESS_KEY,
        S3_SECRET_KEY,
        S3_BUCKET,
    ]):
        raise RuntimeError("S3 storage is not configured")

    return boto3.client(
        "s3",
        endpoint_url=S3_ENDPOINT_URL,
        aws_access_key_id=S3_ACCESS_KEY,
        aws_secret_access_key=S3_SECRET_KEY,
        region_name=S3_REGION or None,
    )


def upload_payment_screenshot(
    telegram_user_id: int,
    file_bytes: bytes,
    content_type: str,
):
    if content_type not in ALLOWED_TYPES:
        raise ValueError("Only JPG, PNG and WEBP images are allowed")

    if not file_bytes or len(file_bytes) > MAX_FILE_SIZE:
        raise ValueError("Image must be smaller than 5 MB")

    try:
        image = Image.open(BytesIO(file_bytes))
        actual_format = image.format
        image.verify()
    except Exception as error:
        raise ValueError("Invalid image file") from error

    expected_format = ALLOWED_TYPES[content_type][1]

    if actual_format != expected_format:
        raise ValueError("Image content does not match its file type")

    extension = ALLOWED_TYPES[content_type][0]
    object_key = (
        f"payment-screenshots/{telegram_user_id}/"
        f"{uuid.uuid4().hex}.{extension}"
    )

    try:
        client = get_s3_client()
        client.put_object(
            Bucket=S3_BUCKET,
            Key=object_key,
            Body=file_bytes,
            ContentType=content_type,
        )
        return object_key

    except (BotoCoreError, ClientError) as error:
        raise RuntimeError("Could not upload payment screenshot") from error


def verify_payment_screenshot(
    telegram_user_id: int,
    object_key: str,
):
    if not object_key:
        raise ValueError("Payment screenshot is required")

    expected_prefix = f"payment-screenshots/{telegram_user_id}/"

    if not object_key.startswith(expected_prefix):
        raise ValueError("Invalid payment screenshot")

    try:
        client = get_s3_client()

        response = client.head_object(
            Bucket=S3_BUCKET,
            Key=object_key,
        )

        content_type = response.get("ContentType", "")
        content_length = response.get("ContentLength", 0)

        if content_type not in ALLOWED_TYPES:
            raise ValueError("Invalid screenshot file type")

        if content_length <= 0 or content_length > MAX_FILE_SIZE:
            raise ValueError("Invalid screenshot file size")

        return True

    except ClientError as error:
        error_code = error.response.get("Error", {}).get("Code", "")

        if error_code in {"404", "NoSuchKey", "NotFound"}:
            raise ValueError("Payment screenshot does not exist") from error

        raise RuntimeError(
            "Could not verify payment screenshot"
        ) from error


def create_payment_screenshot_url(object_key: str, expires_seconds: int = 300):
    if not object_key or not object_key.startswith("payment-screenshots/"):
        raise ValueError("Invalid screenshot key")
    try:
        client = get_s3_client()
        return client.generate_presigned_url(
            "get_object",
            Params={"Bucket": S3_BUCKET, "Key": object_key},
            ExpiresIn=expires_seconds,
        )
    except (BotoCoreError, ClientError) as error:
        raise RuntimeError("Could not create screenshot viewing link") from error



def upload_movie_poster(file_bytes: bytes, content_type: str):
    """Validate and store a movie poster; return a durable object key."""
    if content_type not in ALLOWED_TYPES:
        raise ValueError("Only JPG, PNG and WEBP images are allowed")
    if not file_bytes or len(file_bytes) > MAX_FILE_SIZE:
        raise ValueError("Poster must be smaller than 5 MB")
    try:
        image = Image.open(BytesIO(file_bytes))
        actual_format = image.format
        image.verify()
    except Exception as error:
        raise ValueError("Invalid poster image") from error
    if actual_format != ALLOWED_TYPES[content_type][1]:
        raise ValueError("Image content does not match its file type")
    extension = ALLOWED_TYPES[content_type][0]
    object_key = f"movie-posters/{uuid.uuid4().hex}.{extension}"
    try:
        get_s3_client().put_object(
            Bucket=S3_BUCKET, Key=object_key, Body=file_bytes,
            ContentType=content_type, CacheControl="public, max-age=86400",
        )
        return object_key
    except (BotoCoreError, ClientError) as error:
        raise RuntimeError("Could not upload movie poster") from error


def get_movie_poster(object_key: str):
    if not object_key or not object_key.startswith("movie-posters/"):
        raise ValueError("Invalid movie poster key")
    try:
        response = get_s3_client().get_object(Bucket=S3_BUCKET, Key=object_key)
        return response["Body"].read(), response.get("ContentType", "image/jpeg")
    except (BotoCoreError, ClientError) as error:
        raise RuntimeError("Could not load movie poster") from error
