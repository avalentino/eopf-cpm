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
import collections
import os
import os.path as osp
from typing import Any, Dict, Optional

import dask.array as da
import numpy as np
from xarray.core.datatree import DataTree

import eopf.common.constants
from eopf.computing.abstract import (
    AuxiliaryDataFile,
    EOProcessingUnit,
    MappingAuxiliary,
    MappingDataType,
)
from eopf.logging import EOLogging

# EOPF libraries
from eopf.product.eo_product import EOGroup, EOProduct
from eopf.product.eo_variable import EOVariable

# The first thing to do is importing the desired Store
from eopf.store.datatree_store import EODataTreeStore


def copy_variable(source: EOVariable, target: "EOGroup", name: Optional[str] = None) -> EOVariable:
    """
    Copies a variable into a group of a different product without duplicating data or attributes.

    Parameters
    ----------
    source: EOVariable
        the variable to copy, part of a source EOProduct
    target: EOGroup
        the group to place the new EOVariable into, part of a target EOProduct
    Returns
    -------
    EOVariable
        the variable of the target product just added
    """
    var_copy = EOVariable(name or source.name, source.data, attrs=source.attrs, dims=source.dims)  # avoids data dupli.
    target[name or source.name] = var_copy

    return var_copy


def copy_group(source: "EOGroup", target: "EOGroup", name: Optional[str] = None) -> "EOGroup":
    """
    Copies a group into a different product, without duplicating the data or attributes.

    Parameters
    ----------
    source: EOGroup
        the group to copy, part of a source EOProduct
    target: EOGroup
        the product or group to place the new EOGroup into, part of a target EOProduct
    name: str
        optional name of the target group, overwrites source.name as group name for target if provided
    Returns
    -------
    EOGroup
        the group of the target product just added
    """
    group_copy = EOGroup(name or source.name, attrs=copy_attrs(source.attrs), dims=source.dims)
    target[name or source.name] = group_copy
    for n, g in source.groups:
        copy_group(g, group_copy, n)
    for n, v in source.variables:
        copy_variable(v, group_copy, n)
    return group_copy


def copy_attrs(source: Any) -> Any:
    """
    Deep-copies an attribute tree (but not the leaves) and returns the copy.

    Parameters
    ----------
    source: Any
        either a dict or a list or a leaf of the attribute tree
    Returns
    -------
    Any
        a copy of the dict or just a reference to the value.
    """
    if isinstance(source, collections.abc.Mapping):
        target = {}
        for k in source:
            target[k] = copy_attrs(source[k])
        return target
    if isinstance(source, list):
        return [copy_attrs(i) for i in source]
    return source


# Implementation of the processing function
def sum_of_two(sensor1: np.ndarray, sensor2: np.ndarray) -> np.ndarray:  # type: ignore
    """
    Here we implement avery basic computation as an example: both sensor values are added together
    """
    result = sensor1 + sensor2
    return result


# Implementation of the processing units
class RechunkingUnit(EOProcessingUnit):
    """Processing unit responsible of re-chunking all EOProduct variables"""

    def run(
        self,
        inputs: dict[str, EOProduct | DataTree],
        adfs: Optional[dict[str, AuxiliaryDataFile]] = None,
        **kwargs: Any,
    ) -> dict[str, EOProduct | DataTree]:
        try:
            eoproduct = inputs["l1"]
            chunks = kwargs.get("chunks", None)

        except KeyError as e:
            raise TypeError(f"Missing parameter: {e}")

        return {"l1_rechunked": self.rechunk_all_variables(eoproduct, chunks)}

    def rechunk_all_variables(self, my_eoproduct: EOProduct, chunks: Dict) -> EOProduct:  # type: ignore
        """
        re-chunk all variables of a given EOProduct using the new dimensions provided within chunks dict.
        """
        # loop over all groups of the eocontainer
        for _, group in my_eoproduct.groups:
            # do the same thing for all sub-groups
            self.rechunk_all_variables(group, chunks)
            # re-chunk all concerned variables
            for _, var in group.variables:
                new_chunks = {}
                for dim, chunk in chunks.items():
                    if dim in var.dims:
                        new_chunks[dim] = chunk
                # re-chunk the variable
                if len(new_chunks) > 0:
                    var.chunk(new_chunks)

        return my_eoproduct


class ProcessVariablesUnit(EOProcessingUnit):
    """
    Processing unit responsible of perform a computation on two EOVariables
    """

    def run(
        self,
        inputs: dict[str, EOProduct | DataTree],
        adfs: Optional[dict[str, AuxiliaryDataFile]] = None,
        **kwargs: Any,
    ) -> dict[str, EOProduct | DataTree]:
        try:
            my_eoproduct = inputs["l1_rechunked"]

        except KeyError as e:
            raise TypeError(f"Missing parameter: {e}")

        # Get the variables we want to use for the computation
        sensor1_data = my_eoproduct.measurements.image.sensor1.data.data
        sensor2_data = my_eoproduct.measurements.image.sensor2.data.data

        # Instanciate your processing step

        final_data = da.map_blocks(
            sum_of_two,
            sensor1_data,
            sensor2_data,
            dtype=np.dtype("int16"),
        ).compute()
        # Creation of the output product for this processing unit
        result = EOProduct("my_eoproduct_after_processvariable_unit")

        measurements = result["measurements"] = EOGroup()  # noqa
        image = result["measurements/image"] = EOGroup()
        coordinates = result["coordinates"] = EOGroup()  # noqa

        # Copy measurements from sensor1 and sensor2
        copy_variable(my_eoproduct.measurements.image.sensor1, image, name="sensor1")  # type: ignore
        copy_variable(my_eoproduct.measurements.image.sensor2, image, name="sensor2")  # type: ignore

        # Add a new variable for the new processed data
        result.measurements.image["final_sensor"] = EOVariable("", data=final_data)

        return {"l1_sum_data": result}


# Implementation of the processor
class MyNewProcessor(EOProcessingUnit):
    def __init__(self):
        # Get a logger from your logging configuration
        super().__init__()
        self._log = EOLogging().get_logger(name="proto_s3_olci")

    def run(
        self,
        inputs: MappingDataType,
        adfs: Optional[MappingAuxiliary] = None,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> MappingDataType:
        try:
            new_eoproduct = inputs["l1"]  # noqa
            chunks = kwargs.get("chunks", None)
            context = kwargs.get("context", {})  # noqa

        except KeyError as e:
            raise TypeError(f"Missing parameter: {e}")

        # Processing unit 1: we apply a data rechunking
        rechunking_unit = RechunkingUnit()
        rechunked_data = rechunking_unit.run(inputs=inputs, adfs=None, chunks=chunks)

        # Processing unit 2: Add two EOVariables together
        process_variable_unit = ProcessVariablesUnit()
        final_data = process_variable_unit.run(inputs=rechunked_data)
        return final_data


# Create a new EOProduct
# Create an EOProduct and give it a name
name = "eoproduct.zarr"
# Create product, strict will create all mandatory group for a valid EOProduct according to the PDFS
new_eoproduct = EOProduct(name=name, strict=True)

# Add variable inside the group(s)
new_eoproduct["measurements/image/oa1_radiance"] = EOVariable(
    "oa1_radiance",
    data=da.from_array(np.random.randint(0, 65535, (1024, 1024))),
)
new_eoproduct["measurements/orphans/orphans_oa01_radiance"] = EOVariable(
    "orphans_oa01_radiance",
    data=da.from_array(np.random.randint(0, 65535, (1024, 1024))),
)

# Create two  EOvariables (Dask arrays) that will be used inside the processor
new_eoproduct["measurements/image/sensor1"] = EOVariable(
    "sensor1",
    data=da.from_array(np.random.randint(0, 100, (1024, 1024))),
)
new_eoproduct["measurements/image/sensor2"] = EOVariable(
    "sensor2",
    data=da.from_array(np.random.randint(0, 100, (1024, 1024))),
)

# Check if your new product is valid (it should be the case if it contains the necessary groups)
new_eoproduct.is_valid()

# Write the input product on disk on zarr format
# EDIT THE FOLLOWING PATH
PATH_TO_WRITE_YOUR_PRODUCT = osp.abspath(os.path.join(os.getcwd(), "docs", "build"))
os.makedirs(PATH_TO_WRITE_YOUR_PRODUCT, exist_ok=True)
# write an EOProduct in zarr format
# Edit url with an existing path to make it work
# Edit the opening mode
with EODataTreeStore(url=PATH_TO_WRITE_YOUR_PRODUCT).open(mode=eopf.common.constants.OpeningMode.CREATE) as st:
    st["new_zarr_product"] = new_eoproduct

# Instantiate and run your new processor
processor = MyNewProcessor()
chunks = {"dim_0": 10, "dim_1": -1}
final_product = processor.run(inputs={"l1": new_eoproduct}, adfs=None, chunks={"dim_0": 10, "dim_1": -1})
