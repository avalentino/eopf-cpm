import copy
from typing import Any, Hashable, Optional

from xarray import DataTree

from eopf import EOLogging
from eopf.common.constants import EOCONTAINER_CATEGORY, EOPRODUCT_CATEGORY
from eopf.common.file_utils import AnyPath
from eopf.store.datatree_safe import EODataTreeSafeFinalize
from eopf.store.mapping_manager import EOPFAbstractMappingManager

logger = EOLogging().get_logger(__name__)


def propagate_attrs_to_descendants(
    d1: dict[Hashable, Any],
    d2: dict[Hashable, Any],
) -> dict[Hashable, Any]:
    """
    Recursively updates dictionary `d1` with values from `d2`,
    allowing separate modes for handling dictionaries, lists, and sets.
    """
    out = d1.copy()
    for key, value in d2.items():
        if key in out:
            if key in (
                "other_metadata",
                "stac_discovery",
                "properties",
                "processing_history",
            ):
                out[key] = propagate_attrs_to_descendants(out[key], copy.copy(value))
            elif out[key] != value:
                logger.debug(f"attrs value differ between top EOContainer ({out[key]!r}) and EOProduct {value!r}")
        else:
            out[key] = copy.deepcopy(value)  # Add new keys from d2
    return out


def recursive_copy_attrs_to_products(eoboject: DataTree, reference_dict: dict[Any, Any], path: str = "") -> None:
    """
    Recursively copies attributes from `reference_dict` to `eoboject`.

    This function traverses through `eoboject` (which can be an `EOContainer` or `EOProduct`).
    If `eoboject` is an `EOContainer`, it recursively processes each child.
    If `eoboject` is an `EOProduct`, it updates its attributes using `recursive_complete_dict`.

    Args:
        eoboject (DataTree): The object to update.
    """
    node = eoboject[path] if path else eoboject
    if node.cpm.product_kind in (EOCONTAINER_CATEGORY, EOPRODUCT_CATEGORY):
        # Modify attrs on the root reference using the path
        new_attrs = dict(node.attrs)
        new_attrs = propagate_attrs_to_descendants(new_attrs, reference_dict)

        # Some DataTree implementations allow this:
        if path:
            eoboject[path].attrs = new_attrs
        else:
            eoboject.attrs = new_attrs
        if node.cpm.product_kind == EOCONTAINER_CATEGORY:
            for name in node.children:
                child_path = f"{path}/{name}"
                recursive_copy_attrs_to_products(eoboject, reference_dict, child_path)


class L0GenericSafeFinalize(EODataTreeSafeFinalize):
    """
    This finalizer copy top container attrs to sub container or products recursively.
    If an attribute is already present in children, we do not replace it because we consider it has been set voluntary
    before, for example by mapping.
    Exception for processing_history, stac_discovery, other_metadata and properties: in this case, we complete dicts
    with new values.
    """

    def finalize_container(
        self,
        container: DataTree,
        url: AnyPath,
        mapping: Optional[dict[str, Any]],
        mapping_manager: EOPFAbstractMappingManager,
        **eop_kwargs: Any,
    ) -> DataTree:
        """
        Finalizes the container.

        :param container: EOContainer to be finalized
        :param url: File path or remote location of the data file
        :param mapping: Optional mapping dictionary for auxiliary operations
        :param mapping_manager: Instance of EOPFAbstractMappingManager to handle
            metadata mappings
        :param eop_kwargs: Additional keyword arguments
        """
        recursive_copy_attrs_to_products(container, copy.deepcopy(container.attrs))
        return container

    def finalize_product(
        self,
        eop: DataTree,
        url: AnyPath,
        mapping: Optional[dict[str, Any]],
        mapping_manager: EOPFAbstractMappingManager,
        **eop_kwargs: Any,
    ) -> DataTree:
        """
        Finalizes the eoproduct.

        :param eop: eoproduct to be finalized
        :param url: File path or remote location of the data file
        :param mapping: Optional mapping dictionary for auxiliary operations
        :param mapping_manager: Instance of EOPFAbstractMappingManager to handle
            metadata mappings
        :param eop_kwargs: Additional keyword arguments
        """
        return eop
