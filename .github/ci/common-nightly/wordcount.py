# Copyright © 2026 Pathway

"""Create the disposable wordcount bucket and container."""

import os

import boto3
from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import BlobServiceClient


def prepare_storage():
    s3 = boto3.client(
        "s3",
        endpoint_url=os.environ["AWS_ENDPOINT_URL_S3"],
        aws_access_key_id=os.environ["AWS_S3_ACCESS_KEY"],
        aws_secret_access_key=os.environ["AWS_S3_SECRET_ACCESS_KEY"],
    )
    try:
        s3.create_bucket(Bucket="aws-integrationtest")
    except s3.exceptions.BucketAlreadyOwnedByYou:
        pass  # Local rerun with the same MinIO container.

    account = os.environ["AZURE_BLOB_STORAGE_ACCOUNT"]
    with BlobServiceClient(
        f"https://{account}.blob.core.windows.net",
        credential=os.environ["AZURE_BLOB_STORAGE_PASSWORD"],
    ) as client:
        try:
            client.create_container(os.environ["AZURE_BLOB_STORAGE_CONTAINER"])
        except ResourceExistsError:
            pass  # Local rerun with the same Azurite container.


if __name__ == "__main__":
    prepare_storage()
