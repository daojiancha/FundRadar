import asyncio

import pytest


@pytest.fixture(autouse=True)
def local_worker(monkeypatch):
    """Some Linux sandboxes forbid even asyncio's local worker wakeup socket."""
    import socket

    left, right = socket.socketpair()
    with left, right:
        try:
            left.send(b"x")
        except PermissionError:

            async def inline(fn, *args, **kwargs):
                return fn(*args, **kwargs)

            monkeypatch.setattr(asyncio, "to_thread", inline)
