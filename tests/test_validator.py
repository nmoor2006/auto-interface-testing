import pytest

from commons.validator import _assert_json_subset


def test_subset_ok():
    #期望是子集：只写到的字段
    _assert_json_subset({"a":1},{"a":1,"b":2})

def test_missing_field_raises():
    with pytest.raises(AssertionError,match="缺少字段"):
        _assert_json_subset({"a":1},{"b":2})

def test_type_mismatch_raises():
    with pytest.raises(AssertionError, match="类型不匹配"):
        _assert_json_subset({"a": {}}, {"a": 1})


def test_array_length_mismatch_raises():
    with pytest.raises(AssertionError, match="数组长度不匹配"):
        _assert_json_subset({"a": [1, 2]}, {"a": [1]})


def test_nested_list_item_ok():
    # 数组按"长度 + 逐项"比较，元素是 dict 时递归子集
    _assert_json_subset({"a": [{"x": 1}]}, {"a": [{"x": 1, "y": 2}]})