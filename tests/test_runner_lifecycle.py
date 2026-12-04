import pytest

from core.runner import Runner


class FakeResp:
    """占位响应对象"""


def test_do_request_passes_session_to_sender(runner, monkeypatch):
    captured = {}

    def fake_send(method, url, **kwargs):
        captured["session"] = kwargs.get("session")
        return FakeResp()

    monkeypatch.setattr("core.runner.send_request", fake_send)

    runner._do_request({"method": "get", "url": "/x"})

    assert captured["session"] is runner.session


def test_run_executes_setup_then_steps_then_teardown(runner, monkeypatch):
    order = []
    monkeypatch.setattr(Runner, "_execute_step", lambda self, step: order.append(step))

    runner.run([{"main": 1}], setup=[{"before": 1}], teardown=[{"after": 1}])

    assert order == [{"before": 1}, {"main": 1}, {"after": 1}]


def test_run_teardown_runs_even_when_steps_fail(runner, monkeypatch):
    order = []

    def fake_exec(self, step):
        order.append(step)
        if "boom" in step:
            raise AssertionError("boom")

    monkeypatch.setattr(Runner, "_execute_step", fake_exec)

    with pytest.raises(AssertionError):
        runner.run([{"boom": 1}], teardown=[{"cleanup": 1}])

    assert {"cleanup": 1} in order


def test_run_closes_session(runner, monkeypatch):
    closed = []
    monkeypatch.setattr(runner.session, "close", lambda: closed.append(True))

    runner.run([])

    assert closed == [True]
