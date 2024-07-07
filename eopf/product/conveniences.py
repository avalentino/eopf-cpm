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


def create_dtree_from_zarr_group(zarr_group: zarr.Group, name: str, **kwargs: Any) -> DataTree[Any]:
    """Constructs a DataTree from a given Zarr group

    Parameters
    ----------
    zarr_group: zarr.Group
        The root Zarr group from which the DataTree will be constructed.
        A Zarr group is a collection of arrays and nested groups.
    name: str
        The name to be assigned to the root node of the DataTree.
    kwargs: Any
        Additional keyword arguments passed to xr.open_dataset

    Returns
    -------
    DataTree[Any]
        The constructed DataTree object with nodes corresponding to datasets and groups within the Zarr hierarchy.
    """

    def create_tree_from_group(group: zarr.Group, path: str = "", **kwargs: Any) -> DataTree[Any]:
        """Recursive function that performs the construction of the DataTree by traversing the Zarr group hierarchy.

        Parameters
        ----------:
        group: zarr.Group
            The current Zarr group being processed
        path: str, optional
            The path within the Zarr hierarchy for the current group

        Returns
        -------
        DataTree:
            A subtree corresponding to the current Zarr group, with child nodes for each nested group or dataset.
        """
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
    product_id: str
        Id of the product as passed in the payload

    Returns
    -------
        DataTree
    """

    zarr_store = produt_anypath._fs.get_mapper(produt_anypath.path)
    # Open the Zarr root group
    root_group = zarr.open_group(zarr_store, mode="r")

    # Create the DataTree from the Zarr root group
    data_tree = create_dtree_from_zarr_group(root_group, product_id, **kwargs)

    return data_tree
