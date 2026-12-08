"""Wait until PostgreSQL accepts connections.

`docker compose up --wait` returns once the container healthcheck
(`pg_isready` inside the container) is green. That says the server is up,
not that the project's credentials work from the host. This module retries
a real connection with the same settings as the pipeline, so `make demo`
starts the ingestion only when it can actually log in.
"""

from __future__ import annotations

import time
from collections.abc import Callable


def wait_for_postgres(
    connect: Callable[[], object],
    timeout: float = 60.0,
    interval: float = 1.0,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> int:
    """Call `connect` until it succeeds; return the number of attempts.

    Raises TimeoutError with the last connection error once `timeout`
    seconds have passed. `sleep` and `clock` are injectable for tests.
    """
    deadline = clock() + timeout
    attempts = 0
    while True:
        attempts += 1
        try:
            connect().close()
            return attempts
        except Exception as error:  # psycopg2 raises OperationalError
            if clock() + interval > deadline:
                raise TimeoutError(
                    f"PostgreSQL not reachable after {attempts} attempts: {error}"
                ) from error
            sleep(interval)
