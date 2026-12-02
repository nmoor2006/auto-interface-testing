from commons.extractor import extract_by_jsonpath, extract_by_regex


def test_jsonpath_found():
    data={"data":{"token":"abc123"}}
    assert extract_by_jsonpath(data,"$.data.token")=="abc123"

def test_jsonpath_not_found_returns_none():
    data = {"data": {}}
    assert extract_by_jsonpath(data, "$.data.token") is None

def test_jsonpath_list_first_element():
    data = {"items": [{"id": 1}, {"id": 2}]}
    assert extract_by_jsonpath(data, "$.items[0].id") == 1

def test_regex_found():
    text = '{"token":"xyz789"}'
    assert extract_by_regex(text, r'"token":"(\w+)"') == "xyz789"

def test_regex_not_found_returns_none():
    assert extract_by_regex("no token here", r'"token":"(\w+)"') is None