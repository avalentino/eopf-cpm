import warnings
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Iterable, Optional, Tuple, Union

from xarray.backends import zarr

from eopf.common.constants import OpeningMode
from eopf.config.config import EOConfiguration
from eopf.exceptions import (
    EOObjectMultipleParentError,
    InvalidProductError,
    StoreNotDefinedError,
    StoreNotOpenError,
)
from eopf.product.eo_abstract import EOAbstract
from eopf.product.utils import join_eo_path
from eopf.store import EOProductStore, StorageStatus

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.eo_group import EOGroup
    from eopf.product.eo_product import EOProduct


# Must match xarray zarr one for cross compatibility.
DIMENSIONS_NAME = zarr.DIMENSION_KEY


class EOObject(EOAbstract):
    """Abstract class implemented by EOGroup and EOVariable.
    Provide local attributes, and both local and inherited coordinates_dict.
    Implement product affiliation and path access.

    Parameters
    ----------
    name: str, optional
        name of this group
    parent: EOProduct or EOGroup, optional
        parent
    dims: tuple[str], optional
        dimensions to assign
    """

    def __init__(
        self,
        name: str,
        parent: "Optional[EOGroup]" = None,
        dims: tuple[str, ...] = tuple(),
        **kwargs: Any,
    ) -> None:
        self._name: str = name
        self._parent: Optional["EOGroup"] = None
        self._repath(name, parent)
        self.assign_dims(dims=dims)
        # consider dirty at creation
        self._dirty = True
        self._kwargs = kwargs
        eopf_config = EOConfiguration()

        if "mask_apply" not in kwargs:
            self._kwargs["mask_apply"] = eopf_config.get("product__mask_apply")
        if "scale_apply" not in kwargs:
            self._kwargs["scale_apply"] = eopf_config.get("product__scale_apply")

    def __reduce__(self) -> Union[str, Tuple[Any, ...]]:
        raise TypeError("Class is not serializable !!! ")

    def assign_dims(self, dims: Iterable[str]) -> None:
        """Assign dimension to this object

        Parameters
        ----------
        dims: Iterable[str], optional
            dimensions to assign
        """
        from xarray import DataArray

        if dims:
            self.attrs[DIMENSIONS_NAME] = dims
        elif not dims and DIMENSIONS_NAME in self.attrs:
            del self.attrs[DIMENSIONS_NAME]
        self._dirty = True
        if isinstance(self._data, DataArray):
            current_dims = self._data.dims
            new_dims_dict = dict()
            for i in range(len(current_dims)):
                new_dims_dict[current_dims[i]] = dims[i]
            self._data.rename(new_dims_dict)

    def _repath(self, name: str, parent: "Optional[EOGroup]") -> None:
        """Set the name, product and relative_path attributes of this EObject.
        This method won't repath the object in a way that result in it being the child of multiple product,
        or at multiple path.

        Parameters
        ----------
        name: str
            name of this object
        parent: EOProduct or EOGroup, optional
            parent to link to this group

        Raises
         ------
         EOObjectMultipleParentError
             If the object has a product and a not undefined attribute is modified.

        """
        if self._parent is not None:
            if self._name != "" and self._name != name:
                raise EOObjectMultipleParentError("The EOObject name does not match it's new path")
            if self._parent is not parent:
                raise EOObjectMultipleParentError("The EOObject product does not match it's new parent")

        self._name = name
        self._parent = parent
        self._dirty = True

    @property
    def coordinates_dict(self) -> MappingProxyType[str, "EOObject"]:
        """MappingProxyType[str, "EOObject"]: Coordinates defined by this object"""
        if self.parent is None:
            warnings.warn("Coordinates can't be retrieved from an EOObject outside an EOProduct")
            return MappingProxyType({})
        if "coordinates" in self.product:
            coordinate_product_group = self.product["coordinates"]
            # Product has no coordinates group ?
            if coordinate_product_group is None:
                return MappingProxyType({})
            coords_list = coordinate_product_group._find_by_dim(self.dims)
            return MappingProxyType({coord.path: coord for coord in coords_list})
        return MappingProxyType({})

    @property
    def dims(self) -> tuple[str, ...]:
        """tuple[str, ...]: dimensions"""
        return tuple(self.attrs.get(DIMENSIONS_NAME, tuple()))

    # docstr-coverage: inherited
    @property
    def name(self) -> str:
        return self._name

    @property
    def dirty(self) -> bool:
        """
        Get the dirty flag if the content was modified, usefull to know if we need to write it
        Returns
        -------
        the dirty flag
        """
        return self._dirty

    @property
    def parent(self) -> "Optional[EOGroup]":
        """
        Parent Container/Product of this object in it's Product.

        Returns
        -------

        """
        return self._parent

    # docstr-coverage: inherited
    @property
    def path(self) -> str:
        if self.parent is None:
            return self.name
        else:
            return join_eo_path(self.parent.path, self.name)

    # docstr-coverage: inherited
    @property
    def product(self) -> "EOProduct":
        if self.parent is None:
            raise InvalidProductError("Undefined parent")
        return self.parent.product

    # docstr-coverage: inherited
    @property
    def relative_path(self) -> Iterable[str]:
        rel_path: list[str] = list()
        if self.parent is not None:
            if self.parent._is_root:
                return ["/"]
            rel_path.extend(self.parent.relative_path)
            rel_path.append(self.parent.name)
        return rel_path

    # docstr-coverage: inherited
    @property
    def store(self) -> Optional[EOProductStore]:
        return self.product.store if self.parent is not None else None

    def update_attrs(self, attrs: dict[str, Any]) -> None:
        return self.attrs.update(attrs)

    # docstr-coverage: inherited
    def write(self) -> None:
        if self.store is None:  # pragma: no cover
            raise StoreNotDefinedError("Store must be defined to write")
        if self.store.status == StorageStatus.CLOSE and self.store.mode not in [
            OpeningMode.CREATE,
            OpeningMode.UPDATE,
            OpeningMode.APPEND,
        ]:
            raise StoreNotOpenError("Store must be open and in correct mode to write")
        self.store[join_eo_path(*self.relative_path, self.name)] = self

    def _find_by_dim(self, dims: Iterable[str], shape: Optional[tuple[int, ...]] = None) -> list["EOObject"]:
        for dim_index, dim_name in enumerate(dims):
            if dim_name in self.dims:
                if shape:
                    self_shape = getattr(self, "shape", None)
                    self_dim_index = self.dims.index(dim_name)
                    if not self_shape or shape[dim_index] != self_shape[self_dim_index]:
                        continue
                return [self]
        return []
