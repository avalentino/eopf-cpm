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

"""Input product and ADF preparation for triggering workflows."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from zarr.errors import GroupNotFoundError

from eopf.common.file_utils import AnyPath
from eopf.common.functions_utils import AllowedMultiplicity, verify_multiplicity
from eopf.computing.types import AuxiliaryDataFile, DataType, MappingDataType
from eopf.exceptions.errors import (
    EONoRegisteredReaderError,
    EOStoreInvalidPathError,
    StoreLoadFailure,
    TriggerInvalidWorkflow,
)
from eopf.logging import obfuscate_passwords
from eopf.triggering.interfaces import EOADFStoreParserResult, EOInputProductParserResult, PathType
from eopf.triggering.workflow_types import WorkflowProducts

if TYPE_CHECKING:
    from eopf.triggering.workflow_plan import WorkflowPlan

logger = logging.getLogger(__name__)


class WorkflowInputManager:
    """Open declared workflow inputs and convert declared ADFs into runtime values."""

    def __init__(self, *, plan: WorkflowPlan) -> None:
        self._plan = plan

    def open_input_products(
        self,
        inputs_io_products: Mapping[str, EOInputProductParserResult],
    ) -> MappingDataType:
        """Open configured input products keyed by payload input id.

        Missing optional products are ignored. Missing requested products are
        converted into ``TriggerInvalidWorkflow`` with the requesting units.
        """
        io_opened_products: WorkflowProducts = {}
        for input_product in inputs_io_products.values():
            logger.debug(f"Opening product : {input_product}")
            input_product_path = input_product.path
            product_id = input_product.id
            input_type = input_product.path_type
            reader_params = input_product.reader_params
            engine = input_product.engine
            regex = input_product.regex
            multiplicity = input_product.multiplicity

            product_path_list = self._get_input_product_path_list(
                input_product_path,
                input_type,
                product_id,
                reader_params,
                regex,
                multiplicity,
            )

            try:
                if len(product_path_list) == 0:
                    raise TriggerInvalidWorkflow(f"No product found for : {input_product} !!!!")
                if len(product_path_list) > 1:
                    io_opened_products[product_id] = []
                    for path in product_path_list:
                        product = self.open_product(
                            reader_params=reader_params,
                            engine=engine,
                            path=path,
                            product_id=product_id,
                        )
                        # Ignore type as it seems mypy doesn't detect that it is a list
                        io_opened_products[product_id].append(product)  # type: ignore
                else:
                    io_opened_products[product_id] = self.open_product(
                        reader_params=reader_params,
                        engine=engine,
                        path=product_path_list[0],
                        product_id=product_id,
                    )
            except (
                StoreLoadFailure,
                EOStoreInvalidPathError,
                TriggerInvalidWorkflow,
                GroupNotFoundError,
                FileNotFoundError,
                EONoRegisteredReaderError,
                KeyError,  # from .zmetadata missing on xarray.open_datatree
            ) as err:
                if product_id in self._plan.requested_io_inputs:
                    raise TriggerInvalidWorkflow(
                        f"{product_id} input is requested for {self._plan.requested_io_inputs[product_id]}"
                        f" but we are not able to open it",
                    ) from err
        return MappingProxyType(io_opened_products)

    def list_input_adfs(
        self,
        inputs_io_adfs: Mapping[str, EOADFStoreParserResult],
    ) -> dict[str, AuxiliaryDataFile]:
        """Convert configured ADF declarations into runtime ADF descriptors."""
        io_interpreted_adf: dict[str, AuxiliaryDataFile] = {}
        for adf in inputs_io_adfs.values():
            adf_id = adf.id
            try:
                new_adf = AuxiliaryDataFile(name=adf_id, path=adf.path, adf_params=adf.adf_params)
                io_interpreted_adf[adf_id] = new_adf
                logger.debug(f"Adding ADF : {new_adf} to the available list")
            except Exception as err:
                if adf_id in self._plan.requested_io_adfs:
                    raise TriggerInvalidWorkflow(
                        f"{adf_id} adf is requested for {self._plan.requested_io_adfs[adf_id]} "
                        "but is not able to open it",
                    ) from err

        return io_interpreted_adf

    def validate_input_references(
        self,
        inputs_io_products: Mapping[str, EOInputProductParserResult],
        inputs_io_adfs: Mapping[str, EOADFStoreParserResult],
    ) -> None:
        """Validate declared input and ADF paths without opening products."""
        for input_product in inputs_io_products.values():
            self._validate_input_product_reference(input_product)

        for adf in inputs_io_adfs.values():
            self._validate_adf_reference(adf)

    def _validate_input_product_reference(self, input_product: EOInputProductParserResult) -> None:
        try:
            product_path_list = self._get_input_product_path_list(
                input_product.path,
                input_product.path_type,
                input_product.id,
                input_product.reader_params,
                input_product.regex,
                input_product.multiplicity,
            )
            if input_product.path_type == PathType.File:
                storage_options = input_product.reader_params.get("storage_options", {})
                if not AnyPath(input_product.path, **storage_options).exists():
                    raise FileNotFoundError(input_product.path)
            if len(product_path_list) == 0:
                raise TriggerInvalidWorkflow(f"No product found for : {input_product} !!!!")
        except Exception as err:
            if input_product.id in self._plan.requested_io_inputs:
                raise TriggerInvalidWorkflow(
                    f"{input_product.id} input is requested for "
                    f"{self._plan.requested_io_inputs[input_product.id]} but its path is not available",
                ) from err
            logger.warning("Optional input %s is not available during dry-run validation", input_product.id)

    def _validate_adf_reference(self, adf: EOADFStoreParserResult) -> None:
        try:
            storage_options = adf.adf_params.get("storage_options", {})
            if not AnyPath(adf.path, **storage_options).exists():
                raise FileNotFoundError(adf.path)
        except Exception as err:
            if adf.id in self._plan.requested_io_adfs:
                raise TriggerInvalidWorkflow(
                    f"{adf.id} adf is requested for {self._plan.requested_io_adfs[adf.id]}"
                    " but its path is not available",
                ) from err
            logger.warning("Optional ADF %s is not available during dry-run validation", adf.id)

    @staticmethod
    def _get_input_product_path_list(
        input_product_path: str,
        input_type: PathType,
        product_id: str,
        reader_params: dict[str, Any],
        regex: str | None,
        multiplicity: AllowedMultiplicity | int | None,
    ) -> list[str]:
        """Expand one input declaration into concrete product paths."""
        if input_type not in (PathType.Regex, PathType.Folder):
            return [input_product_path]
        input_product_anypath = AnyPath(input_product_path, **reader_params.get("storage_options", {}))
        if input_type == PathType.Regex:
            if regex is None:
                raise KeyError("missing regex param in store_params for regex selection")
            product_path_list = input_product_anypath.find(regex, include_dirs=True)
            if multiplicity is not None:
                verify_multiplicity(product_path_list, multiplicity)
            return [p.get_url_and_params()[0] for p in product_path_list]
        if input_type == PathType.Folder:
            return [p.get_url_and_params()[0] for p in input_product_anypath.ls()]
        raise ValueError(f"Unsupported input type {input_type}")

    @staticmethod
    def open_product(
        *,
        reader_params: dict[str, Any],
        engine: str | None = None,
        path: str,
        product_id: str,
    ) -> DataType:
        """Open one product with ``open_datatree`` and set its runtime name."""
        from eopf import open_datatree  # pylint: disable=import-outside-toplevel

        reader_params = dict(reader_params)
        reader_engine = reader_params.pop("engine", engine)
        logger.debug("Reading : %s with params %s", path, obfuscate_passwords(repr(reader_params)))
        product = open_datatree(engine=reader_engine, filename_or_obj=path, **reader_params)
        product.name = product_id
        return product
