"""Refusing a write whose condition no longer held when it was made.

Each write repeats its rule in its `WHERE` clause, so two requests that both pass
the check before it can't both write. The one that changes nothing is refused here.
"""

from collections.abc import Callable
from typing import NoReturn

from fastapi import HTTPException


def refuse_stale(name: str, recheck: Callable[[], object]) -> NoReturn:
    """Refuse a write that changed nothing: the record changed since it was read.

    `recheck` repeats the check on the record as it now stands, so that the refusal
    says why. Should the record have changed back since, it's refused all the same.
    """
    recheck()
    raise HTTPException(409, f"{name} changed while the request was made")
