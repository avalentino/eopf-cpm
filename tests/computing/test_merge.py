import datetime
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import xarray as xr
from pytest import MonkeyPatch
from xarray import DataArray, Dataset, DataTree, open_datatree

from eopf.computing import merge
from eopf.computing.merge import (
    OPEN_DATASET_KWARGS,
    open_and_combine_tiles,
    sanity_check,
)


def create_tile_da(
    x_length: int,
    y_length: int,
    x_shift: int,
    y_shift: int,
    resolution: int,
    value: Any,
    name: str,
) -> DataArray:
    x = np.arange(0, x_length + 1, resolution) + x_shift
    y = np.arange(0, y_length + 1, resolution) + y_shift
    da = DataArray(
        np.full((x.size, y.size), value),
        coords={"x_dim": x, "y_dim": y},
        name=name,
    )
    da = da.sortby("y_dim", ascending=False)
    da = da.chunk({dim: size // 2 for dim, size in da.sizes.items()})
    da.attrs = {"foo": "foo", "timestamp": datetime.datetime.now().isoformat()}
    return da


@pytest.fixture
def input_dir(tmp_path: Path) -> str:
    length = 1_200

    path = tmp_path / "tiles"
    path.mkdir()
    counter = 0
    for x_shift in [0, 1_050]:
        for y_shift in [0, 900]:
            counter += 1
            datatree_dict = {}

            # Geometry
            da = create_tile_da(
                x_length=length,
                y_length=length,
                x_shift=x_shift,
                y_shift=y_shift,
                resolution=50,
                value=np.array(counter, dtype="uint8"),
                name="foo",
            )
            da = da.expand_dims(foo_dim=[1, 2])
            ds = da.to_dataset()
            ds["bar"] = da.mean(["x_dim", "y_dim"])
            datatree_dict["/conditions/geometry"] = ds

            for resolution in (1, 2, 6):
                da = create_tile_da(
                    x_length=length,
                    y_length=length,
                    x_shift=x_shift,
                    y_shift=y_shift,
                    resolution=resolution,
                    value=float(counter),
                    name="foo",
                )
                ds = da.to_dataset()
                datatree_dict[f"/measurements/reflectance/r{resolution}m"] = ds

            datasets = []
            for resolution in (1, 2, 6):
                da = create_tile_da(
                    x_length=length,
                    y_length=length,
                    x_shift=x_shift,
                    y_shift=y_shift,
                    resolution=resolution,
                    value=np.array(counter, dtype="uint8"),
                    name=f"foo_{resolution}m",
                )
                da = da.rename({dim: dim.replace("dim", f"{resolution}m") for dim in da.dims if isinstance(dim, str)})
                datasets.append(da.to_dataset())
            ds = xr.merge(datasets)
            datatree_dict["/quality"] = ds

            datatree_dict["/"] = Dataset(attrs={"foo": "foo", "timestamp": datetime.datetime.now().isoformat()})

            dt = DataTree.from_dict(datatree_dict)
            dt.to_zarr(path / f"tile_{counter:02d}.zarr")
    return str(path)


@pytest.fixture
def dt(monkeypatch: MonkeyPatch, input_dir: str) -> DataTree:
    monkeypatch.setitem(OPEN_DATASET_KWARGS, "drop_variables", ["bar"])
    return open_and_combine_tiles(input_dir)


@pytest.mark.unit
def test_merge_geometry(dt: DataTree) -> None:
    ds = dt["/conditions/geometry"]
    assert set(ds.variables) == {"x_dim", "foo", "y_dim", "foo_dim"}

    da = ds["foo"]
    assert da.sizes == {"foo_dim": 2, "x_dim": 46, "y_dim": 43}

    x_index = 23
    y_index = 21
    assert (da[:, :x_index, :y_index] == 1).all()
    assert (da[:, :x_index, y_index:] == 2).all()
    assert (da[:, x_index:, :y_index] == 3).all()
    assert (da[:, x_index:, y_index:] == 4).all()


@pytest.mark.unit
def test_merge_missing_tile(monkeypatch: MonkeyPatch, input_dir: str) -> None:
    monkeypatch.setitem(OPEN_DATASET_KWARGS, "drop_variables", ["bar"])
    shutil.rmtree(f"{input_dir}/tile_01.zarr")
    with pytest.raises(ValueError, match="hypercube"):
        open_and_combine_tiles(input_dir)

    dt = open_and_combine_tiles(input_dir, allow_missing_tiles=True)
    da = dt["/conditions/geometry"]["foo"]

    x_index = 23
    y_index = 21
    assert (da[:, :x_index, :y_index] == 0).all()
    assert (da[:, :x_index, y_index:] == 2).all()
    assert (da[:, x_index:, :y_index] == 3).all()
    assert (da[:, x_index:, y_index:] == 4).all()


@pytest.mark.unit
@pytest.mark.parametrize("resolution", (1, 2, 6))
def test_merge_resolution_separated(dt: DataTree, resolution: int) -> None:
    da = dt[f"/measurements/reflectance/r{resolution}m"]["foo"]

    x_index = da.sizes["x_dim"] // 2
    y_index = da.sizes["y_dim"] // 2
    assert (da[:x_index, :y_index] == 1).all()
    assert (da[:x_index, y_index:] == 2).all()
    assert (da[x_index:, :y_index] == 3).all()
    assert (da[x_index:, y_index:] == 4).all()

    assert (da["x_dim"].diff("x_dim") == resolution).all()
    assert (da["y_dim"].diff("y_dim") == resolution).all()


@pytest.mark.unit
@pytest.mark.parametrize("resolution", (1, 2, 6))
def test_merge_resolution_mixed(dt: DataTree, resolution: int) -> None:
    ds = dt["/quality"]
    assert ds.sizes == {"x_6m": 376, "y_6m": 351, "x_1m": 2251, "y_1m": 2101, "x_2m": 1126, "y_2m": 1051}

    da = ds[f"foo_{resolution}m"]
    x_dim = f"x_{resolution}m"
    y_dim = f"y_{resolution}m"
    x_index = da.sizes[x_dim] // 2
    y_index = da.sizes[y_dim] // 2
    assert (da[:x_index, :y_index] == 1).all()
    assert (da[:x_index, y_index:] == 2).all()
    assert (da[x_index:, :y_index] == 3).all()
    assert (da[x_index:, y_index:] == 4).all()

    assert (da[x_dim].diff(x_dim) == resolution).all()
    assert (da[y_dim].diff(y_dim) == resolution).all()


@pytest.mark.unit
def test_merge_attrs(dt: DataTree) -> None:
    assert dt["/"].attrs == {"foo": "foo"}
    assert dt["/conditions/geometry"]["foo"].attrs == {"foo": "foo"}


@pytest.mark.unit
def test_merge_sanity_check(monkeypatch: MonkeyPatch, input_dir: str, dt: DataTree) -> None:
    with pytest.raises(Exception):
        sanity_check(input_dir, dt)

    monkeypatch.setattr(merge, "INCONSISTENT_ATTRS", ["timestamp"])
    sanity_check(input_dir, dt)


@pytest.mark.unit
def test_merge_to_zarr(tmp_path: Path, dt: DataTree) -> None:
    path = tmp_path / "combined.zarr"
    dt.to_zarr(path)
    open_datatree(path, engine="zarr")
