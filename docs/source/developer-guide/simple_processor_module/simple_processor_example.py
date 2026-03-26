#
# Copyright (C) 2025 ESA
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from __future__ import annotations

import os
import os.path as osp
from collections.abc import Mapping
from typing import Any

import dask.array as da
import numpy as np
import xarray as xr
from xarray import DataTree

from eopf.computing import AuxiliaryDataFile, MappingAuxiliary, MappingDataType
from eopf.computing.abstract import EOProcessingUnit
from eopf.logging import EOLogging


def copy_attrs(source: Any) -> Any:
    """Deep-copy mapping/list containers, keep leaves by reference."""
    if isinstance(source, Mapping):
        return {k: copy_attrs(v) for k, v in source.items()}
    if isinstance(source, list):
        return [copy_attrs(v) for v in source]
    return source


def copy_variable(
    source: xr.DataArray,
    target: xr.Dataset,
    name: str | None = None,
) -> xr.DataArray:
    """
    Copy a DataArray into another Dataset without copying underlying data.
    """
    target_name = name or source.name
    if target_name is None:
        raise ValueError("Variable name cannot be None")

    target[target_name] = xr.DataArray(
        source.data,
        dims=source.dims,
        coords=source.coords,
        attrs=copy_attrs(source.attrs),
        name=target_name,
    )
    return target[target_name]


def copy_group(source: DataTree, name: str | None = None) -> DataTree:
    """
    Copy a DataTree subtree.
    """
    return DataTree.from_dict(
        {
            path: (
                None
                if node.ds is None
                else node.ds.copy(deep=False).assign_attrs(copy_attrs(node.attrs))
            )
            for path, node in source.subtree_with_keys
        },
        name=name or source.name,
    )


def sum_of_two(sensor1: np.ndarray, sensor2: np.ndarray) -> np.ndarray:
    """Very basic processing example."""
    return sensor1 + sensor2


class RechunkingUnit(EOProcessingUnit):
    """Processing unit responsible for rechunking all DataTree variables."""

    def run(
        self,
        inputs: MappingDataType,
        adfs: dict[str, AuxiliaryDataFile] | None = None,
        **kwargs: Any,
    ) -> dict[str, DataTree]:
        try:
            datatree = inputs["l1"]
            chunks = kwargs["chunks"]
        except KeyError as exc:
            raise TypeError(f"Missing parameter: {exc}") from exc

        return {"l1_rechunked": self.rechunk_all_variables(datatree, chunks)}

    def rechunk_all_variables(self, tree: DataTree, chunks: dict[str, int]) -> DataTree:
        """
        Rechunk all datasets in a DataTree on matching dimensions.
        """
        out = tree.copy(deep=False)

        for path, node in tree.subtree_with_keys:
            if node.ds is None or not node.ds.data_vars:
                continue

            used_chunks = {dim: chunk for dim, chunk in chunks.items() if dim in node.ds.dims}
            if used_chunks:
                out[path] = node.ds.chunk(used_chunks)

        return out


class ProcessVariablesUnit(EOProcessingUnit):
    """Processing unit responsible for computing on two variables."""

    def run(
        self,
        inputs: MappingDataType,
        adfs: dict[str, AuxiliaryDataFile] | None = None,
        **kwargs: Any,
    ) -> dict[str, DataTree]:
        try:
            my_tree = inputs["l1_rechunked"]
        except KeyError as exc:
            raise TypeError(f"Missing parameter: {exc}") from exc

        image_ds = my_tree["measurements/image"].ds
        if image_ds is None:
            raise ValueError("Missing dataset at 'measurements/image'")

        sensor1 = image_ds["sensor1"]
        sensor2 = image_ds["sensor2"]

        final_data = da.map_blocks(
            sum_of_two,
            sensor1.data,
            sensor2.data,
            dtype=np.int16,
        )

        result = DataTree.from_dict(
            {
                "/": xr.Dataset(),
                "/measurements": xr.Dataset(),
                "/measurements/image": xr.Dataset(),
                "/coordinates": xr.Dataset(),
            },
            name="my_eoproduct_after_processvariable_unit",
        )

        result_image_ds = result["measurements/image"].ds
        if result_image_ds is None:
            raise RuntimeError("Unexpected empty dataset at 'measurements/image'")

        copy_variable(sensor1, result_image_ds, name="sensor1")
        copy_variable(sensor2, result_image_ds, name="sensor2")

        result_image_ds["final_sensor"] = xr.DataArray(
            final_data,
            dims=sensor1.dims,
            coords=sensor1.coords,
            attrs={"description": "sum of sensor1 and sensor2"},
            name="final_sensor",
        )

        return {"l1_sum_data": result}


class MyNewProcessor(EOProcessingUnit):
    def __init__(self) -> None:
        super().__init__()
        self._log = EOLogging().get_logger(name="proto_s3_olci")

    def run(
        self,
        inputs: MappingDataType,
        adfs: MappingAuxiliary | None = None,
        mode: str | None = None,
        **kwargs: Any,
    ) -> MappingDataType:
        try:
            _ = inputs["l1"]
            chunks = kwargs["chunks"]
            _context = kwargs.get("context", {})
        except KeyError as exc:
            raise TypeError(f"Missing parameter: {exc}") from exc

        rechunking_unit = RechunkingUnit()
        rechunked_data = rechunking_unit.run(inputs=inputs, adfs=None, chunks=chunks)

        process_variable_unit = ProcessVariablesUnit()
        return process_variable_unit.run(inputs=rechunked_data)


# -----------------------------------------------------------------------------
# Create a new DataTree product
# -----------------------------------------------------------------------------

name = "eoproduct"

new_eoproduct = DataTree.from_dict(
    {
        "/": xr.Dataset(),
        "/measurements": xr.Dataset(),
        "/measurements/image": xr.Dataset(
            data_vars={
                "oa1_radiance": xr.DataArray(
                    da.from_array(np.random.randint(0, 65535, (1024, 1024))),
                    dims=("dim_0", "dim_1"),
                ),
                "sensor1": xr.DataArray(
                    da.from_array(np.random.randint(0, 100, (1024, 1024))),
                    dims=("dim_0", "dim_1"),
                ),
                "sensor2": xr.DataArray(
                    da.from_array(np.random.randint(0, 100, (1024, 1024))),
                    dims=("dim_0", "dim_1"),
                ),
            },
        ),
        "/measurements/orphans": xr.Dataset(
            data_vars={
                "orphans_oa01_radiance": xr.DataArray(
                    da.from_array(np.random.randint(0, 65535, (1024, 1024))),
                    dims=("dim_0", "dim_1"),
                ),
            },
        ),
        "/coordinates": xr.Dataset(),
    },
    name=name,
)

# -----------------------------------------------------------------------------
# Write on disk in Zarr format
# -----------------------------------------------------------------------------

path_to_write_your_product = osp.abspath(os.path.join(os.getcwd(), "docs", "build"))
os.makedirs(path_to_write_your_product, exist_ok=True)

output_path = osp.join(path_to_write_your_product, "new_zarr_product.zarr")
new_eoproduct.to_zarr(output_path, mode="w")

# -----------------------------------------------------------------------------
# Instantiate and run the processor
# -----------------------------------------------------------------------------

processor = MyNewProcessor()
final_product = processor.run(
    inputs={"l1": new_eoproduct},
    adfs=None,
    chunks={"dim_0": 10, "dim_1": -1},
)
