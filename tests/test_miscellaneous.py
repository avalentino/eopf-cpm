import os

import dask
import hypothesis.extra.numpy as xps
import hypothesis.strategies as st
import pytest
from hypothesis import HealthCheck, given, settings

from eopf.common.xml_utils import parse_xml


@pytest.fixture
def tree(EMBEDED_TEST_DATA_FOLDER: str):
    snippet_path = os.path.join(EMBEDED_TEST_DATA_FOLDER, "snippet_xfdumanifest.xml")
    with open(snippet_path) as f:
        return parse_xml(f)


@st.composite
def value_with_type(draw, elements=st.integers(), expected_type=int, expected_container_type=None):
    if isinstance(expected_type, st.SearchStrategy):
        expected_type = draw(expected_type)

    if expected_container_type is not None:
        if isinstance(expected_container_type, st.SearchStrategy):
            expected_container_type = draw(expected_container_type)
        return (draw(elements), expected_type, expected_container_type)

    return (draw(elements), expected_type)


@st.composite
def numpy_value(draw, dtype_st=xps.scalar_dtypes(), allow_infinity=True, allow_nan=True):
    return draw(xps.from_dtype(draw(dtype_st), allow_infinity=allow_infinity, allow_nan=allow_nan))


@pytest.mark.unit
@given(
    value_and_type=st.one_of(
        value_with_type(
            elements=numpy_value(xps.floating_dtypes(), allow_infinity=False, allow_nan=False),
            expected_type=float,
        ),
        value_with_type(
            elements=numpy_value(xps.integer_dtypes(), allow_infinity=False, allow_nan=False),
            expected_type=int,
        ),
        value_with_type(
            elements=st.datetimes(),
            expected_type=int,
        ),
    ),
)
@settings(suppress_health_check=(HealthCheck.function_scoped_fixture,))
def test_hypotesis_with_dask(dask_client_all, value_and_type):
    """Cf conftest comment. Function level fixture and hypothesis interaction is non trival."""
    # The scheduler coonfig is assigned when the distributed client is created
    try:
        assert dask.config.get("scheduler") == "dask.distributed"
        dask_distributed = True
    except KeyError:
        dask_distributed = False
    assert dask_distributed == (dask_client_all is not None)
