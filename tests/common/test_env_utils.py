import pytest

from eopf.common import env_utils


@pytest.mark.unit
def test_env_context():
    with env_utils.env_context({"TRUC": "MACHIN"}) as e:
        assert "TRUC" in e.keys()


@pytest.mark.unit
def test_env_context_eopf():
    with env_utils.env_context_eopf() as e:
        assert "EOPF_ROOT" in e.keys()
