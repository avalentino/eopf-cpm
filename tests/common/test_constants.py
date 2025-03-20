import pytest

from eopf import OpeningMode


@pytest.mark.unit
@pytest.mark.parametrize(
    "modestr, expectedenum",
    [
        (
            "w",
            OpeningMode.CREATE,
        ),
        (
            "w+",
            OpeningMode.CREATE_OVERWRITE,
        ),
        (
            "r",
            OpeningMode.OPEN,
        ),
        (
            "r+",
            OpeningMode.UPDATE,
        ),
        (
            "a",
            OpeningMode.APPEND,
        ),
    ],
)
def test_opening_mode_from_str(modestr, expectedenum):
    assert OpeningMode.from_standard_str_mode(modestr) == expectedenum
