import pytest

from core.runner import Runner


@pytest.fixture
def runner():
    return Runner({"base_url":"http://example.com","timeout":1})
