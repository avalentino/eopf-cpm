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
"""Product versioning catalog loading and lookup utilities."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from pathlib import Path
from typing import Any

import yaml

from eopf import EOConfiguration
from eopf.common.functions_utils import validate_semver

_VERSIONING_RESOURCE = files("eopf.product").joinpath("versioning")

EOConfiguration().register_requested_parameter(
    name="versioning__alt_folder",
    param_is_optional=True,
    description="Alternative path to the folder where new version file are stored",
)


# ---------------------------------------------------------------------
# DATA MODEL
# ---------------------------------------------------------------------
@dataclass(frozen=True)
class VersionEntry:
    """
    Informative catalog entry for a published product version.

    Notes
    -----
    This structure is documentation-oriented metadata only.
    It must not be used as a runtime compatibility or mapping-selection source.

    The `eopf_cpm_version` field indicates the first CPM release in which
    the mapping was published.

    The catalog is not exhaustive:
    - some product types may have no entry
    - some product types may not require any mapping
    - custom mappings may exist outside this catalog

    `mapping_version` is optional because some entries may document a product
    version without an associated mapping.
    """

    product_type: str
    processing_version: str
    eopf_cpm_version: str
    common_pfsd_version: str
    specific_pfsd_version: str
    mapping_version: str | None = None
    model_version: str | None = None

    def __post_init__(self) -> None:
        """Validate all semantic-version fields."""
        validate_semver(self.processing_version, "processing_version")
        validate_semver(self.eopf_cpm_version, "eopf_cpm_version")
        validate_semver(self.common_pfsd_version, "common_pfsd_version")
        validate_semver(self.specific_pfsd_version, "specific_pfsd_version")
        if self.mapping_version is not None:
            validate_semver(self.mapping_version, "mapping_version")
        if self.model_version is not None:
            validate_semver(self.model_version, "model_version")


# ---------------------------------------------------------------------
# LOADER
# ---------------------------------------------------------------------
def _load_versioning_dir(base: Any) -> dict[str, list[VersionEntry]]:
    merged: dict[str, list[VersionEntry]] = {}

    for path in base.iterdir():
        if path.suffix != ".yaml":
            continue

        with path.open("r", encoding="utf-8") as f:
            raw: dict[str, Any] = yaml.safe_load(f) or {}

        table = raw.get("versioning_table", {})

        for product_type, entries in table.items():
            merged.setdefault(product_type, []).extend(
                VersionEntry(
                    product_type=product_type,
                    processing_version=e["processing_version"],
                    eopf_cpm_version=e["eopf_cpm_version"],
                    common_pfsd_version=e["common_pfsd_version"],
                    specific_pfsd_version=e["specific_pfsd_version"],
                    mapping_version=e.get("mapping_version"),
                    model_version=e.get("model_version"),
                )
                for e in entries
            )

    return merged


@lru_cache(maxsize=1)
def load_versioning_table() -> dict[str, list[VersionEntry]]:
    """Load the bundled versioning table and merge optional external entries."""
    merged = _load_versioning_dir(_VERSIONING_RESOURCE)

    if EOConfiguration().has_value("versioning__alt_folder"):
        alt_base = Path(str(EOConfiguration().get("versioning__alt_folder")))
        if alt_base.exists():
            alt_table = _load_versioning_dir(alt_base)
            for product_type, entries in alt_table.items():
                merged.setdefault(product_type, []).extend(entries)

    _check_no_duplicates(merged)
    return merged


def _check_no_duplicates(table: dict[str, list[VersionEntry]]) -> None:
    """Validate that each product type has unique processing versions."""
    for product_type, entries in table.items():
        seen: set[str] = set()
        for entry in entries:
            if entry.processing_version in seen:
                raise ValueError(
                    f"Duplicate versioning entry for "
                    f"product_type={product_type}, "
                    f"product_version={entry.processing_version}",
                )
            seen.add(entry.processing_version)


# ---------------------------------------------------------------------
# PUBLIC API
# ---------------------------------------------------------------------
def get_version_info(
    product_type: str,
    product_version: str,
) -> VersionEntry | None:
    """
    Get the version information for a product type and version.

    Parameters
    ----------
    product_type
    product_version

    Returns
    -------

    """
    entries = load_versioning_table().get(product_type, [])

    for entry in entries:
        if entry.processing_version == product_version:
            return entry

    return None
