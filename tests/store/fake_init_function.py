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
from typing import Any, Dict, Optional

import dask.array as da

from eopf import EOContainer, EOProduct, EOVariable
from eopf.common.file_utils import AnyPath
from eopf.store.mapping_manager import EOPFAbstractMappingManager
from eopf.store.safe import EOSafeFinalize, EOSafeInit


class DefaultInitClass(EOSafeInit):
    def init_product(self, url, name, attrs, product_type, processing_version, mapping, mapping_manager, **eop_kwargs):
        eop = EOProduct(
            name=name,
            attrs=attrs,
            product_type=product_type,
            processing_version=processing_version,
            mapping_manager=mapping_manager,
            **eop_kwargs,
        )
        eop["/measurements/image/b01"] = EOVariable(
            name="b01_radiance",
            data=da.random.random((1000, 1000), chunks=(100, 100)),
            dims=("x", "y"),
        )

        # eop["/measurements/image/b01"].assign_dims(("x", "y"))
        eop["/measurements/image/b01"].assign_coords(coords={"x": range(0, 1000), "y": range(0, 1000)})
        return eop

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
        eop = EOProduct(
            name="p1",
            attrs=attrs,
            product_type=product_type,
            processing_version=processing_version,
            mapping_manager=mapping_manager,
            **eop_kwargs,
        )
        eop["/measurements/image/b01"] = EOVariable(
            name="b01_radiance",
            data=da.random.random((1000, 1000), chunks=(100, 100)),
            dims=("x", "y"),
        )

        # eop["/measurements/image/b01"].assign_dims(("x", "y"))
        eop["/measurements/image/b01"].assign_coords(coords={"x": range(0, 1000), "y": range(0, 1000)})

        return EOContainer.create_from_products(name, [eop])


class DefaultFinalizeClass(EOSafeFinalize):
    def finalize_product(
        self,
        eop,
        url,
        mapping,
        mapping_manager,
        **eop_kwargs,
    ):
        eop["/measurements/image/b02"] = EOVariable(
            name="b02_radiance",
            data=da.random.random((1000, 1000), chunks=(100, 100)),
            dims=("x", "y"),
        )

        # eop["/measurements/image/b01"].assign_dims(("x", "y"))
        eop["/measurements/image/b02"].assign_coords(coords={"x": range(0, 1000), "y": range(0, 1000)})

    def finalize_container(
        self,
        container: EOContainer,
        url: AnyPath,
        mapping: Optional[dict[str, Any]],
        mapping_manager: EOPFAbstractMappingManager,
        **eop_kwargs: Any,
    ) -> None:
        container["p1"]["/measurements/image/b02"] = EOVariable(
            name="b02_radiance",
            data=da.random.random((1000, 1000), chunks=(100, 100)),
            dims=("x", "y"),
        )
        container["p1"]["/measurements/image/b02"].assign_coords(coords={"x": range(0, 1000), "y": range(0, 1000)})
