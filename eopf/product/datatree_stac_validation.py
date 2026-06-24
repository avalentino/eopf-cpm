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
datatree_stac_validation.py

STAC-specific validation helpers for EO DataTree validation.
"""

import os
from collections.abc import Hashable
from logging import Logger
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from jsonschema import ValidationError
from jsonschema.validators import validator_for
from referencing import Registry, Resource
from xarray import DataTree

from eopf.common import file_utils
from eopf.common.constants import EOPF_CPM_PATH
from eopf.common.functions_utils import resolve_path_in_dict
from eopf.product.datatree_validation import AnomalyDescriptor, append_to_anomalies

MANDATORY_STAC_ATTR = (
    "type",
    "stac_version",
    "stac_extensions",
    "id",
    "properties",
    "links",
    "assets",
    "properties/datetime",
    "properties/start_datetime",
    "properties/end_datetime",
    "properties/created",
    "properties/platform",
    "properties/instruments",
    "properties/constellation",
    "properties/mission",
    "properties/processing:version",
    "properties/processing:software",
    "properties/processing:datetime",
    "properties/processing:level",
    "properties/product:type",
    "properties/product:timeliness",
    "properties/sat:absolute_orbit",
    "properties/sat:orbit_state",
)

STAC_ITEM_SCHEMA = "stac_item_schema_v1.1.0.json"
STAC_VERSION = "1.1.0"
MANDATORY_STAC_EXTENSIONS = ["eopf-stac-extension"]
KEYWORD_TO_EXTENSION = {"eopf": "eopf-stac-extension", "proj": "projection", "sci": "scientific", "altm": "altimetry"}
STAC_SCHEMA_BASE_URI = "https://schemas.stacspec.org/v1.1.0/item-spec/json-schema/"
GEOJSON_SCHEMA_BASE_URI = "https://geojson.org/schema/"
PROJJSON_SCHEMA_BASE_URI = "https://proj.org/schemas/"


def check_stac_validity(
    product: DataTree,
    out_anomalies: List[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Check if the input product has valid STAC metadata.
    """
    stac_utils_folder = os.path.join(EOPF_CPM_PATH, "product", "stac_extensions")

    if "stac_discovery" not in product.attrs:
        append_to_anomalies(
            out_anomalies,
            "METADATA",
            "No stac_discovery dict in products attributes, cancelling STAC validation",
            logger,
        )
        return

    stac_discovery_data = product.attrs["stac_discovery"]
    if not isinstance(stac_discovery_data, dict):
        append_to_anomalies(
            out_anomalies,
            "METADATA",
            "stac_discovery in products attributes is not a dict, cancelling STAC validation",
            logger,
        )
        return

    check_stac_mandatory_list(stac_discovery_data, out_anomalies, logger)
    stac_item = Path(stac_utils_folder) / STAC_ITEM_SCHEMA
    validate_against_jsonschema_file(stac_item, stac_discovery_data, out_anomalies, logger)
    extensions = extract_stac_extensions(stac_discovery_data, logger)
    check_stac_extensions_list(stac_discovery_data, extensions, out_anomalies, logger)
    check_stac_schemas_validity(stac_discovery_data, extensions, stac_utils_folder, out_anomalies, logger)
    check_stac_geometry(stac_discovery_data, out_anomalies, logger)


def extract_stac_extensions(
    product_stac_dict: Dict[str, Any],
    logger: Optional[Logger],
) -> Dict[str, Tuple[str, str, str]]:
    """
    Extract STAC extension identifiers from stac_extensions URLs.
    """
    del logger
    res: Dict[str, Tuple[str, str, str]] = {}
    if "stac_extensions" in product_stac_dict:
        for url in product_stac_dict["stac_extensions"]:
            parsed = urlparse(url)
            parts = parsed.path.strip("/").split("/")
            name = parts[-3]
            version = parts[-2]
            res[name] = (name, version, url)

    return res


def check_stac_mandatory_list(
    product_stac_dict: dict[Hashable, Any],
    out_anomalies: List[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Check that the list of mandatory STAC attributes is present.
    """
    for p in MANDATORY_STAC_ATTR:
        try:
            resolve_path_in_dict(product_stac_dict, p)
        except KeyError:
            append_to_anomalies(
                out_anomalies,
                "METADATA",
                f"STAC attributes {p} not found in STAC metadatas",
                logger,
            )


def check_stac_extensions_list(
    product_stac_dict: dict[str, Any],
    extensions: Dict[str, Tuple[str, str, str]],
    out_anomalies: List[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Validate that mandatory and used STAC extensions are correctly declared.
    """
    for ext in MANDATORY_STAC_EXTENSIONS:
        if ext not in extensions:
            append_to_anomalies(
                out_anomalies,
                "METADATA",
                f"Mandatory extension {ext} not listed in stac_extensions",
                logger,
            )
    check_stac_extension_usage(product_stac_dict, extensions, out_anomalies, logger)


def check_stac_extension_usage(
    product_stac_dict: dict[str, Any],
    extensions: Dict[str, Tuple[str, str, str]],
    out_anomalies: List[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Validate consistency between properties and declared STAC extensions.
    """
    used_extension_list = []
    for key, _ in product_stac_dict.items():
        if key == "properties":
            for prop_key, _ in product_stac_dict[key].items():
                if ":" in prop_key:
                    extension = prop_key.split(":")[0]
                    extension = KEYWORD_TO_EXTENSION.get(extension, extension)
                    used_extension_list.append(extension)
    ext_to_search = list(sorted(set(used_extension_list)))
    for ext in ext_to_search:
        if ext not in extensions:
            append_to_anomalies(
                out_anomalies,
                "METADATA",
                f"Extension {ext} used in properties but not listed in stac_extensions",
                logger,
            )
    for ext in extensions:
        if ext not in ext_to_search:
            append_to_anomalies(
                out_anomalies,
                "METADATA",
                f"Extension {ext} listed in stac_extensions but not used",
                logger,
            )


def check_stac_geometry(
    product_stac_dict: dict[str, Any],
    out_anomalies: List[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Validate STAC geometry-specific rules.
    """
    if "geometry" in product_stac_dict:
        if "type" in product_stac_dict["geometry"]:
            if product_stac_dict["geometry"]["type"] == "Polygon":
                for idx, linear_ring in enumerate(product_stac_dict["geometry"]["coordinates"]):
                    if linear_ring[0] != linear_ring[-1]:
                        append_to_anomalies(
                            out_anomalies,
                            "METADATA",
                            f"Linear ring {idx} in polygon is not closed",
                            logger,
                        )


def check_stac_schemas_validity(
    product_stac_dict: dict[str, Any],
    extensions: Dict[str, Tuple[str, str, str]],
    path_to_stac_data: str,
    out_anomalies: List[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Check that STAC metadata follow the STAC core and extension schemas.
    """
    for name, version, url in extensions.values():
        extension_local = Path(path_to_stac_data) / "extensions" / f"{name}_{version}.json"
        if not extension_local.exists():
            if logger is not None:
                logger.warning(f"STAC Extension {extension_local} doesn't exist in the CPM extension folder")
            extension_local = Path(url)
        validate_against_jsonschema_file(extension_local, product_stac_dict, out_anomalies, logger)


def validate_against_jsonschema_file(
    extension_file_to_validate: Path,
    attrs_dict: dict[str, Any],
    out_anomalies: list[AnomalyDescriptor],
    logger: Optional[Logger],
) -> None:
    """
    Validate a STAC dictionary against a JSON schema file.
    """
    try:
        ext = file_utils.load_json_file(extension_file_to_validate)
    except FileNotFoundError:
        append_to_anomalies(
            out_anomalies,
            "METADATA",
            f"STAC Extension {extension_file_to_validate} not found !!!",
            logger,
        )
        return
    try:
        validator_cls = validator_for(ext)
        validator_cls.check_schema(ext)
        validator = validator_cls(ext, registry=_jsonschema_registry(extension_file_to_validate))
        validator.validate(attrs_dict)
    except ValidationError as e:
        append_to_anomalies(
            out_anomalies,
            "METADATA",
            f"Error validating STAC metadata with extension {extension_file_to_validate}: {e}",
            logger,
        )


def _jsonschema_registry(schema_file: Path) -> Registry:
    """
    Resolve bundled STAC schemas without relying on remote schema retrieval.
    """
    schema_folder = schema_file.parent
    stac_folder = schema_folder if schema_folder.name != "extensions" else schema_folder.parent
    schema_paths = {STAC_SCHEMA_BASE_URI + path.name: path for path in stac_folder.glob("*.json") if path.is_file()}
    schema_paths.update(
        {
            GEOJSON_SCHEMA_BASE_URI + path.name: path
            for path in (stac_folder / "geojson").glob("*.json")
            if path.is_file()
        },
    )
    schema_paths.update(
        {
            PROJJSON_SCHEMA_BASE_URI + path.name.replace("-", "/"): path
            for path in (stac_folder / "projjson").glob("*.json")
            if path.is_file()
        },
    )
    return Registry().with_resources(
        (uri, Resource.from_contents(file_utils.load_json_file(path))) for uri, path in schema_paths.items()
    )
