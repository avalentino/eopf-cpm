import pytest

from eopf.common import path_utils


@pytest.mark.unit
def test_join_path():
    assert path_utils.join_path("truc", "machin") == "truc/machin"
    assert path_utils.join_path("truc", "machin", sep=":") == "truc:machin"
