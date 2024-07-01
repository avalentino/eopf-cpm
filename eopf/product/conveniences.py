import os
from typing import Any

import datatree
import xarray as xr
import zarr
from datatree import DataTree

from eopf import EOGroup
from eopf.common.file_utils import AnyPath
from eopf.product import EOProduct


def init_product(
    product_name: str,
    **kwargs: Any,
) -> EOProduct:
    """Convenience function to create a valid EOProduct base.

    Parameters
    ----------
    product_name: str
        name of the product to create
    **kwargs: any
        Any valid named arguments for EOProduct

    Returns
    -------
    EOProduct
        newly created product

    See Also
    --------
    eopf.product.EOProduct
    eopf.product.EOProduct.is_valid
    """
    product = EOProduct(product_name, **kwargs)

    # TODO : open the product ?
    for group_name in product.MANDATORY_FIELD:
        product[group_name] = EOGroup(group_name)
    return product


# -----------------------------------------------


def path_leaf(path: str) -> str:
    """
    Extracts the filename without its extension from a given path.

    Parameters
    ----------
    path : str
        The file path from which to extract the filename.

    Returns
    -------
    str
        The filename without its extension.
    """
    base_filename = os.path.basename(path)
    return os.path.splitext(base_filename)[0]


def create_dtree_from_zarr_group(zarr_group: zarr.Group, name: str, **kwargs: Any) -> DataTree[Any]:
    """
    Recursively creates a DataTree from a Zarr group.

    Parameters
    ----------
    zarr_group : zarr.hierarchy.Group
        The Zarr group from which to create the DataTree.
    name : str
        The name to assign to the root of the DataTree.

    Returns
    -------
    datatree.DataTree
        The constructed DataTree object.

    Notes
    -----
    This function traverses the given Zarr group recursively. For each subgroup within
    the Zarr group, it creates a corresponding subtree in the DataTree. If an array is
    encountered, it is loaded into an xarray Dataset, and a DataTree with this Dataset
    is returned immediately, as only one Dataset per group is desired.
    """

    def create_tree_from_group(group: zarr.Group, path: str = "", **kwargs: Any) -> DataTree[Any]:
        try:
            ds = xr.open_dataset(group.store, group=group.path, engine="zarr", **kwargs)
        except ValueError:  # Handle the case where the group does not contain a dataset
            ds = xr.Dataset()

        node: DataTree[Any] = datatree.DataTree(name=path.split("/")[-1] if path else name, data=ds)

        for key, value in group.groups():
            subpath = f"{path}/{key}" if path else key
            child_node = create_tree_from_group(value, subpath)
            node[key] = child_node

        return node

    return create_tree_from_group(zarr_group, **kwargs)


def open_datatree(produt_anypath: AnyPath, product_id: str, **kwargs: Any) -> DataTree[Any]:
    """Open and decode a EOPF-like Zarr product

    Parameters
    ----------
    produt_anypath: AnyPath
        Path to directory in file system or name of zip file (as an AnyPath object)

    Returns
    -------
        DataTree
    """

    zarr_store = produt_anypath._fs.get_mapper(produt_anypath.path)
    # Open the Zarr root group
    root_group = zarr.open_group(zarr_store, mode="r")

    # root_name = path_leaf(produt_anypath.path)

    # Create the DataTree from the Zarr root group
    # data_tree = create_dtree_from_zarr_group(root_group, root_name, **kwargs)
    data_tree = create_dtree_from_zarr_group(root_group, product_id, **kwargs)

    return data_tree
