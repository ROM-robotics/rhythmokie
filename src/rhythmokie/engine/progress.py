"""Structured progress reporting shared by engine jobs and the UI worker."""

import inspect
import math
from typing import Callable


def clamp_percent(value: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(number):
        return 0.0
    return max(0.0, min(100.0, number))


class Progress:
    """Callable message reporter that also carries exact percentage updates."""

    def __init__(self, emit: Callable[[str, float | None], None]):
        self._emit = emit
        self.percent = 0.0
        self.message = ""
        self.started = False

    def __call__(self, message: str) -> None:
        self.message = message
        self._emit(message, round(self.percent, 1) if self.started else None)

    def update(self, percent: float, message: str | None = None) -> None:
        self.started = True
        self.percent = clamp_percent(percent)
        if message is not None:
            self.message = message
        self._emit(self.message, round(self.percent, 1))

    def scoped(self, start: float, end: float) -> "ScopedProgress":
        return ScopedProgress(self, start, end)


class ScopedProgress:
    """Map local 0–100 progress into a sub-range of a parent reporter."""

    def __init__(self, parent, start: float, end: float):
        self.parent = parent
        self.start = clamp_percent(start)
        self.end = clamp_percent(end)

    def __call__(self, message: str) -> None:
        self.parent(message)

    def update(self, percent: float, message: str | None = None) -> None:
        local = clamp_percent(percent)
        mapped = self.start + (self.end - self.start) * local / 100.0
        updater = getattr(self.parent, "update", None)
        if callable(updater):
            updater(mapped, message)
        elif message is not None:
            self.parent(message)

    def scoped(self, start: float, end: float) -> "ScopedProgress":
        return ScopedProgress(self, start, end)


class HookedProgress:
    """Forward progress while notifying a listener about every status message."""

    def __init__(self, parent, listener: Callable[[str], None]):
        self.parent = parent
        self.listener = listener

    def __call__(self, message: str) -> None:
        self.listener(message)
        self.parent(message)

    def update(self, percent: float, message: str | None = None) -> None:
        if message is not None:
            self.listener(message)
        updater = getattr(self.parent, "update", None)
        if callable(updater):
            updater(percent, message)
        elif message is not None:
            self.parent(message)

    def scoped(self, start: float, end: float) -> "ScopedProgress":
        return ScopedProgress(self, start, end)


def progress_scoped(report, start: float, end: float):
    scoped = getattr(report, "scoped", None)
    if callable(scoped):
        return scoped(start, end)
    return report


def progress_update(report, percent: float, message: str) -> None:
    updater = getattr(report, "update", None)
    if callable(updater):
        updater(percent, message)
    else:
        report(message)


def progress_percent(report, percent: float) -> None:
    """Update the percentage without emitting a duplicate plain-callback message."""
    updater = getattr(report, "update", None)
    if callable(updater):
        updater(percent)


def call_with_progress(callback, *args, report, **kwargs):
    """Pass a report keyword only when the callback supports it.

    Tests and older integrations sometimes replace engine functions with simple
    two-argument fakes; those keep working while real implementations receive
    exact progress updates.
    """
    try:
        parameters = inspect.signature(callback).parameters
    except (TypeError, ValueError):
        return callback(*args, **kwargs)
    accepts = "report" in parameters or any(
        parameter.kind is inspect.Parameter.VAR_KEYWORD
        for parameter in parameters.values()
    )
    if accepts:
        kwargs["report"] = report
    return callback(*args, **kwargs)
