from __future__ import annotations

import secrets
from pathlib import Path

from studio.pipeline import FatalStageError
from studio.publish.redact import track


class S3Storage:
    """Private S3-compatible bucket (R2, B2, or S3). Presigned GET only."""

    def __init__(self, endpoint: str, bucket: str, region: str, access_key: str, secret_key: str, expires: int) -> None:
        if not bucket or not access_key or not secret_key:
            raise FatalStageError("publish refused: set S3_BUCKET, S3_ACCESS_KEY_ID, S3_SECRET_ACCESS_KEY")
        import boto3
        from botocore.config import Config

        self.bucket = bucket
        self.expires = expires
        self.keys: list[str] = []
        self.client = boto3.client(
            "s3",
            endpoint_url=endpoint or None,
            region_name=region or "auto",
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            config=Config(signature_version="s3v4"),
        )

    def put(self, path: Path) -> str:
        key = f"reels/{secrets.token_urlsafe(32)}/{path.name}"
        self.client.upload_file(str(path), self.bucket, key)
        self.keys.append(key)
        url = self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=self.expires,
        )
        track(url)
        return url

    def delete_all(self) -> None:
        for key in list(self.keys):
            self.client.delete_object(Bucket=self.bucket, Key=key)
        self.keys.clear()
