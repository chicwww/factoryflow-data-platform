"""Tests de l'attente de PostgreSQL utilisée par make demo (sans base réelle)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from factoryflow.readiness import wait_for_postgres


class FakeClock:
    """Horloge simulée : sleep() avance le temps au lieu d'attendre."""

    def __init__(self):
        self.now = 0.0

    def sleep(self, seconds):
        self.now += seconds

    def __call__(self):
        return self.now


class FakeConnection:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


def connect_after(failures):
    """Connexion qui échoue `failures` fois puis réussit."""
    calls = {"n": 0, "conn": FakeConnection()}

    def connect():
        calls["n"] += 1
        if calls["n"] <= failures:
            raise ConnectionError("the database system is starting up")
        return calls["conn"]

    return connect, calls


def test_returns_at_first_attempt_when_ready():
    clock = FakeClock()
    connect, calls = connect_after(0)
    assert wait_for_postgres(connect, sleep=clock.sleep, clock=clock) == 1
    assert calls["conn"].closed  # la connexion de test est refermée
    assert clock.now == 0


def test_retries_until_the_server_accepts_connections():
    clock = FakeClock()
    connect, _ = connect_after(3)
    attempts = wait_for_postgres(connect, interval=2, sleep=clock.sleep, clock=clock)
    assert attempts == 4
    assert clock.now == 6


def test_gives_up_after_the_timeout_with_the_last_error():
    clock = FakeClock()
    connect, calls = connect_after(1000)
    with pytest.raises(TimeoutError, match="starting up"):
        wait_for_postgres(connect, timeout=5, interval=1, sleep=clock.sleep, clock=clock)
    assert clock.now <= 5
    assert calls["n"] == 6  # t = 0, 1, 2, 3, 4, 5
