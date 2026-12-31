# Copyright © 2026 Pathway

"""Explicitly selected by common nightly. Keep the full pytest matrix separate."""

import os
import re
from pathlib import Path

import pytest

from . import base

INPUT = base.INPUT_PERSISTENCE_MODE_NAME
MULTIPROCESS_MODE = (
    base.OPERATOR_PERSISTENCE_MODE_NAME if os.getenv("PATHWAY_LICENSE_KEY") else INPUT
)


@pytest.mark.parametrize(
    "mode,persistence_mode,n_threads,n_processes",
    [
        (base.STATIC_MODE_NAME, INPUT, 4, 1),
        (base.STREAMING_MODE_NAME, MULTIPROCESS_MODE, 2, 2),
    ],
)
def test_new_data(tmp_path, port, mode, persistence_mode, n_threads, n_processes):
    base.do_test_persistent_wordcount(
        tmp_path=tmp_path,
        first_port=port,
        n_backfilling_runs=3,
        mode=mode,
        persistence_mode=persistence_mode,
        pstorage_type=base.FS_STORAGE_NAME,
        n_threads=n_threads,
        n_processes=n_processes,
    )


@pytest.mark.parametrize(
    "storage,persistence_mode,n_threads,n_processes",
    [
        (base.FS_STORAGE_NAME, MULTIPROCESS_MODE, 2, 2),
        (base.S3_STORAGE_NAME, INPUT, 4, 1),
        (base.AZURE_STORAGE_NAME, MULTIPROCESS_MODE, 2, 2),
    ],
)
def test_recovery(
    tmp_path: Path, port, storage, persistence_mode, n_threads, n_processes
):
    # The clock includes Python startup and snapshot replay. Give the engine
    # time to checkpoint fresh input before killing it again.
    base.do_test_failure_recovery(
        tmp_path=tmp_path,
        first_port=port,
        pstorage_type=storage,
        persistence_mode=persistence_mode,
        n_threads=n_threads,
        n_processes=n_processes,
        n_backfilling_runs=10,
        min_work_time=24.0,
        max_work_time=36.0,
    )

    # Correct final counts alone also pass when every restart reads from zero.
    # Check the offsets actually restored by the filesystem input connector.
    offsets: set[int] = set()
    for log in tmp_path.glob("pw-log-*.txt"):
        with log.open(errors="replace") as lines:
            for line in lines:
                if "Seek the data source to the reconstructed frontier" in line:
                    offsets.update(
                        int(n) for n in re.findall(r"total_entries_read: (\d+)", line)
                    )
    assert len(offsets - {0}) >= 2, f"Recovery did not advance: {sorted(offsets)}"
