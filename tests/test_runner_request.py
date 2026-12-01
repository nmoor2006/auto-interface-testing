import pytest

from core.runner import Runner

class FakeResponse:
    """占位响应对象：_do_request 会把它原样存进 context"""

def make_fake_send(captured):
     """生成一个假的 send_request，把收到的参数记到 captured 里"""
     def fake_send(method,url,**kwargs):
         captured["method"] = method
         captured["url"] = url
         captured["kwargs"] = kwargs
         return FakeResponse()

     return fake_send

def test_relative_url_joined_with_base(runner, monkeypatch):
    captured = {}
    monkeypatch.setattr("core.runner.send_request", make_fake_send(captured))

    runner._do_request({"method": "get", "url": "/posts/1"})

    assert captured["method"] == "GET"                     # 统一转大写
    assert captured["url"] == "http://example.com/posts/1"  # 拼接正确 


def test_base_url_trailing_slash_not_doubled(monkeypatch):
    r = Runner({"base_url": "http://example.com/", "timeout": 1})
    captured = {}
    monkeypatch.setattr("core.runner.send_request", make_fake_send(captured))

    r._do_request({"method": "get", "url": "/posts/1"})

    assert captured["url"] == "http://example.com/posts/1"  # 只出现一个斜杠

def test_absolute_url_kept(runner, monkeypatch):
    captured = {}
    monkeypatch.setattr("core.runner.send_request", make_fake_send(captured))

    runner._do_request({"method": "get", "url": "https://other.com/api"})

    assert captured["url"] == "https://other.com/api"       # 绝对地址原样保留


def test_empty_url_uses_base_url(runner, monkeypatch):
    captured = {}
    monkeypatch.setattr("core.runner.send_request", make_fake_send(captured))

    runner._do_request({"method": "get"})

    assert captured["url"] == "http://example.com"


def test_default_timeout_injected(runner, monkeypatch):
    captured = {}
    monkeypatch.setattr("core.runner.send_request", make_fake_send(captured))

    runner._do_request({"method": "get", "url": "/x"})

    assert captured["kwargs"]["timeout"] == 1               # fixture 里 timeout=1


def test_request_body_variables_replaced(runner, monkeypatch):
    captured = {}
    monkeypatch.setattr("core.runner.send_request", make_fake_send(captured))
    runner.context["token"] = "abc123"

    runner._do_request({
        "method": "post",
        "url": "/login",
        "json": {"token": "${token}"},
    })

    assert captured["kwargs"]["json"] == {"token": "abc123"}


def test_response_stored_in_context(runner, monkeypatch):
    fake_resp = FakeResponse()
    monkeypatch.setattr("core.runner.send_request", lambda *a, **k: fake_resp)

    runner._do_request({"method": "get", "url": "/x"})

    assert runner.context["response"] is fake_resp


def test_caller_params_not_mutated(runner, monkeypatch):
    """_do_request 内部会 pop method/url，但不能改坏调用方的字典"""
    monkeypatch.setattr("core.runner.send_request", make_fake_send({}))

    params = {"method": "get", "url": "/x"}
    runner._do_request(params)

    assert params == {"method": "get", "url": "/x"}