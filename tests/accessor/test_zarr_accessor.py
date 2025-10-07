import numpy as np
import pytest
from dask import array as da

from eopf.accessor.zarr import EOZarrAccessor
from eopf.common.constants import OpeningMode
from eopf.product import EOGroup, EOVariable


@pytest.mark.unit
def test_write_group_and_variable(tmp_path):
    """
    Create a new Zarr store in write mode, write a group and a variable,
    then reopen and verify contents and attributes.
    """
    store_path = tmp_path / "test_store.zarr"

    # --- create accessor in CREATE mode and open it ---
    accessor = EOZarrAccessor(str(store_path))
    accessor.open(mode=OpeningMode.CREATE)

    # Create a group with attributes
    group_attrs = {"description": "test group"}
    accessor["group1"] = EOGroup(attrs=group_attrs)

    # Create a variable (dask array) with attributes
    data = np.arange(6).reshape(2, 3)
    dask_data = da.from_array(data, chunks=(1, 3))
    var_attrs = {"units": "1", "fill_value": -9999}
    accessor["group1/var1"] = EOVariable(data=dask_data, attrs=var_attrs)

    # Explicit write to flush delayed writes and consolidate metadata
    accessor.write()
    accessor.close()

    # --- reopen in OPEN mode and verify ---
    accessor2 = EOZarrAccessor(str(store_path))
    accessor2.open(mode=OpeningMode.OPEN)

    # The store should report one group and one variable
    assert accessor2.is_group("group1")
    assert accessor2.is_variable("group1/var1")

    # Check group attributes
    group_obj = accessor2["group1"]
    assert isinstance(group_obj, EOGroup)
    assert group_obj.attrs["description"] == "test group"

    # Check variable data and attributes
    var_obj = accessor2["group1/var1"]
    assert isinstance(var_obj, EOVariable)
    np.testing.assert_array_equal(var_obj.data.compute(), data)
    assert var_obj.attrs["units"] == "1"
    assert var_obj.attrs["fill_value"] == -9999

    # Check iteration and length helpers
    assert "group1" in list(accessor2)
    assert len(accessor2) >= 1

    accessor2.close()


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
def test_write_attrs_then_close(tmp_path):
    """Directly write attributes and ensure they are flushed on close."""
    store_path = tmp_path / "test_store2.zarr"
    acc = EOZarrAccessor(str(store_path))
    acc.open(mode=OpeningMode.CREATE)

    # Create a group and add attributes using write_attrs
    acc["g"] = EOGroup(attrs={})
    acc.write_attrs("g", {"note": "extra"})
    acc.close()

    # Reopen and verify attribute
    acc2 = EOZarrAccessor(str(store_path))
    acc2.open(mode=OpeningMode.OPEN)
    assert acc2["g"].attrs["note"] == "extra"
    acc2.close()
