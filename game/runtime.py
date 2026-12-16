"""
Runs async agent calls from the synchronous UIs.

All calls share one long-lived event loop on a background thread. A loop per turn
does not work: the HTTP client keeps connections that belong to the loop they were
opened on, so the next turn fails with "Event loop is closed".
"""

from __future__ import annotations

import asyncio
import threading
from typing import Any, Coroutine, Optional, TypeVar

T = TypeVar("T")

_loop: Optional[asyncio.AbstractEventLoop] = None
_lock = threading.Lock()


def _get_loop() -> asyncio.AbstractEventLoop:
    global _loop
    with _lock:
        if _loop is None:
            _loop = asyncio.new_event_loop()
            threading.Thread(target=_loop.run_forever, name="agent-loop", daemon=True).start()
        return _loop


def run_sync(coro: Coroutine[Any, Any, T]) -> T:
    """Run a coroutine to completion. Safe from any thread, including inside a notebook."""
    return asyncio.run_coroutine_threadsafe(coro, _get_loop()).result()
