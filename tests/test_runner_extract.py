import pytest


class FakeResponse:
     """伪造的 requests.Response：只实现 _do_extract 用到的两个成员"""
     def __init__(self,paylaod=None,text=""):
          self._payload=paylaod or {}
          self.text=text
     
     def json(self):
          return self._payload

def test_extract_jsonpath_single(runner):
     runner.context["response"]=FakeResponse({"data": {"token": "abc123"}})
     runner._do_extract({"token": {"type": "jsonpath", "expr": "$.data.token"}})
     assert runner.context["token"] == "abc123"

def test_extract_multiple_variables(runner):
    """回归测试：多个变量必须逐个提取（老 bug 是只提取最后一个）"""
    runner.context["response"] = FakeResponse(
        {"data": {"id": 7, "title": "积分细则"}}
    )

    runner._do_extract({
        "article_id": {"type": "jsonpath", "expr": "$.data.id"},
        "article_title": {"expr": "$.data.title"},   # 省略 type，默认 jsonpath
    })

    assert runner.context["article_id"] == 7
    assert runner.context["article_title"] == "积分细则"

def test_extract_regex_uses_response_text(runner):
    runner.context["response"] = FakeResponse({}, text='{"token":"xyz789"}')

    runner._do_extract({"token": {"type": "regex", "expr": r'"token":"(\w+)"'}})

    assert runner.context["token"] == "xyz789"


def test_extract_jsonpath_not_found_sets_none(runner):
    # 提取器匹配不到返回 None，框架不报错，而是把 None 存进 context
    runner.context["response"] = FakeResponse({"data": {}})

    runner._do_extract({"v": {"type": "jsonpath", "expr": "$.data.token"}})

    assert runner.context["v"] is None


def test_extract_unknown_type_raises(runner):
    runner.context["response"] = FakeResponse({"a": 1})

    with pytest.raises(ValueError, match="提取类型有误"):
        runner._do_extract({"x": {"type": "xml", "expr": "$.a"}})


def test_extract_without_response_raises(runner):
    # 没先执行 request，context 里没有 response
    with pytest.raises(RuntimeError, match="没有可用的响应对象"):
        runner._do_extract({"x": {"type": "jsonpath", "expr": "$.a"}})
    