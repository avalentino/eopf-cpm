from pathlib import Path

import pytest

from eopf.accessor.zarr import EOZarrAccessor
from tests.conftest import TEST_DATA_PATH


@pytest.mark.unit
def test_guess_can_read_variants(tmp_path):
    """Check guess_can_read covers expected extensions."""
    p = tmp_path / "file.zarr"
    p.touch()
    assert EOZarrAccessor.guess_can_read(str(p))
    p2 = tmp_path / "file.zip"
    p2.touch()
    assert EOZarrAccessor.guess_can_read(str(p2))
    p3 = tmp_path / "file"
    p3.touch()
    assert EOZarrAccessor.guess_can_read(str(p3))
    # a different extension should return False
    p4 = tmp_path / "file.txt"
    p4.touch()
    assert not EOZarrAccessor.guess_can_read(str(p4))


@pytest.mark.unit
def test_zarr_read():
    input_file = Path(TEST_DATA_PATH) / "olci_zarr_test.zarr"
    acc = EOZarrAccessor(url=str(input_file)).open()
    arr = acc.get_data("/measurements/radiances/Oa00/")
    print(arr)
    assert arr is not None
