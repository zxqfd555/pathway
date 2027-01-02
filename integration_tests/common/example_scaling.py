import argparse
import time

import pathway as pw
from pathway.internals import api


class StreamerSubject(pw.io.python.ConnectorSubject):

    def __init__(self, rate: int, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rate = rate
        self.current_number = 10000000000000

    def run(self):
        while True:
            started = time.monotonic()
            self.next_json({"number": self.current_number})
            self.current_number += 1
            time.sleep(max(0.0, 1 / self.rate - (time.monotonic() - started)))


@pw.udf(deterministic=True)
def process_event(event_json: str) -> str:
    # One worker can handle at most 200 rows/s. Sleeping releases the GIL
    # so the producer can keep feeding it at the requested rate.
    time.sleep(0.005)
    return event_json


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rate", type=int, required=True)
    parser.add_argument("--persistent-storage-path", type=str, required=True)
    args = parser.parse_args()

    # Bound the backlog so an overloaded worker still finishes batches and
    # gets to evaluate its workload over the tracking window.
    table = pw.io.python.read(
        subject=StreamerSubject(rate=args.rate),
        format="raw",
        autocommit_duration_ms=50,
        max_backlog_size=400,
    )
    table = table.select(data=process_event(pw.this.data))
    pw.io.null.write(table)

    pw.run(
        persistence_config=pw.persistence.Config(
            backend=pw.persistence.Backend.filesystem(args.persistent_storage_path),
            persistence_mode=api.PersistenceMode.OPERATOR_PERSISTING,
            worker_scaling_enabled=True,
            workload_tracking_window_ms=60000,
        ),
        monitoring_level=pw.MonitoringLevel.NONE,
    )
