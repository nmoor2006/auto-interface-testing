import pytest
from core.runner import Runner

def test_repalce_simple(runner):
    runner.context["token"]="abc"
    assert runner._replace_variables("Bearer ${token}")=="Bearer abc"

def test_replace_unknown_variable_kept(runner):
    assert runner._replace_variables("${missing}") == "${missing}"

def test_replace_nested_structure(runner):
    runner.context["id"] = 3
    out = runner._replace_variables({"url": "/x/${id}", "list": ["${id}"]})
    assert out=={"url": "/x/3", "list": ["3"]}

def test_replace_number_becomes_string(runner):
    runner.context["n"] = 3
    assert runner._replace_variables("${n}") == "3"

def test_runner_isolation(runner):
    # 第一条测试改了 context
    assert runner.context == {}
    runner.context["x"] = 1


def test_runner_isolation_2(runner):
    # 第二条测试拿到的仍是全新 Runner —— 证明 fixture 是函数级、互不串数据
    assert runner.context == {}