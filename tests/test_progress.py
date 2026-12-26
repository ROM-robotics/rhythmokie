from rhythmokie.engine.progress import (
    HookedProgress,
    Progress,
    ScopedProgress,
    call_with_progress,
    clamp_percent,
    progress_scoped,
    progress_update,
)


def test_progress_emits_exact_numeric_percentages_and_scopes():
    events = []
    progress = Progress(lambda message, percent: events.append((message, percent)))
    progress("Starting")
    assert events[-1] == ("Starting", None)
    progress.update(12.34, "Downloading")
    assert events[-1] == ("Downloading", 12.3)
    scoped = progress.scoped(20, 60)
    assert isinstance(scoped, ScopedProgress)
    scoped.update(50, "Halfway")
    assert events[-1] == ("Halfway", 40.0)
    scoped(99, "Ignored extra argument") if False else scoped("Status")
    assert events[-1] == ("Status", 40.0)
    progress.update(150, "Done")
    assert events[-1] == ("Done", 100.0)
    assert clamp_percent("invalid") == 0.0
    assert clamp_percent(float("nan")) == 0.0


def test_progress_helpers_preserve_plain_callbacks_and_hooks():
    messages = []
    progress_update(messages.append, 55.5, "Working")
    assert messages == ["Working"]
    plain = object()
    assert progress_scoped(plain, 10, 20) is plain

    events = []
    parent = Progress(lambda message, percent: events.append((message, percent)))
    hooked = HookedProgress(parent, lambda message: messages.append(f"hook:{message}"))
    assert isinstance(hooked.scoped(0, 50), ScopedProgress)
    hooked.update(25, "Stage")
    assert messages[-1] == "hook:Stage"
    assert events[-1] == ("Stage", 25.0)


def test_call_with_progress_only_passes_report_when_supported():
    def two_args(source, target):
        return source, target

    def with_report(source, target, report):
        report("started")
        return source, target

    messages = []
    assert call_with_progress(two_args, 1, 2, report=messages.append) == (1, 2)
    assert call_with_progress(with_report, 1, 2, report=messages.append) == (1, 2)
    assert messages == ["started"]
