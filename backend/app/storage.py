
import os
from pathlib import Path

import boto3
from botocore.config import Config
from dotenv import load_dotenv

# Load local backend/.env when running outside Render
load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def get_storage_client():
    """Create an S3-compatible Backblaze B2 client."""

    required = [
        "B2_KEY_ID",
        "B2_APPLICATION_KEY",
        "B2_ENDPOINT_URL",
        "B2_REGION",
        "B2_BUCKET_NAME",
    ]

    missing = [name for name in required if not os.getenv(name)]

    if missing:
        raise RuntimeError(
            "Missing Backblaze configuration: " + ", ".join(missing)
        )

    return boto3.client(
        "s3",
        endpoint_url=os.getenv("B2_ENDPOINT_URL"),
        aws_access_key_id=os.getenv("B2_KEY_ID"),
        aws_secret_access_key=os.getenv("B2_APPLICATION_KEY"),
        region_name=os.getenv("B2_REGION"),
        config=Config(
            signature_version="s3v4",
            retries={"max_attempts": 3, "mode": "standard"},
        ),
    )


def get_bucket_name():
    bucket = os.getenv("B2_BUCKET_NAME")

    if not bucket:
        raise RuntimeError("B2_BUCKET_NAME is not configured.")

    return bucket


def upload_file_to_b2(file_path, object_name, bucket_name=None):
    """Upload a local file to private Backblaze storage."""

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    bucket = bucket_name or get_bucket_name()
    client = get_storage_client()

    suffix = path.suffix.lower()

    content_types = {
        ".mp4": "video/mp4",
        ".avi": "video/x-msvideo",
        ".mov": "video/quicktime",
        ".mkv": "video/x-matroska",
        ".png": "image/png",
        ".json": "application/json",
    }

    extra_args = {}

    if suffix in content_types:
        extra_args["ContentType"] = content_types[suffix]

    upload_options = {}

    if extra_args:
        upload_options["ExtraArgs"] = extra_args

    client.upload_file(
        str(path),
        bucket,
        object_name,
        **upload_options,
    )

    return object_name


def download_file_from_b2(
    object_name,
    destination_path,
    bucket_name=None,
):
    """Download an object from Backblaze."""

    bucket = bucket_name or get_bucket_name()
    destination = Path(destination_path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    client = get_storage_client()

    client.download_file(
        bucket,
        object_name,
        str(destination),
    )

    return str(destination)


def get_file_content_from_b2(object_name, bucket_name=None):
    """Read an object directly from private Backblaze storage."""

    bucket = bucket_name or get_bucket_name()
    client = get_storage_client()

    response = client.get_object(
        Bucket=bucket,
        Key=object_name,
    )

    return response["Body"].read()


def generate_presigned_url(
    object_name,
    expiration=3600,
    bucket_name=None,
):
    """Generate a temporary private download URL."""

    bucket = bucket_name or get_bucket_name()
    client = get_storage_client()

    return client.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": bucket,
            "Key": object_name,
        },
        ExpiresIn=expiration,
    )


def delete_file_from_b2(object_name, bucket_name=None):
    """Delete an object from Backblaze."""

    bucket = bucket_name or get_bucket_name()
    client = get_storage_client()

    client.delete_object(
        Bucket=bucket,
        Key=object_name,
    )
