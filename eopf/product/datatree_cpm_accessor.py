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
datatree_cpm_accessor.py

Extension for supporting CPM operation on xarray datatree

"""

import logging
from collections.abc import Hashable, Iterator, Mapping
from pathlib import Path
from types import MappingProxyType
from typing import (
    TYPE_CHECKING,
    Any,
    Optional,
    cast,
)
from warnings import warn

import xarray as xr
from xarray import DataArray, Dataset, DataTree

from eopf.common.constants import (
    EOCONTAINER_CATEGORY,
    EOPRODUCT_CATEGORY,
    PROCESSING_HISTORY_ATTR,
    PROCESSING_HISTORY_TIME_FIELD,
    PROCESSING_HISTORY_UNKNOWN_TIME_MARKER,
    ProductKind,
)
from eopf.common.date_utils import force_utc_iso8601
from eopf.common.file_utils import compute_json_size
from eopf.common.types import ZarrFormat
from eopf.common.yaml_codecs import BloscSpec

# For HTML repr
from eopf.exceptions.errors import InvalidProductError
from eopf.exceptions.warnings import ProcessingHistoryWarning
from eopf.product.product_convention_provider import get_product_convention

# CPM imports

if TYPE_CHECKING:
    from eopf.product.datatree_validation import AnomalyDescriptor, ValidationMode


logger = logging.getLogger(__name__)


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
        self.mission_specific: str | None = None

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
        from eopf.store.zarr_writer import EODataTreeZarrWriter  # pylint: disable=import-outside-toplevel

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
                "This CPM accessor function must be used on the top-level DataTree only, "
                f"but accessed on subnode '{self.tree.path}'",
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
    def id(self) -> str | None:
        self._assert_product_or_container_child()
        return get_product_convention().id(self.tree)

    @id.setter
    def id(self, value: str) -> None:
        self._assert_product_or_container_child()
        get_product_convention().set_id(self.tree, value)

    @property
    def product_type(self) -> str | None:
        self._assert_product_or_container_child()
        return get_product_convention().product_type(self.tree)

    @product_type.setter
    def product_type(self, value: str) -> None:
        self._assert_product_or_container_child()
        get_product_convention().set_product_type(self.tree, value)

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
        return get_product_convention().product_kind(self.tree)

    @product_kind.setter
    def product_kind(self, v: ProductKind) -> None:
        self._assert_product_or_container_child()
        get_product_convention().set_product_kind(self.tree, v)

    def declare_as_product(self) -> None:
        self._assert_product_or_container_child()
        self.product_kind = EOPRODUCT_CATEGORY

    def declare_as_container(self) -> None:
        self._assert_product_or_container_child()
        self.product_kind = EOCONTAINER_CATEGORY

    def product_id(self, mission_specific: str | None = None) -> str:
        """
        Return the product identifier using ``self.mission_specific``.

        Set ``tree.cpm.mission_specific`` before calling this method to
        provide an optional discriminator to the configured product
        convention. It defaults to ``None`` and is transient accessor
        state, not persisted metadata; its preservation across DataTree
        copies or serialization is not guaranteed.

        Parameters
        ----------
        mission_specific : str, optional
            Currently ignored. Set ``tree.cpm.mission_specific`` instead.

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
        return get_product_convention().product_id(self.tree, self.mission_specific)

    # ======================================================================
    # VERSIONING
    # ======================================================================

    @property
    def processing_version(self) -> str | None:
        self._assert_product_or_container_child()
        return get_product_convention().processing_version(self.tree)

    @processing_version.setter
    def processing_version(self, v: str) -> None:
        self._assert_product_or_container_child()
        get_product_convention().set_processing_version(self.tree, v)

    # ======================================================================
    #  ATTR ORDERING
    # ======================================================================

    def sort_attributes(self) -> None:
        """Sort root attributes into the canonical CPM order."""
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
    # PROCESSING HISTORY
    # ======================================================================
    def add_processing_event(self, level: str, entry: dict[str, Any]) -> None:
        self._assert_root()
        ph = self.tree.attrs.setdefault(PROCESSING_HISTORY_ATTR, {})
        ph.setdefault(level, []).append(entry)

    def sort_processing_history(self) -> None:
        """Sort processing history entries by level and timestamp."""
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
    def is_valid(self, validation_mode: Optional["ValidationMode"] = None) -> tuple[bool, list["AnomalyDescriptor"]]:
        """Validate the current DataTree according to its product kind."""
        self._assert_root()
        if self.product_kind == EOPRODUCT_CATEGORY:
            return get_product_convention().is_valid_product(self.tree, validation_mode=validation_mode)
        if self.product_kind == EOCONTAINER_CATEGORY:
            return get_product_convention().is_valid_container(self.tree, validation_mode=validation_mode)

        raise ValueError(f"Unknown product kind : {self.product_kind}")

    def validate(self, validation_mode: Optional["ValidationMode"] = None) -> None:
        self._assert_root()
        flag, _ = self.is_valid(validation_mode=validation_mode)
        if not flag:
            raise InvalidProductError(f"Invalid product {self.tree.name}")

    # ======================================================================
    # EOGroup FEATURES — TREE WALKING
    # ======================================================================
    def walk(self) -> Iterator[DataTree]:
        """DFS over datatree nodes."""
        yield from self.tree.subtree

    def walk_vars(self) -> Iterator[tuple[str, xr.DataArray]]:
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

    def export_dask_graph(self, folder: str | Path | None = None) -> None:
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
                    logger.warning(f"Can't export dask graph for {xda.name}")

    # ======================================================================
    # PATH RESOLUTION
    # ======================================================================
    def resolve(self, path: str) -> xr.DataArray | xr.Dataset | DataTree:
        """
        Resolve a product-relative path to a node or variable.

        Accepted forms::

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
        """Return total logical byte size across all DataArrays, coords, and attrs
        in the entire DataTree."""
        total = 0

        for _, node in self.tree.subtree_with_keys:
            if node.attrs:
                total += compute_json_size(node.attrs)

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
