"""Keeps answers that are slow to work out with many companies, such as the
map of the whole world, so the next visitor gets them at once.

Any change saved to the database empties it, so an answer is never older than
the data. A change made by another process (like the seed) shows after at most
MAX_AGE seconds."""

import time
from collections.abc import Callable
from threading import Lock

from sqlalchemy import event
from sqlalchemy.orm import Session

MAX_AGE = 300

_answers: dict[str, tuple[float, object]] = {}
_lock = Lock()
# Goes up every time the answers are forgotten. An answer worked out while a
# change was being saved is not kept: it could be missing that change.
_generation = 0


def remember[T](key: str, work_out: Callable[[], T]) -> T:
    now = time.monotonic()
    with _lock:
        saved = _answers.get(key)
        started = _generation
    if saved and now - saved[0] < MAX_AGE:
        return saved[1]  # type: ignore[return-value]
    answer = work_out()
    with _lock:
        if started == _generation:
            _answers[key] = (now, answer)
    return answer


def forget() -> None:
    global _generation
    with _lock:
        _answers.clear()
        _generation += 1


@event.listens_for(Session, "after_commit")
def forget_after_a_change(session: Session) -> None:
    forget()
