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
"""

sentineltoolbox_bindings.py

Allows interaction between the sentineltoolbox pypi package and the mappings
"""

import copy
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Type

import xarray as xr
from overrides import overrides

from eopf import EOContainer, EOLogging, EOProduct
from eopf.common.file_utils import AnyPath
from eopf.store.mapping_manager import EOPFAbstractMappingManager
from eopf.store.s2converters.convert_s02msi_l1ab_safe import S02MSIL1ABProductConversion
from eopf.store.s2converters.convert_s02msi_tile_safe import (
    open_s2msi_tile_safe_product,
)
from eopf.store.safe import EOSafeInit

# mypy: disable-error-code="union-attr"


def recursive_update(
    d1: dict[Any, Any],
    d2: dict[Any, Any],
    mode_for_dict: str = "merge",
    mode_for_list: str = "replace",
    mode_for_set: str = "replace",
) -> None:
    """
    Recursively updates dictionary `d1` with values from `d2`,
    allowing separate modes for handling dictionaries, lists, and sets.

    Arguments:
    - d1: The destination dictionary to update.
    - d2: The source dictionary to update from.
    - mode_for_dict: The update mode for dictionaries (default: "replace"):

        * "replace": Overwrite existing keys.
        * "add": Add only new keys.
        * "merge": Recursively merge keys.

    - mode_for_list: The update mode for lists (default: "replace"):

        * "replace": Overwrite existing lists.
        * "merge": Concatenate lists.

    - mode_for_set: The update mode for sets (default: "replace"):

        * "replace": Overwrite existing sets.
        * "merge": Union of sets.

    Returns:
    - The updated dictionary `d1`.
    """

    def update_dict(k: str, v: dict[Any, Any]) -> None:
        if mode_for_dict == "merge":
            recursive_update(d1[k], v, mode_for_dict, mode_for_list, mode_for_set)
        elif mode_for_dict == "replace":
            d1[k] = copy.deepcopy(v)
        # "add" mode does nothing if key exists

    def update_list(k: str, v: List[Any]) -> None:
        if mode_for_list == "merge":
            d1[k].extend(v)
        elif mode_for_list == "replace":
            d1[k] = copy.deepcopy(v)

    def update_set(k: str, v: Set[Any]) -> None:
        if mode_for_set == "merge":
            d1[k].update(v)
        elif mode_for_set == "replace":
            d1[k] = copy.deepcopy(v)

    def update_default(k: str, v: Any) -> None:
        if not isinstance(d1[k], (dict, list, set)):
            d1[k] = copy.deepcopy(v)
        # incompatible types: do nothing

    strategy: Dict[Tuple[Type[Any], Type[Any]], Callable[[Any, Any], None]] = {
        (dict, dict): update_dict,
        (list, list): update_list,
        (set, set): update_set,
    }

    for key, value in d2.items():
        if key not in d1:
            d1[key] = copy.deepcopy(value)
            continue

        value_type = type(value)
        d1_type = type(d1[key])
        handler = strategy.get((value_type, d1_type), update_default)
        handler(key, value)


def decode_datasets(dtree: xr.DataTree) -> None:
    for ds_path, ds in dtree.to_dict().items():
        try:
            dtree[ds_path] = xr.decode_cf(ds)
        except ValueError:
            pass


class SentinelToolBoxSafeInit(EOSafeInit):
    """
    Bind the sentinel toolbox converter to the SafeStore

    .. code-block:: JSON

            "init_function": {
                   "module" : "eopf.store.sentineltoolbox_bindings",
                   "class" : "SentinelToolBoxSafeInit"
            },

    """

    def init_container(
        self,
        url: AnyPath,
        name: str,
        attrs: Dict[str, Any],
        product_type: str,
        processing_version: str,
        mapping: Optional[dict[str, Any]],
        mapping_manager: EOPFAbstractMappingManager,
        **eop_kwargs: Any,
    ) -> EOContainer:
        raise NotImplementedError("Container mode not implement in this init class")

    @overrides
    def init_product(
        self,
        url: AnyPath,
        name: str,
        attrs: Dict[str, Any],
        product_type: str,
        processing_version: str,
        mapping: Optional[dict[str, Any]],
        mapping_manager: EOPFAbstractMappingManager,
        metadata_only: bool = False,
        **eop_kwargs: Any,
    ) -> EOProduct:
        if metadata_only:
            return EOProduct(name, attrs=attrs)
        if product_type in ("S02MSIL1A", "S02MSIL1B", "S02MSIL1C", "S02MSIL2A"):
            if product_type in ("S02MSIL1A", "S02MSIL1B"):
                convertor_l1ab = S02MSIL1ABProductConversion(
                    safe_product_path=Path(url.path),
                    product_level=product_type[-3:],  # type: ignore
                )  # , output_product_type = "DataTree")
                # you can pass args:
                # detector_ids=("d01", ...), band_names=("b01", ...) to limit to some detectors/bands
                dtree = convertor_l1ab.convert_s2msi_l1_safe_product()
            elif product_type in ("S02MSIL1C", "S02MSIL2A"):
                # these converters do not decode data by default because it was used to convert safe to zarr
                # and in memory datatree was not used. So it was useless to decode then encode data

                dtree = open_s2msi_tile_safe_product(Path(url.path), product_level=product_type[-3:])

                # In CPM, EOSafeStore can be used to open safe path and manipulate EOProduct directly after
                # so we need to support this case by explicitly decoding variables
                # TODO: call next line only if eopf conf mask_and_scale=True
                decode_datasets(dtree)

            else:
                raise NotImplementedError(product_type)

            # Update dtree attrs (metadata) with values coming from mappings.
            # that means that every change done in mapping is directly visible in final product
            # that approach allow to migrate (if necessary) metadata extraction to mapping progressively
            # and transparently for user
            recursive_update(dtree.attrs, attrs)
        else:
            # load sentineltoolbox only if required
            from sentineltoolbox import eopf_interface

            logger = EOLogging().get_logger("eopf.store.sentineltoolbox")
            logger.info(f"Using sentineltoolbox to load {url}")
            dtree = eopf_interface.convert_safe_to_datatree(url, product_type=product_type, attrs=attrs, name=name)

        return EOProduct.from_datatree(dtree)
