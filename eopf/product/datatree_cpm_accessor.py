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
datatree_cpm_accessor.py

Extension for supporting CPM operation on xarray datatree

"""

from pathlib import Path

# ruff: noqa: F401
from types import MappingProxyType
from typing import (
    TYPE_CHECKING,
    Any,
    Dict,
    Hashable,
    Iterator,
    Literal,
    Mapping,
    Optional,
    Tuple,
    cast,
    overload,
)
from warnings import warn

import xarray as xr
from xarray import DataArray, Dataset, DataTree

from eopf import __version__
from eopf.common.constants import (
    EOCONTAINER_CATEGORY,
    EOPF_CATEGORY_ATTR,
    EOPRODUCT_CATEGORY,
    PROCESSING_HISTORY_ATTR,
    PROCESSING_HISTORY_TIME_FIELD,
    PROCESSING_HISTORY_UNKNOWN_TIME_MARKER,
    UNKNOWN_CATEGORY,
    ProductKind,
)
from eopf.common.date_utils import force_utc_iso8601
from eopf.common.functions_utils import validate_semver
from eopf.common.types import ZarrFormat
from eopf.common.yaml_codecs import BloscSpec

# For HTML repr
from eopf.exceptions.errors import InvalidProductError
from eopf.exceptions.warnings import ProcessingHistoryWarning
from eopf.logging import EOLogging
from eopf.product.conveniences import get_product_id
from eopf.product.versioning import VersionEntry
from eopf.store.zarr_writer import EODataTreeZarrWriter

# CPM imports

if TYPE_CHECKING:
    from eopf.product.datatree_validation import ValidationMode


@xr.register_datatree_accessor("cpm")
class CPMProductAccessor:
    """
    CPM accessor for DataTree-based EO products.

    This accessor exposes CPM convenience methods and metadata helpers on
    top of ``xarray.DataTree``. It provides a single entry point for
    product-level operations, hierarchical traversal, validation, selected
    STAC manipulations, and CPM-specific utilities such as short-name
    resolution.

    Typical usage
    -------------
    >>> tree.cpm.product_type = "S2-L2A"
    >>> tree.cpm.walk()
    >>> tree.cpm.short_names
    >>> tree.cpm.validate()
    >>> tree.cpm.get_item("B02")

    Design principles
    -----------------
    - No implicit mutations.
    - No hidden side effects.
    - Metadata updates and synchronization steps must always be explicit.
    - Consistent with xarray conventions, operations that alter the DataTree
      structure should return a new object rather than mutate in place.
    - Convenience helpers must remain predictable and opt-in.

    Developer warning
    -----------------
    Xarray accessors are attached to a DataTree instance at runtime and
    must not be treated as persistent product storage.

    Any information that must survive DataTree copies, serialization,
    deserialization, or product reconstruction must be stored in the
    DataTree itself (for example in ``attrs`` or variable metadata), not
    only in accessor instance attributes.

    Accessor instance attributes may be used for transient runtime state,
    caches, or convenience registries only when their lifecycle is clearly
    documented and their loss does not corrupt persisted product metadata.

    Developers must not introduce hidden or automatic mutations in this
    accessor. Any transformation or synchronization step must remain
    explicit and triggered by a dedicated method call.
    """

    # ======================================================================
    # INIT
    # ======================================================================
    def __init__(self, tree: DataTree):
        self.tree = tree
        self._short_names: Mapping[str, str] = MappingProxyType({})
        self._logger = EOLogging().get_logger("eopf.datatree.extension")

    # ======================================================================
    # standard python overrides
    # ======================================================================
    def get_item(self, key: str) -> DataArray | Dataset | DataTree:
        """
        Resolve and return a variable or node using either:
            - its full DataTree path   (e.g. 'measurements/image/b01')
            - a shortname              (e.g. 'B01')

        This function performs no implicit mutation. If the key is a shortname,
        it is converted into a full path. Resolution is delegated to the native
        DataTree indexing logic.
        """

        original_key = key
        key = self._short_names.get(key, key)
        try:
            result = self.tree[key]
        except Exception as exc:
            # Add context if user invoked a shortname
            if original_key in self._short_names:
                raise KeyError(
                    f"Shortname '{original_key}' resolved to '{key}', but this path does not exist in the DataTree.",
                ) from exc
            raise  # normal xarray error raised
        return result

    # ======================================================================
    # Writing overrides
    # ======================================================================
    def to_zarr(
        self,
        filename_or_obj: str | Path | Any,
        zarr_format: ZarrFormat | None = None,
        encoding: Mapping[Hashable, Any] | None = None,
        default_codec: BloscSpec | Any = None,
        **kwargs: Any,
    ) -> Any:
        """

        Parameters
        ----------
        filename_or_obj
        zarr_format
        encoding
        default_codec
        kwargs
        """
        return EODataTreeZarrWriter().write(
            filename_or_obj=filename_or_obj,
            dtree=self.tree,
            zarr_format=zarr_format,
            encoding=encoding,
            default_codec=default_codec,
            **kwargs,
        )

    # ======================================================================
    # Tree level verification
    # ======================================================================

    def _assert_root(self) -> None:
        """
        Can only be called at top level

        Returns
        -------

        """
        if self.tree.parent is not None:
            raise RuntimeError(
                f"This CPM accessor function must be used on the top-level DataTree only, but accessed on subnode '{self.tree.path}'",
            )

    def _assert_product_or_container_child(self) -> None:
        """
        Can only be called at top level or in container's children

        Returns
        -------

        """
        if self.tree.parent is not None and self.tree.parent.cpm.product_kind != EOCONTAINER_CATEGORY:
            raise RuntimeError(
                f"This CPM accessor function must be used on products or containers products'{self.tree.path}'",
            )

    # ======================================================================
    # PRODUCT METADATA (product type, version, STAC...)
    # ======================================================================
    @property
    def product_type(self) -> Optional[str]:
        self._assert_product_or_container_child()
        try:
            return self.tree.attrs["stac_discovery"]["properties"]["product:type"]
        except KeyError:
            return None

    @product_type.setter
    def product_type(self, value: str) -> None:
        self._assert_product_or_container_child()
        if not isinstance(value, str):
            raise TypeError("product_type must be a string")

        value = value.strip()

        if not value:
            raise ValueError("product_type cannot be empty")

        self.tree.attrs.setdefault("stac_discovery", {}).setdefault("properties", {})["product:type"] = value

    @property
    def product_kind(self) -> ProductKind:
        """
        Returns one of:
            - "eoproduct"
            - "eocontainer"
            - "unknown"

        The default is "eoproduct" unless explicitly set otherwise.
        """
        self._assert_product_or_container_child()
        other = self.tree.attrs.get("other_metadata", {})
        kind = other.get(EOPF_CATEGORY_ATTR)

        if kind == EOPRODUCT_CATEGORY:
            return EOPRODUCT_CATEGORY
        if kind == EOCONTAINER_CATEGORY:
            return EOCONTAINER_CATEGORY

        # Something else
        return UNKNOWN_CATEGORY

    @product_kind.setter
    def product_kind(self, v: ProductKind) -> None:
        self._assert_product_or_container_child()
        self.tree.attrs.setdefault("other_metadata", {})[EOPF_CATEGORY_ATTR] = cast(str, v)

    def declare_as_product(self) -> None:
        self._assert_product_or_container_child()
        self.product_kind = EOPRODUCT_CATEGORY

    def declare_as_container(self) -> None:
        self._assert_product_or_container_child()
        self.product_kind = EOCONTAINER_CATEGORY

    def product_id(self, mission_specific: str | None = None) -> str:
        """
        Return the product identifier.

        Parameters
        ----------
        mission_specific : str, optional
            Optional mission-specific discriminator forwarded to
            ``eopf.product.conveniences.get_product_id``.

        Returns
        -------
        str
            Computed product identifier.

        Raises
        ------
        InvalidProductError
            If the product type is missing.
        """
        self._assert_product_or_container_child()
        if self.product_type is None:
            raise InvalidProductError("Product Type is mandatory to request the product_id")

        return get_product_id(
            self.product_type,
            self.tree.attrs,
            mission_specific=mission_specific,
        )

    # ======================================================================
    # VERSIONING
    # ======================================================================

    def add_version_entry(self, entry: VersionEntry) -> None:
        """
        Populate processing:software from a VersionEntry from versioning module.
        """
        self.add_processing_software_entry("EOPF_CPM", entry.eopf_cpm_version)
        self.add_processing_software_entry("COMMON_PFSD", entry.common_pfsd_version)
        self.add_processing_software_entry("SPECIFIC_PFSD", entry.specific_pfsd_version)

        if entry.mapping_version is not None:
            self.add_processing_software_entry("EOPF_MAPPING", entry.mapping_version)
        if entry.model_version is not None:
            self.add_processing_software_entry("EOPF_MODEL", entry.model_version)

    def add_cpm_software_entry(self) -> None:
        self.add_processing_software_entry("EOPF_CPM", __version__)

    @property
    def processing_version(self) -> Optional[str]:
        self._assert_product_or_container_child()
        try:
            return self.tree.attrs["stac_discovery"]["properties"]["processing:version"]
        except KeyError:
            return None

    @processing_version.setter
    def processing_version(self, v: str) -> None:
        self._assert_product_or_container_child()
        validate_semver(v, "processing:version")
        self.tree.attrs.setdefault("stac_discovery", {}).setdefault("properties", {})["processing:version"] = v

    @property
    def processing_software(self) -> Optional[dict[str, str]]:
        self._assert_product_or_container_child()
        value = self._get_processing_software_dict(create=False)
        return None if value is None else dict(value)

    def add_processing_software_entry(self, software_name: str, software_version: str) -> None:
        self._get_processing_software_dict(create=True)[software_name] = software_version

    def remove_processing_software_entry(self, software_name: str) -> None:
        self._get_processing_software_dict(create=True).pop(software_name, None)

    def clear_processing_software(self) -> None:
        self._get_processing_software_dict(create=True).clear()

    @overload
    def _get_processing_software_dict(self, *, create: Literal[True]) -> dict[str, str]: ...

    @overload
    def _get_processing_software_dict(self, *, create: Literal[False]) -> Optional[dict[str, str]]: ...

    def _get_processing_software_dict(self, create: bool = False) -> Optional[dict[str, str]]:
        if create:
            return (
                self.tree.attrs.setdefault("stac_discovery", {})
                .setdefault("properties", {})
                .setdefault("processing:software", {})
            )

        try:
            return self.tree.attrs["stac_discovery"]["properties"]["processing:software"]
        except KeyError:
            return None

    # ======================================================================
    # STAC + ATTR ORDERING
    # ======================================================================

    def sort_attributes(self) -> None:
        self._assert_root()
        a = self.tree.attrs
        out: dict[Hashable, Any] = {}

        if "stac_discovery" in a:
            out["stac_discovery"] = a["stac_discovery"]
        if "other_metadata" in a:
            out["other_metadata"] = a["other_metadata"]
        if PROCESSING_HISTORY_ATTR in a:
            out[PROCESSING_HISTORY_ATTR] = a[PROCESSING_HISTORY_ATTR]

        for key in a:
            if key not in out:
                out[key] = a[key]

        self.tree.attrs = out

    # ======================================================================
    # SHORTNAMES
    # ======================================================================
    @property
    def short_names(self) -> Mapping[str, str]:
        """
        Return the internal CPM short-name registry.

        Short names are aliases mapping a compact name (for example ``"B01"``)
        to a variable path in the current DataTree.

        Returns
        -------
        Mapping[str, str]
            Read-only mapping of short names to DataTree variable paths.

        Notes
        -----
        This registry is accessor-managed runtime state. It is not
        automatically synchronized with the underlying DataTree and is not
        guaranteed to persist across DataTree copies, reloads, or rebuilds.

        Use:

        - ``rebuild_short_names_from_tree()`` to replace the registry from
          ``short_name`` variable attributes found in the tree.
        - ``merge_short_names_from_tree()`` to import tree-defined short names
          while preserving existing registry entries.
        - ``write_short_names_to_variables()`` to write the registry back to
          variable attributes.

        The returned mapping is read-only. Modify the registry through the
        dedicated accessor methods or setter.
        """
        self._assert_root()
        return MappingProxyType(dict(self._short_names))

    @short_names.setter
    def short_names(self, mapping: Mapping[str, str]) -> None:
        self._short_names = MappingProxyType(dict(mapping))

    def write_short_names_to_variables(self) -> None:
        """
        Assign each shortname to the corresponding xarray variable
        as attrs['short_name'], consistent with CF conventions.
        """

        for short, full_path in self._short_names.items():
            # Split "a/b/c/var" → ("a/b/c", "var")
            parts = full_path.strip("/").split("/")
            if not parts:
                continue

            var_name = parts[-1]
            node_path = "/".join(parts[:-1])

            # Resolve node
            try:
                node = self.tree if node_path == "" else self.tree[node_path]
            except KeyError:
                # Path doesn't exist in this tree
                continue

            # Must have a dataset
            if node.ds is None:
                continue

            # Cast because xarray's typing is too loose for mypy
            ds = cast(Dataset, node.ds)

            # Must contain the expected variable
            if var_name not in ds.data_vars:
                continue

            ds[var_name].attrs["short_name"] = short

    def rebuild_short_names_from_tree(self) -> None:
        """
        Replace the internal short-name registry using ``short_name``
        attributes found in the current DataTree.
        """
        collected: dict[str, str] = {}

        self._iterate_for_shortnames(collected)

        self._short_names = MappingProxyType(collected)

    def merge_short_names_from_tree(self) -> None:
        """
        Merge ``short_name`` attributes found in the current DataTree subtree
        into the internal short-name registry.

        Notes
        -----
        Existing registry entries are preserved unless a short name is found
        again in the tree, in which case the tree-derived path overwrites the
        previous value.

        This method differs from ``rebuild_short_names_from_tree()``, which
        replaces the registry entirely.
        """
        collected = dict(self._short_names)

        self._iterate_for_shortnames(collected)

        self._short_names = MappingProxyType(collected)

    def _iterate_for_shortnames(self, collected: dict[str, str]) -> None:
        for node in self.tree.subtree:
            for var_name, var in node.data_vars.items():
                short = var.attrs.get("short_name")
                if short:
                    collected[str(short)] = node.path.rstrip("/") + "/" + str(var_name)

    # ======================================================================
    # ASSETS
    # ======================================================================

    def populate_assets_with_shortnames(self) -> None:
        """
        Populate or update root-level STAC assets from the current short-name registry.

        Notes
        -----
        STAC metadata is currently managed only on the root DataTree.
        Therefore this method must be called on the top-level product tree.

        This method only adds or updates assets for currently registered
        short names. It does not remove existing assets.
        """
        self._assert_root()
        stac = self.tree.attrs.setdefault("stac_discovery", {})
        assets = stac.setdefault("assets", {})

        # add/update while preserving existing metadata
        for short, path in self._short_names.items():
            asset = assets.setdefault(short, {})
            asset["href"] = path
            asset["title"] = short

    @property
    def assets(self) -> Mapping[str, Mapping[str, Any]]:
        """
        Return a read-only view of the STAC assets mapping.

        Returns
        -------
        Mapping[str, Mapping[str, Any]]
            Read-only mapping of asset keys to asset definitions.
            Returns an empty mapping if no assets are defined.

        Notes
        -----
        The returned mapping is a snapshot view intended for inspection.
        Mutate assets through ``set_asset()``, ``remove_asset()``, or
        ``clear_assets()``.
        """
        self._assert_root()
        assets = self.tree.attrs.get("stac_discovery", {}).get("assets", {})
        return MappingProxyType({k: dict(v) for k, v in assets.items()})

    def get_asset(self, key: str) -> Optional[dict[str, Any]]:
        """
        Return a copy of a STAC asset definition.

        Parameters
        ----------
        key : str
            Asset key.

        Returns
        -------
        Optional[dict[str, Any]]
            Copy of the asset definition if present, else ``None``.
        """
        self._assert_root()
        assets = self.tree.attrs.get("stac_discovery", {}).get("assets", {})
        asset = assets.get(key)
        return None if asset is None else dict(asset)

    def set_asset(self, key: str, asset: Mapping[str, Any]) -> None:
        """
        Create or replace a STAC asset entry.

        Parameters
        ----------
        key : str
            Asset key.
        asset : Mapping[str, Any]
            STAC asset definition.

        Raises
        ------
        TypeError
            If ``key`` is not a string or ``asset`` is not a mapping.
        ValueError
            If ``key`` is empty.
        """
        self._assert_root()

        if not isinstance(key, str):
            raise TypeError("Asset key must be a string")

        key = key.strip()
        if not key:
            raise ValueError("Asset key cannot be empty")

        if not isinstance(asset, Mapping):
            raise TypeError("Asset must be a mapping")

        assets = self.tree.attrs.setdefault("stac_discovery", {}).setdefault("assets", {})
        assets[key] = dict(asset)

    def remove_asset(self, key: str, *, missing_ok: bool = True) -> None:
        """
        Remove a STAC asset entry.

        Parameters
        ----------
        key : str
            Asset key.
        missing_ok : bool, default=True
            If ``False``, raise ``KeyError`` when the asset does not exist.

        Raises
        ------
        KeyError
            If the asset is missing and ``missing_ok`` is ``False``.
        """
        self._assert_root()

        assets = self.tree.attrs.get("stac_discovery", {}).get("assets", {})
        if key in assets:
            del assets[key]
        elif not missing_ok:
            raise KeyError(f"Asset '{key}' does not exist")

    def clear_assets(self) -> None:
        """
        Remove all STAC assets.
        """
        self._assert_root()
        stac = self.tree.attrs.get("stac_discovery")
        if stac is None:
            return
        stac["assets"] = {}

    # ======================================================================
    # PROCESSING HISTORY
    # ======================================================================
    def add_processing_event(self, level: str, entry: Dict[str, Any]) -> None:
        self._assert_root()
        ph = self.tree.attrs.setdefault(PROCESSING_HISTORY_ATTR, {})
        ph.setdefault(level, []).append(entry)

    def sort_processing_history(self) -> None:
        self._assert_root()
        ph = self.tree.attrs.get(PROCESSING_HISTORY_ATTR, {})
        if not ph:
            return

        # sort entries
        for level in list(ph):
            entries = ph[level]
            for e in entries:
                e.setdefault(
                    PROCESSING_HISTORY_TIME_FIELD,
                    PROCESSING_HISTORY_UNKNOWN_TIME_MARKER,
                )
            ph[level] = sorted(
                entries,
                key=lambda e: force_utc_iso8601(e[PROCESSING_HISTORY_TIME_FIELD]),
            )

        # bubble-sort levels
        levels = list(ph.keys())
        swapped = True
        loops = 0

        while swapped and loops < 100:
            swapped = False
            for i in range(1, len(levels)):
                prev, cur = levels[i - 1], levels[i]
                prev_end = ph[prev][-1][PROCESSING_HISTORY_TIME_FIELD]
                cur_start = ph[cur][0][PROCESSING_HISTORY_TIME_FIELD]
                if force_utc_iso8601(cur_start) < force_utc_iso8601(prev_end):
                    levels[i - 1], levels[i] = cur, prev
                    swapped = True
            loops += 1

        if loops == 100:
            warn(
                "Processing history may have overlapping levels",
                ProcessingHistoryWarning,
            )

        ordered = {lvl: ph[lvl] for lvl in levels}
        self.tree.attrs[PROCESSING_HISTORY_ATTR] = ordered

    # ======================================================================
    # VALIDATION
    # ======================================================================
    def is_valid(self, validation_mode: Optional["ValidationMode"] = None) -> bool:
        self._assert_root()
        if self.product_kind == EOPRODUCT_CATEGORY:
            from eopf.product import datatree_product_validation

            flag, _ = datatree_product_validation.is_valid_product(self.tree, validation_mode=validation_mode)
            return flag
        if self.product_kind == EOCONTAINER_CATEGORY:
            from eopf.product import datatree_container_validation

            flag, _ = datatree_container_validation.is_valid_container(self.tree, validation_mode=validation_mode)
            return flag
        raise ValueError(f"Unknown product kind : {self.product_kind}")

    def validate(self, validation_mode: Optional["ValidationMode"] = None) -> None:
        self._assert_root()
        if not self.is_valid(validation_mode=validation_mode):
            raise InvalidProductError(f"Invalid product {self.tree.name}")

    # ======================================================================
    # EOGroup FEATURES — TREE WALKING
    # ======================================================================
    def walk(self) -> Iterator[DataTree]:
        """DFS over datatree nodes."""
        for node in self.tree.subtree:
            yield node

    def walk_vars(self) -> Iterator[Tuple[str, xr.DataArray]]:
        """Yield (full_path, variable) pairs."""
        for node in self.tree.subtree:
            for var_name, var in node.data_vars.items():
                full = f"{node.path}/{var_name}".rstrip("/")
                yield full, var

    # ======================================================================
    # VARIABLE FILTERING
    # ======================================================================
    def filter_variables(self, vars_to_keep: list[str]) -> DataTree:
        """
        Return a new datatree containing only the variables selected
        by full paths or shortnames.
        """
        new = DataTree(name=self.tree.name)

        for v in vars_to_keep:
            # Resolve shortnames → full paths
            full_path = self._short_names.get(v, v)
            try:
                da = self.tree[full_path].data  # extract DataArray
            except KeyError:
                continue
            # Assign directly; xarray auto-creates groups
            new[full_path] = da
        return new

    # ======================================================================
    # DASK stuffs
    # ======================================================================

    def export_dask_graph(self, folder: Optional[str | Path] = None) -> None:
        """
        Export Dask graphs of ALL variables in the entire DataTree.

        Produces filenames like:
            <productname>__measurement__B02_B02.svg

        Where:
            - productname = root name of the DataTree
            - full path is converted "/" -> "__"
            - last part is the variable name
        """

        # --- Determine output folder -------------------------------
        if folder is None:
            from eopf import EOConfiguration

            cfg = EOConfiguration()
            if not cfg.has_value("dask__export_graphs"):
                return
            folder_out = cfg.dask__export_graphs
            folder_path = Path(folder_out)
        else:
            folder_path = Path(folder)

        folder_path.mkdir(exist_ok=True)

        product_name = self.tree.name or "product"

        # --- Walk the whole tree -----------------------------------
        for node in self.tree.subtree:
            if node.ds is None:
                continue

            for var_name, xda in node.ds.data_vars.items():
                # Skip non-dask arrays
                if not hasattr(xda.data, "visualize"):
                    continue

                # Build full CPM variable path
                full_path = f"{node.path}/{var_name}".strip("/")
                safe_path = full_path.replace("/", "__")

                # Final filename
                filename = f"{product_name}__{safe_path}_{var_name}.svg"
                outfile = folder_path / filename

                # Visualize
                try:
                    xda.data.visualize(str(outfile))
                except Exception:
                    self._logger.warning(f"Can't export dask graph for {xda.name}")

    # ======================================================================
    # PATH RESOLUTION
    # ======================================================================
    def resolve(self, path: str) -> xr.DataArray | xr.Dataset | DataTree:
        """
        Resolve a product-relative path to a node or variable.
        Accepts:
            /a/b/c
            a/b/c
            a/b/c/var
        """
        path = path.strip("/")
        if path == "":
            return self.tree

        parts = path.split("/")
        node: DataArray | DataTree = self.tree

        # Traverse nodes
        for p in parts[:-1]:
            node = node[p]  # DataTree path indexing

        # Check variable
        last = parts[-1]
        if last in node.data_vars:
            return node[last]

        return node[last]  # may still be group node

    # ======================================================================
    # DATASIZE
    # ======================================================================
    def datasize(self) -> int:
        """Return total logical byte size across all DataArrays (data_vars + coords)
        in the entire DataTree."""
        total = 0

        for _, node in self.tree.subtree_with_keys:
            ds = node.ds
            if ds is None:
                continue

            # Data variables
            for da in ds.data_vars.values():
                arr = da.data
                total += arr.size * arr.dtype.itemsize

            # Coordinates
            for da in ds.coords.values():
                arr = da.data
                total += arr.size * arr.dtype.itemsize

        return total
