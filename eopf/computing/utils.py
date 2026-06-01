#
# Copyright (C) 2026 CS Group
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
"""
dask_helpers.py

Utilities for processor implementation


"""

import ast
from collections.abc import Hashable
from typing import Any, Dict, List, Mapping, Optional, Tuple

import dask.array as da
import numpy as np
import xarray as xr
from xarray import DataTree

from eopf.computing import DataType, MappingAuxiliary, MappingDataType
from eopf.computing.abstract import EOProcessingUnit
from eopf.computing.breakpoint import eopf_breakpoint_decorator
from eopf.product.conveniences import init_datatree
from eopf.product.datatree_cpm_accessor import CPMProductAccessor  # noqa: F401


def image_generator(
    name: str = "",
    *,
    product_type: str = "FAKEONE",
    nb_var: int = 1,
    size_x: int = 500,
    size_y: int = 500,
    chunk_x: int = 125,
    chunk_y: int = 125,
    min_value: int = 0,
    max_value: int = 100,
    deep_level: int = 0,
    stac_properties: Mapping[str, Any] | None = None,
) -> DataTree:
    """
    Generate a DataTree product containing random dask-backed image variables.
    """
    product = init_datatree(name)
    product.cpm.product_type = product_type
    product.attrs["stac_discovery"]["datatake_type"] = "INS-NOBS"
    product.attrs["stac_discovery"]["properties"].update(
        {
            "product:type": product_type,
            "processing:version": "1.1.0",
            "start_datetime": "2021-01-01T01:01:01",
            "end_datetime": "2021-01-01T01:01:01",
            "platform": "S2B",
            "sat:relative_orbit": 128,
            "product:timeliness_category": "NR",
            "product:timeliness": "PT3H",
            "sat:absolute_orbit": 32936,
        },
    )
    if stac_properties is not None:
        product.attrs["stac_discovery"]["properties"].update(stac_properties)

    product["measurements/image"] = xr.Dataset()
    image_node = product["measurements/image"]
    dataset = image_node.ds or xr.Dataset()
    x_coord = da.arange(0, size_x, chunks=chunk_x)
    y_coord = da.arange(0, size_y, chunks=chunk_y)
    deep_level = max(0, int(deep_level))

    for index in range(nb_var):
        variable_name = f"b{index}"
        data = da.random.randint(
            min_value,
            max_value,
            size=(size_x, size_y),
            chunks=(chunk_x, chunk_y),
        )
        data_array = xr.DataArray(
            data,
            dims=("x", "y"),
            coords={"x": x_coord, "y": y_coord},
            attrs={
                "long_name": "truc",
                "short_name": variable_name,
                "dtype": "uint16",
            },
        )
        if deep_level > 0:
            group_path = "/".join(f"level_{level}" for level in range(deep_level))
            product[f"measurements/image/{group_path}/{variable_name}"] = xr.Dataset(
                {variable_name: data_array},
            )
            continue
        dataset = dataset.assign(
            {
                variable_name: data_array,
            },
        )

    image_node.ds = dataset
    return product


class EOExtractRoiUnit(EOProcessingUnit):
    """Processing unit responsible for extracting of the region of interest to be processed"""

    @classmethod
    def get_available_modes(cls) -> List[str]:
        return ["nominal", "passthrought"]

    @classmethod
    def get_default_mode(cls) -> str:
        return "nominal"

    @eopf_breakpoint_decorator(identifier="EOExtractRoiUnit")
    def run(
        self,
        inputs: MappingDataType,
        adfs: Optional[MappingAuxiliary] = None,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> MappingDataType:
        """
        Processing unit implementation method for ROI filtering.
        EOContainers are not allowed

        Parameters
        ----------
        inputs: Mapping[str, DataType]
            The products from which we want to extract the region of interest.
        adfs: Mapping[str,AuxiliaryDataFile]
            all the ADFs needed to process
        mode: mode to select
        kwargs: Any


        Returns
        -------
        MappingDataType
            containing the ROI processed
        """
        region: str = kwargs["region"]
        ref_variable: Optional[str] = kwargs.get("ref_variable", None)

        # return the ROI
        ret: dict[str, DataType] = {}
        for key, eoproduct in inputs.items():
            if not isinstance(eoproduct, DataTree):
                raise TypeError("Only DataTree allowed")
            ret[key] = eoproduct.cpm.subset(region=ast.literal_eval(region), reference=ref_variable)
        return ret


class EORechunkingUnit(EOProcessingUnit):
    """Processing unit responsible of re-chunking all EOProduct variables"""

    def run(
        self,
        inputs: MappingDataType,
        adfs: Optional[MappingAuxiliary] = None,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> MappingDataType:
        """
        Processing unit implementation method for the rechunking.
        Works inplace and modifies the input eoproducts

        Parameters
        ----------
        inputs: Mapping[str, DataTree]
            The product that is going to be re-chunked.

        adfs: Mapping[str,AuxiliaryDataFile]
            all the ADFs needed to process

        mode: mode to select

        chunks: Dict
            new chunks to be applied : {'rows':1000,'columns' : -1}
            -1 indicates the full size of the corresponding dimension.

        Returns
        -------
        Mapping[str, EOProduct|DataTree]
            rechunked inputs using the provided dimensions sizes
        """
        chunks: Dict[Hashable, int] = kwargs["chunks"]
        for eoproduct in inputs.values():
            if not isinstance(eoproduct, DataTree):
                raise TypeError("Only Datatree allowed on this ProcessingUnit")
            EORechunkingUnit.rechunk_all_variables(eoproduct, chunks)
        return inputs

    @staticmethod
    def rechunk_all_variables(
        node: DataTree,
        chunks: Dict[Hashable, int],
    ) -> None:
        """
        Rechunk all variables in all datasets of the DataTree.
        In-place.
        """

        for _, subnode in node.subtree_with_keys:
            ds = subnode.ds
            if ds is None:
                continue

            # Apply chunking per variable
            updated = {
                name: da.chunk({dim: chunks[dim] for dim in da.dims if dim in chunks})
                for name, da in ds.data_vars.items()
            }

            # Update only the chunked vars in place
            subnode.ds = ds.assign(updated)


class EOConstantUnit(EOProcessingUnit):
    """Add a constant variable in the product"""

    def run(
        self,
        inputs: MappingDataType,
        adfs: Optional[MappingAuxiliary] = None,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> MappingDataType:
        """
        Add a new variable with the given name to an EOProduct
        EOContainer are not allowed
        Parameters
        ----------
        inputs: Mapping[str, DataType]
            The product that is going to be modified.

        adfs: Mapping[str,AuxiliaryDataFile]
            all the ADFs needed to process

        mode: mode to select

        value: np.float64
            constant value of the new variable to add.

        variable_path: str
            path to the variable in the eoproduct

        variable_name: str
            name of the variable

        shape: Tuple[int,...]
            shape of the new variable

        Returns
        -------
        Mapping[str, EOProduct| EOContainer | DataTree]
            input with the new variable added
        """
        value: np.float64 = kwargs["value"]
        variable_path: str = kwargs["variable_path"]
        shape: Tuple[int, ...] = kwargs["shape"]
        return EOConstantUnit.add_constant_to_datatree(inputs, value, variable_path, shape)

    @staticmethod
    def add_constant_to_datatree(
        inputs: MappingDataType,
        value: np.float64,
        variable_path: str,
        shape: Tuple[int, ...],
    ) -> MappingDataType:
        """Add a constant DataArray at the given variable path in each input tree."""
        for tree in inputs.values():
            if not isinstance(tree, DataTree):
                raise TypeError("Only DataTree allowed on this ProcessingUnit")

            # Build the new DataArray
            arr = da.full(shape, value, dtype=np.float64)
            da_const = xr.DataArray(arr)

            # Insert it into the tree node
            #
            # DataTree allows assigning a *Dataset* at a path.
            # To insert a variable, wrap it in a dataset first.
            #
            tree[variable_path] = xr.Dataset({variable_path.split("/")[-1]: da_const})

        return inputs


class EODummyUnit(EOProcessingUnit):
    """Dummy unit that returns the inputs"""

    @eopf_breakpoint_decorator(
        identifier="dummy",
        description="Dummy breakpoint for tutorial purpose",
        filename_prefix="Dummy_",
    )
    def run(
        self,
        inputs: MappingDataType,
        adfs: Optional[MappingAuxiliary] = None,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> MappingDataType:
        """
        Parameters
        -----------------
        inputs: MappingDataType
            The product that is going to be modified.
        adfs: Optional[MappingAuxiliary]
            all the ADFs needed to process
        mode: mode to select
        kwargs: Any

        Returns
        -------
        Mapping[str, DataType]
            inputs
        """
        return inputs
