import ast
import os
import pathlib
import re
import tempfile
from collections.abc import MutableMapping
from typing import (
    Any,
    Callable,
    Dict,
    Hashable,
    Iterator,
    List,
    Literal,
    MutableMapping,
    Optional,
    Sequence,
    Tuple,
    Union,
)

import fsspec

# Warning : do not remove this is the factory registry mecanism
from eopf.accessor import EOAccessorFactory
from eopf.accessor.abstract import AccessorStatus, EOAccessor
from eopf.accessor.safe_accessor import SafeHierarchy
from eopf.common import env_utils, file_utils
from eopf.common.file_utils import AnyPath
from eopf.exceptions import StoreNotOpenError
from eopf.exceptions.errors import (
    EOSafeStoreInvalidPathError,
    EOStoreInvalidRequestError,
    EOStoreProductAlreadyExistsError,
    MappingAccessorNotFoundError,
    MappingConfigurationError,
)
from eopf.logging import EOLogging
from eopf.product import EOGroup, EOProduct, EOVariable
from eopf.product.eo_object import EOObject
from eopf.product.utils import (
    join_eo_path_optional,
    partition_eo_path,
    transformation_astype,
    transformation_attributes,
    transformation_dimensions,
    transformation_expand_dims,
    transformation_pack_bits,
    transformation_squeeze,
    transformation_sub_array,
    transformation_transpose,
    upsplit_eo_path,
)
from eopf.store.abstract import EOProductStore, StorageStatus
from eopf.store.store_factory import EOStoreFactory

from ..common.constants import OpeningMode
from ..common.fsspec_utils import fs_match_path
from ..common.functions_utils import nested_apply
from ..common.path_utils import regex_path_append
from ..product.eo_object import EOObject
from .mapping_factory import EOMappingFactory


@EOStoreFactory.register_store("safe2")
class EOSafeStore2(EOProductStore):
    DEFAULT_PARAMETERS_TRANSFORMATIONS_LIST: list[tuple[str, Callable[[EOObject, Any], EOObject]]] = [
        ("attributes", transformation_attributes),
        ("sub_array", transformation_sub_array),
        ("pack_bits", transformation_pack_bits),
        ("transpose", transformation_transpose),
        ("squeeze", transformation_squeeze),
        ("astype", transformation_astype),
        ("dimensions", transformation_dimensions),  # dimensions should be after dimension dependant tranfo
    ]
    DEFAULT_REVERSE_PARAMETERS_TRANSFORMATIONS_LIST: list[tuple[str, Callable[["EOObject", Any], "EOObject"]]] = [
        ("transpose", transformation_transpose),
        ("expand_dims", transformation_expand_dims),
        ("dimensions", transformation_dimensions),  # dimensions should be after dimension dependant tranfo
    ]

    def __init__(self, url: str, *args: Any, **kwargs: Any) -> None:
        self.url = AnyPath(url)

    def _is_coord(self, eov_dims: list[str], coord_dims: list[str]) -> bool:
        for coord_dim in coord_dims:
            if coord_dim not in eov_dims:
                return False

        return True

    def _eov_assign_coords(self, eov: EOVariable) -> EOVariable:
        coords_dict = dict()

        for coord_description in self.coords_var_list:
            # this should be changed, as attributes should be under parameters not directly under the eovar_description
            if "attributes" in coord_description:
                coord_dims = coord_description["attributes"]["dimensions"].split(" ")
            else:
                coord_dims = coord_description["parameters"]["attributes"]["dimensions"].split(" ")
            if self._is_coord(eov.dims, coord_dims):
                coord_name = coord_description["short_name"]
                coord = self._get_eovar(coord_description)
                if coord is not None:
                    coords_dict[coord_name] = (coord.dims, coord.data)

        data_with_coord = eov._data.assign_coords(coords_dict)

        return eov._init_similar(data_with_coord)

    def _get_eovar(self, var_description: Dict[str, Any]) -> Optional["EOObject"]:
        _, var_path = var_description["source_path"].split(":")
        accessor = var_description["accessor"]

        try:
            if accessor._status == AccessorStatus.CLOSE:
                accessor.open()
            eov = accessor[var_path]
            accessor.close()
        except (FileNotFoundError, KeyError) as err:
            if "is_optional" in var_description and var_description["is_optional"] is True:
                return None
            else:
                raise err

        # temporary to be removed after moving the attrs in parameters
        if "attributes" in var_description:
            attrs = var_description.pop("attributes")
            var_description["parameters"]["attributes"] = attrs

        if "parameters" in var_description:
            for parameter_name, parameter_transformation in self.DEFAULT_PARAMETERS_TRANSFORMATIONS_LIST:
                try:
                    if parameter_name in var_description["parameters"]:
                        if "eopf" in var_description["parameters"][parameter_name]:
                            transformation_parameters = var_description["parameters"][parameter_name]["eopf"]
                        else:
                            transformation_parameters = var_description["parameters"][parameter_name]
                        eov = parameter_transformation(eov, transformation_parameters)
                except Exception as err:
                    raise EOStoreInvalidRequestError(
                        f"Applying parameter {parameter_name} on {var_description['short_name']} failed.",
                    ) from err

        return eov

    def __getitem__(self, key: str) -> Optional["EOObject"]:
        if not key.endswith("/"):
            if key in self.data_var_map or key in self.short_names:
                if key not in self.data_var_map:
                    key = self.short_names[key]
                var_description = self.data_var_map[key]
                eov = self._get_eovar(var_description)
                if eov is not None:
                    return self._eov_assign_coords(eov)
            else:
                # TBD put a warning that the key is not known in the map
                return None

        return None

    def open(
        self,
        mode: str = "r",
        **kwargs: Any,
    ) -> "EOProductStore":
        # this part should be replaced by mapping finding
        product_name = self.url.basename()
        mapping = EOMappingFactory().get_mapping(product_name)
        data_mapping = mapping["data_mapping"]
        accessor_factory = EOAccessorFactory()
        self.data_var_map = dict()
        self.short_names = dict()
        self.coords_var_list = list()
        for var in data_mapping:
            if ":" in var["source_path"]:
                file_path, _ = var["source_path"].split(":")
            else:
                file_path = var["source_path"]
            file_path = self.url.path + "/" + file_path
            accessor = accessor_factory.get_accessor(file_path=file_path, item_format=var["item_format"])

            var["accessor"] = accessor
            if "coordinates" in var["target_path"]:
                self.coords_var_list.append(var)
            else:
                self.data_var_map[var["target_path"]] = var
                self.short_names[var["short_name"]] = var["target_path"]

    def load(self) -> EOProduct:
        eop = EOProduct("")
        for var_path in self.iter(""):
            eov = self.__getitem__(var_path)
            if eov is not None:
                eop.add_variable(
                    var_path,
                    eov._data,
                )

        return eop

    def __len__(self) -> int:
        return super().__len__()

    def is_group(self, path: str) -> bool:
        return super().is_group(path)

    def is_variable(self, path: str) -> bool:
        return super().is_variable(path)

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any]) -> None:
        return super().write_attrs(group_path, attrs)

    def __setitem__(self, __key: str, __value: EOObject) -> None:
        return super().__setitem__(__key, __value)

    def iter(self, path: str) -> Iterator[str]:
        for data_var in self.data_var_map:
            yield data_var
