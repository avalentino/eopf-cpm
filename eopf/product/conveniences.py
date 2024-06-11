from typing import Any, Union
from pathlib import Path
import os
import ntpath
import datatree
import xarray as xr
import zarr

from eopf import EOGroup
from eopf.product import EOProduct
from eopf.common.file_utils import AnyPath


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

def path_leaf(path) -> str:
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
    filename = ""
    head, tail = ntpath.split(path)
    if tail is not None:
        filename = os.path.splitext(tail)[0]
    return filename


def create_dtree_from_zarr_group(zarr_group: zarr.hierarchy.Group, name: str) -> datatree.DataTree:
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
    children = {}
    for key, item in zarr_group.items():
        if isinstance(item, zarr.hierarchy.Group):
            children[key] = create_dtree_from_zarr_group(item, key)
        else:
            # If it's an array, load all arrays in the same group into an xarray Dataset
            ds = xr.open_zarr(zarr_group.store, group=zarr_group.path)
            return datatree.DataTree(data=ds, name=name)  # Return immediately since we only want one Dataset per group
    return datatree.DataTree(children=children, name=name)

def open_eop_datatree(
    produt_anypath: AnyPath,
) -> datatree.DataTree[Any]:
    """Open and decode a EOPF-like Zarr product

    Parameters
    ----------
    produt_anypath: AnyPath
        Path to directory in file system or name of zip file (as an AnyPath object)

    Returns
    -------
        datatree.DataTree
    """

    zarr_store = produt_anypath._fs.get_mapper(produt_anypath.path)
    # Open the Zarr root group
    root_group = zarr.open_group(zarr_store, mode='r')

    root_name = path_leaf(produt_anypath.path)

    # Create the DataTree from the Zarr root group
    data_tree = create_dtree_from_zarr_group(root_group, root_name)

    return data_tree
