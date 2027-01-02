# Copyright © 2026 Pathway

"""Run daily wordcount checks and a rotating sample of the full matrix."""

import os
from datetime import datetime, timezone
from pathlib import Path

import boto3
import pytest
from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import BlobServiceClient

ROTATION_DAYS = 15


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


class NightlySelection:
    def __init__(self, day: int):
        if not 1 <= day <= ROTATION_DAYS:
            raise ValueError(f"WORDCOUNT_DAY must be between 1 and {ROTATION_DAYS}")
        self.day = day

    @pytest.hookimpl(tryfirst=True)
    def pytest_collection_modifyitems(self, config, items):
        licensed = bool(os.getenv("PATHWAY_LICENSE_KEY"))
        mode = "OPERATOR_PERSISTING" if licensed else "PERSISTING"
        # Run the two nightly backfills from the regular matrix only once.
        daily_backfills = {"3-static-PERSISTING-fs-4-1", f"3-streaming-{mode}-fs-2-2"}
        daily = []
        rotating = []
        for item in items:
            case = getattr(item, "callspec", None)
            if case is not None and not licensed:
                if case.params.get("persistence_mode") == "OPERATOR_PERSISTING":
                    continue
            if (
                case is not None
                and item.path.name in {"test_new_data.py", "test_recovery.py"}
                and case.id not in daily_backfills
            ):
                rotating.append(item)
            else:
                daily.append(item)

        # Adjacent parameter combinations have similar runtimes. Spread them
        # across nights, leaving all four CPUs to one engine at a time.
        selected = daily + rotating[self.day - 1 :: ROTATION_DAYS]
        keep = set(selected)
        config.hook.pytest_deselected(
            items=[item for item in items if item not in keep]
        )
        items[:] = selected


if __name__ == "__main__":
    today = datetime.now(timezone.utc).date()
    day = int(os.getenv("WORDCOUNT_DAY") or today.toordinal() % ROTATION_DAYS + 1)
    selection = NightlySelection(day)
    print(f"Wordcount rotation day {day}/{ROTATION_DAYS} (WORDCOUNT_DAY={day})")
    prepare_storage()
    suite = Path("integration_tests/wordcount")
    raise SystemExit(
        pytest.main(
            [
                "-v",
                "-ra",
                "--durations=15",
                "--junitxml=/test-results/wordcount.xml",
                *sorted(str(path) for path in suite.glob("test_*.py")),
                f"{suite}/nightly.py::test_recovery",
            ],
            plugins=[selection],
        )
    )
