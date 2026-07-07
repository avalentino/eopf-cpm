#
# Copyright 2026 CS - SOPRA STERIA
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
from typing import Any, Dict, List, Mapping, Optional, Tuple, cast

import dask.array as da
import numpy as np
import xarray as xr
from numpy.fft import fft2
from scipy.ndimage import median_filter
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


class EOImageGeneratorUnit(EOProcessingUnit):
    """Generate synthetic image products for triggering and processing tests."""

    PROCESSOR_NAME = "EOImageGeneratorUnit"
    PROCESSOR_CONTRACT = False

    @eopf_breakpoint_decorator(identifier="eo_image_generator")
    def run(
        self,
        inputs: MappingDataType,
        adfs: Optional[MappingAuxiliary] = None,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> MappingDataType:
        image_kwargs = {
            "nb_var": kwargs.get("nb_var", 12),
            "size_x": kwargs.get("size_x", 500),
            "size_y": kwargs.get("size_y", 500),
            "chunk_x": kwargs.get("chunk_x", 125),
            "chunk_y": kwargs.get("chunk_y", 125),
            "min_value": kwargs.get("min_value", 0),
            "max_value": kwargs.get("max_value", 100),
            "deep_level": kwargs.get("deep_level", 0),
        }
        multi_image_kwargs = {
            **image_kwargs,
            "nb_var": kwargs.get("multi_nb_var", kwargs.get("nb_var", 1)),
        }

        return {
            "out": image_generator("", **image_kwargs),
            "multi1": image_generator(
                "multi1",
                **multi_image_kwargs,
                stac_properties={"start_datetime": "2021-01-01T01:01:02"},
            ),
            "multi2": image_generator("multi2", **multi_image_kwargs),
        }

    @classmethod
    def get_mandatory_input_list(
        cls,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> list[str]:
        return []


def _dask_image_functions() -> tuple[Any, Any, Any, Any]:
    """Import optional dask-image functions used by the heavy synthetic processor."""
    try:
        from dask_image.ndfilters import gaussian_filter, sobel
        from dask_image.ndinterp import rotate
        from dask_image.ndmorph import binary_opening
    except ImportError as exc:  # pragma: no cover - depends on optional environment
        raise ImportError(
            "EOHeavyProcessingUnit full_image_ops=True requires the dask-image package.",
        ) from exc
    return gaussian_filter, sobel, rotate, binary_opening


def _compute_threshold_mask(
    block: np.ndarray[Any, np.dtype[Any]],
    threshold: int = 75,
) -> np.ndarray[Any, np.dtype[np.uint8]]:
    return (block > threshold).astype(np.uint8) * 255


def _compute_fft_magnitude(block: np.ndarray[Any, np.dtype[Any]]) -> np.ndarray[Any, np.dtype[Any]]:
    return np.abs(fft2(block))


def _median_denoise(block: np.ndarray[Any, np.dtype[Any]]) -> np.ndarray[Any, np.dtype[Any]]:
    return median_filter(block, size=3)


def _normalize_uint8(block: np.ndarray[Any, np.dtype[Any]]) -> np.ndarray[Any, np.dtype[np.uint8]]:
    mn = block.min()
    mx = block.max()
    if mx == mn:
        return np.zeros_like(block, dtype=np.uint8)
    return ((block - mn) / (mx - mn) * 255).astype(np.uint8)


def _image_variable_items(image_group: DataTree) -> list[tuple[str, str, xr.DataArray]]:
    """Return image variables from a flat or nested synthetic image group."""
    items: list[tuple[str, str, xr.DataArray]] = []
    for node in image_group.subtree:
        if node.ds is None:
            continue
        for var_name, var_dataarray in node.ds.data_vars.items():
            if not isinstance(var_name, str) or not var_name.startswith("b"):
                continue
            relative_group = node.path.removeprefix(image_group.path).strip("/")
            if relative_group == var_name:
                relative_group = ""
            elif relative_group.endswith(f"/{var_name}"):
                relative_group = relative_group.removesuffix(f"/{var_name}")
            items.append((relative_group, var_name, var_dataarray))
    return items


def _nested_output_group(base_group: str, relative_group: str, variable_name: str, suffix: str) -> str:
    """Return the output group path for a flat or nested synthetic variable."""
    if not relative_group:
        return f"{base_group}/{suffix}"
    return f"{base_group}/{relative_group}/{variable_name}/{suffix}"


class EOHeavyProcessingUnit(EOProcessingUnit):
    """Apply synthetic Dask-backed image operations to generated products."""

    PROCESSOR_NAME = "EOHeavyProcessingUnit"
    PROCESSOR_CONTRACT = False

    def run(
        self,
        inputs: MappingDataType,
        adfs: Optional[MappingAuxiliary] = None,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> MappingDataType:
        inp = cast(DataTree, inputs["in"])
        full_image_ops = bool(kwargs.get("full_image_ops", False))

        try:
            band_group = cast(DataTree, inp["measurements/image"])
        except KeyError:
            raise KeyError("Input does not contain /measurements/image") from None

        output = DataTree(name="output")
        output.attrs = dict(inp.attrs)

        edges_vars: dict[str, xr.DataArray] = {}
        fft_vars: dict[str, xr.DataArray] = {}
        denoised_vars: dict[str, xr.DataArray] = {}
        mask_vars: dict[str, xr.DataArray] = {}
        nested_outputs: dict[str, dict[str, xr.DataArray]] = {}

        for relative_group, var_name, var_dataarray in _image_variable_items(band_group):
            xda = var_dataarray
            coords = xda.coords
            dims = xda.dims
            data = xda.data.astype(np.float32)

            if full_image_ops:
                gaussian_filter, sobel, rotate, binary_opening = _dask_image_functions()
                smoothed = gaussian_filter(data, sigma=1)
                mask = smoothed.map_blocks(_compute_threshold_mask, dtype=np.uint8)
                opened_mask = binary_opening(mask, structure=np.ones((3, 3)))
                transformed = rotate(smoothed, angle=30, reshape=False, mode="nearest")
                edges = sobel(transformed).map_blocks(_normalize_uint8, dtype=np.uint8)
                fft_mag = transformed.map_blocks(_compute_fft_magnitude, dtype=np.float32)
                denoised = transformed.map_blocks(_median_denoise, dtype=np.float32)
                denoised = denoised.map_blocks(_normalize_uint8, dtype=np.uint8)
            else:
                opened_mask = (data > 75).astype(np.uint8) * 255
                edges = opened_mask
                fft_mag = data
                denoised = data.astype(np.uint8)

            edges_vars[f"edges_{var_name}"] = xr.DataArray(
                edges,
                dims=dims,
                coords=coords,
                attrs={"long_name": "truc", "short_name": f"edges_{var_name}", "dtype": "uint16"},
            )
            fft_vars[f"fft_{var_name}"] = xr.DataArray(
                fft_mag,
                dims=dims,
                coords=coords,
                attrs={"long_name": "truc", "short_name": f"fft_{var_name}", "dtype": "uint16"},
            )
            denoised_vars[f"denoised_{var_name}"] = xr.DataArray(
                denoised,
                dims=dims,
                coords=coords,
                attrs={"long_name": "truc", "short_name": f"denoised_{var_name}", "dtype": "uint16"},
            )
            mask_vars[f"mask_{var_name}"] = xr.DataArray(
                opened_mask,
                dims=dims,
                coords=coords,
                attrs={"long_name": "truc", "short_name": f"mask_{var_name}", "dtype": "uint16"},
            )

            if relative_group:
                nested_outputs[_nested_output_group("measurements/image", relative_group, var_name, "edges")] = {
                    f"edges_{var_name}": edges_vars.pop(f"edges_{var_name}"),
                }
                nested_outputs[_nested_output_group("measurements/image", relative_group, var_name, "fft")] = {
                    f"fft_{var_name}": fft_vars.pop(f"fft_{var_name}"),
                }
                nested_outputs[_nested_output_group("measurements/image", relative_group, var_name, "denoised")] = {
                    f"denoised_{var_name}": denoised_vars.pop(f"denoised_{var_name}"),
                }
                nested_outputs[_nested_output_group("conditions", relative_group, var_name, "mask")] = {
                    f"mask_{var_name}": mask_vars.pop(f"mask_{var_name}"),
                }

        if nested_outputs:
            for group_path, variables in nested_outputs.items():
                output[group_path] = DataTree(
                    dataset=xr.Dataset(variables),
                    name=group_path.rsplit("/", maxsplit=1)[-1],
                )
        else:
            output["measurements/image/edges"] = DataTree(dataset=xr.Dataset(edges_vars), name="edges")
            output["measurements/image/fft"] = DataTree(dataset=xr.Dataset(fft_vars), name="fft")
            output["measurements/image/denoised"] = DataTree(dataset=xr.Dataset(denoised_vars), name="denoised")
            output["conditions/mask"] = DataTree(dataset=xr.Dataset(mask_vars), name="mask")

        return {"out": output}

    @classmethod
    def get_mandatory_input_list(
        cls,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> list[str]:
        return ["in"]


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
