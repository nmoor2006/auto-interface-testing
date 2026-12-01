import logging

import pytest

from core.runner import Runner

def test_execute_step_dispatches_request(runner, monkeypatch):
    called = {}

    def fake_request(self, params):        # 改的是类方法，第一个参数是 self
        called["request"] = params

    monkeypatch.setattr(Runner, "_do_request", fake_request)

    runner._execute_step({"request": {"url": "/x"}})

    assert called["request"] == {"url": "/x"}

def test_execute_step_dispatches_validate(runner, monkeypatch):
    called = {}
    monkeypatch.setattr(Runner, "_do_validate", lambda self, p: called.update({"response": p}))

    runner._execute_step({"response": {"status_code": 200}})

    assert called["response"] == {"status_code": 200}


def test_execute_step_dispatches_extract(runner, monkeypatch):
    called = {}
    monkeypatch.setattr(Runner, "_do_extract", lambda self, p: called.update({"extract": p}))

    runner._execute_step({"extract": {"token": {"expr": "$.token"}}})

    assert called["extract"] == {"token": {"expr": "$.token"}}


def test_execute_step_runs_keywords_in_order(runner, monkeypatch):
    """同一个 step 里 request 在前、extract 在后时，按书写顺序执行"""
    order = []
    monkeypatch.setattr(Runner, "_do_request", lambda self, p: order.append("request"))
    monkeypatch.setattr(Runner, "_do_extract", lambda self, p: order.append("extract"))

    runner._execute_step({
        "request": {"url": "/x"},
        "extract": {"t": {"expr": "$.t"}},
    })

    assert order == ["request", "extract"]


def test_unknown_keyword_only_warns(runner, caplog):
    """未知关键字不抛异常，只记一条 warning"""
    with caplog.at_level(logging.WARNING):
        runner._execute_step({"unknown": {}})

    assert "未知关键字" in caplog.text