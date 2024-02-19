import warnings
from collections.abc import MutableMapping
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Iterable,
    Iterator,
    List,
    Optional,
    Tuple,
    Union,
    cast,
)

import dask
import dask.array as da
import numpy as np

from eopf.common import path_utils
from eopf.exceptions import EOGroupExistError, StoreNotDefinedError
from eopf.product.utils import (
    bbox_block,
    downsplit_eo_path,
    is_absolute_eo_path,
    norm_eo_path,
    product_relative_path,
)

from ..exceptions.errors import (
    EOGroupInvalidRequestError,
    EOGroupResolutionError,
    EOProductError,
    MissingArgumentError,
)
from .eo_object import EOObject

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.eo_product import EOProduct

    from .eo_variable import EOVariable


class EOGroup(EOObject, MutableMapping[str, "EOObject"]):
    """Abstract class implemented by EOProduct and EOGroup.
    Storage of EOVariable and EOGroup, linked to their EOProduct's EOProductStore (if existing).
    Read and write both dynamically, or on demand to the EOProductStore.
    Can be used in a dictionary like manner with relatives and absolutes paths.

    Parameters
    ----------
    attrs: dict[str, Any], optional
        Attributes to assign
    """

    def __init__(
        self,
        name: str = "",
        parent: Optional["EOGroup"] = None,
        variables: Optional[MutableMapping[str, "EOVariable"]] = None,
        attrs: Optional[MutableMapping[str, Any]] = None,
        dims: tuple[str, ...] = tuple(),
    ) -> None:
        self._groups: dict[str, "EOGroup"] = {}
        self._attrs: dict[str, Any] = dict(attrs) if attrs is not None else {}
        # Add variables
        self._variables: dict[str, "EOVariable"] = dict()
        if variables is None:
            variables = dict()
        else:
            if not isinstance(variables, MutableMapping):
                raise TypeError("dataset parameters must be a MutableMapping")
            for key in variables:
                if not isinstance(key, str):
                    raise TypeError(f"The dataset key {str(key)} is type {type(key)} instead of str")
        # Need to init the EOObject after attr sets
        EOObject.__init__(self, name, parent, dims=dims)
        for var_name in variables:
            self[var_name] = variables[var_name]

    def __getitem__(self, key: str) -> "EOObject":
        return self._get_item(key)

    def __setitem__(self, key: str, value: "EOObject") -> None:
        if key == "":
            raise KeyError("Invalid key")
        # register_requested_parameter as dirty to overwrite output when writing
        self._dirty = True
        if is_absolute_eo_path(key):
            self.product[product_relative_path(self.path, key)] = value
            return
        # fixme should probably register_requested_parameter the product and path
        key, subkeys = downsplit_eo_path(key)
        if subkeys:
            sub_container = self[key]
            if not isinstance(sub_container, EOGroup):  # sub_container is a EOVariable
                raise KeyError(
                    f"{key} refers to an EOVariable that doesn't support item "
                    f"assignment with an EOObject ( xarray.DataArray)",
                )
            sub_container[subkeys] = value
            return

        if isinstance(value, EOGroup):
            self._add_local_group(key, value)
        else:
            self._add_local_variable(key, value)

    def __iter__(self) -> Iterator[str]:
        yield from self._groups
        yield from self._variables
        if self.store is None:
            return
        from eopf.store.abstract import StorageStatus

        if self.store.status == StorageStatus.CLOSE:
            warnings.warn("`for in` statement can't check store")
            return
        for key in self.store.iter(self.path):
            if key not in self._groups and key not in self._variables:
                yield key

    def _get_item(self, key: str) -> "EOObject":
        """find and return eovariable or eogroup from the given key.

        if store is defined and key not already loaded in this group,
        data is loaded from it.

        Parameters
        ----------
        key: str
            name of the eovariable or eogroup

        Returns
        -------
        EOObject
        """
        from eopf.store.abstract import StorageStatus

        if self.store is not None and self.store.status == StorageStatus.CLOSE:
            warnings.warn("store closed, it will be ignored")

        if is_absolute_eo_path(key):
            return self.product._get_item(product_relative_path(self.path, key))

        key, subkey = downsplit_eo_path(key)

        if subkey is None and key in self._variables:
            return self._variables[key]

        item: Optional["EOObject"] = None

        if key not in self._groups and (self.store is None or self.store.status == StorageStatus.CLOSE):
            raise KeyError(f"Invalid EOGroup item name {key}")
        elif key in self._groups:
            item = self._groups[key]
        elif self.store is not None:
            from .eo_variable import EOVariable

            item = self.store[self._store_key(key)]
            if isinstance(item, EOGroup):
                self._add_local_group(key, item)
            elif isinstance(item, EOVariable):
                self._add_local_variable(key, item, new_eo=False)
            else:
                raise TypeError("Not supported type")

        if subkey is not None:
            if not isinstance(item, EOGroup):
                raise KeyError(f"Item {key}/{subkey} is not a Group")
            return item[subkey]
        if item is None:
            raise EOProductError("Item cannot be None !!!")
        return item

    def __delitem__(self, key: str) -> None:
        if is_absolute_eo_path(key):
            raise KeyError("__delitem__ can't take an absolute path as argument")
        if key in self._variables:
            del self._variables[key]
            # register_requested_parameter as dirty to overwrite output when writing
            self._dirty = True
            return
        name, keys = downsplit_eo_path(key)

        if keys is None:
            if name in self._groups:
                # register_requested_parameter as dirty to overwrite output when writing
                self._dirty = True
                del self._groups[name]
            if self.store is not None and (store_key := self._store_key(name)) in self.store:
                # register_requested_parameter as dirty to overwrite output when writing
                self._dirty = True
                del self.store[store_key]
        else:
            sub_container = self[name]
            if not isinstance(sub_container, EOGroup):  # sub_container is a EOVariable
                raise KeyError(
                    f"{key} refers to an EOVariable that doesn't support item deletion thought "
                    f"a container ( xarray.DataArray )",
                )
            del sub_container[keys]
            # register_requested_parameter as dirty to overwrite output when writing
            self._dirty = True

    def __len__(self) -> int:
        return len(set(self))

    def __str__(self) -> str:
        return self.__repr__()

    def __repr__(self) -> str:
        return f"[EOGroup]{hex(id(self))}"

    def _repr_html_(self, prettier: bool = True) -> str:  # pragma: no cover
        """Returns the html representation of the current group displaying the tree.

        Parameters
        ----------
        prettier: str
            Flag for using SVG as label for each Product, Group, Variable, Attribute.
        """
        from eopf.store.abstract import StorageStatus

        if self.store is not None and self.store.status == StorageStatus.CLOSE:
            warnings.warn("store closed, it will be ignored in html repr")

        from .rendering import renderer

        css_file_path = "eopf/product/templates/static/css/style.css"

        with open(css_file_path, "r") as css_file:
            css_content = css_file.read()

        css_str = f"<style>{css_content}</style>\n"
        rendered_template = renderer("group.html", group=self, prettier=prettier)
        final_str = css_str + rendered_template

        return final_str

    def to_product(self) -> "EOProduct":
        """Convert this group to a product

        Returns
        -------
        EOProduct
        """
        raise NotImplementedError

    def _init_similar(self) -> "EOGroup":
        attrs = {k: v for (k, v) in self.attrs.items() if k != "_ARRAY_DIMENSIONS"}
        return EOGroup(self.name, attrs=attrs)

    def _find_by_dim(self, dims: Iterable[str], shape: Optional[tuple[int, ...]] = None) -> list["EOObject"]:
        var_found = super()._find_by_dim(dims, shape)
        for path in self:
            var_found += self[path]._find_by_dim(dims, shape)
        return var_found

    def __getattr__(self, attr: str) -> "EOObject":
        if attr in self:
            return self[attr]
        raise AttributeError(attr)

    def __contains__(self, key: Any) -> bool:
        from eopf.store.abstract import StorageStatus

        if self.store is not None and self.store.status == StorageStatus.CLOSE:
            warnings.warn("`in` statement can't check store")
        if is_absolute_eo_path(key):
            raise KeyError("__contains__ can't take an absolute path as argument")
        direct_key, subkey = downsplit_eo_path(key)
        if direct_key in self._variables:
            return subkey is None

        if direct_key in self._groups:
            if subkey is None:
                return True
            else:
                return subkey in self._groups[direct_key]

        return (
            self.store is not None
            and self.store.is_open()
            and any(key == store_key for store_key in self.store.iter(self.path))
        )

    def _store_key(self, key: str) -> str:
        """Helper to construct a store specific path of a sub object.

        Parameters
        ----------
        key: str
            sub object name

        Returns
        -------
        str
            path value with store based separator

        Raises
        ------
        StoreNotDefinedError
            If this object doesn't have a Store.
        """
        if self.store is None:
            raise StoreNotDefinedError("Store must be defined")
        from eopf.product import EOProduct

        if isinstance(self, EOProduct):
            name = key
        else:
            name = path_utils.join_path(self.name, key, sep=self.store.sep)
        return path_utils.join_path(*self.relative_path, name, sep=self.store.sep)

    def _recursive_add(self, path: str, add_local_method: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """Recursively got through the path , adding group as needed,
        then add it to the local container using add_local_method

        Parameters
        ----------
        path: str
            path of the new EOObject.
        add_local_method: Callable[..., Any]
            methode used to add locally the new EOObject
        *args: Any
            Positionals arguments of add_local_method additional to the name
        **kwargs: Any
            Named arguments of add_local_method additional to the name

        Returns
        -------
        EOObject
            newly created EOObject.

        Raises
        ------
        EOObjectExistError
            If an object already exist at this path.
        """
        path, keys = downsplit_eo_path(path)

        if keys is None:
            if path in self:
                raise EOGroupExistError(f"Object {path} already exist in {self.name}")
            return add_local_method(self, path, *args, **kwargs)

        if path in self._groups:
            group = self._groups[path]
        else:
            group = self._add_local_group(path)
        return group._recursive_add(keys, add_local_method, *args, **kwargs)

    def _recognize_child_group(self, group: "EOGroup", name: str = "") -> None:
        """
        Set this group as a child, basically when getting a group from a store it doesn't belong to anybody
        We then have to recognize descenders
        EOGroup
            newly created EOGroup

        Raises
        ------
        EOObjectExistError
            If an object is already a descendant exist at this path.
        """
        if name == "":
            name = group.name
        if name == "":
            raise EOGroupInvalidRequestError("group name can't be empty")
        group._repath(name, self)

    def _add_local_group(self, name: str = "", group: Optional["EOGroup"] = None, **kwargs: Any) -> "EOGroup":
        """Add a group local to the EOGroup. Does not support paths and recursively adding subgroups.

        Returns
        -------
        EOGroup
            newly created EOGroup

        Raises
        ------
        EOObjectExistError
            If an object already exist at this path.
        """

        if group is None:
            group = EOGroup(**kwargs)
        if name == "":
            name = group.name
        if name == "":
            raise EOGroupInvalidRequestError("group name can't be empty")
        self._recognize_child_group(group, name)
        # Add it to the memory group list
        self._groups[name] = group
        return group

    def _recognize_child_variable(self, variable: "EOVariable", name: str = "") -> None:
        if name == "":
            name = getattr(variable, "name", "")
        if name == "":
            raise EOGroupInvalidRequestError("variable name can't be empty")
        variable._repath(name, self)

    def _add_local_variable(
        self,
        name: str = "",
        data: Optional[Any] = None,
        new_eo: bool = True,
        **kwargs: Any,
    ) -> "EOVariable":  # pragma: no cover
        """Add a variable local to the EOVariable. Does not support paths and recursively adding subgroups.

        The given data is copied to create the new EOVariable object.

        Parameters
        ----------
        name: str
            name of the variable to add
        data: any, optional
            data to use for the variable, should be a type accepted by xarray.DataArray
        **kwargs: any
            extra arguments accepted by :obj:`eopf.product.EOVariable`

        Returns
        -------
        EOVariable
            newly created EOVariable

        Raises
        ------
        EOObjectExistError
            If an object already exist at this path.
        InvalidProductError
            If you store a variable locally to a product.
        """
        from .eo_variable import EOVariable

        if name == "":
            name = getattr(data, "name", "")
        if name == "":
            raise EOGroupInvalidRequestError("variable name can't be empty")
        if new_eo or not isinstance(data, EOVariable):
            variable = EOVariable(name, data, self, **kwargs)
        else:
            self._recognize_child_variable(data, name)
            variable = data
        self._variables[name] = variable

        return variable

    def add_group(
        self,
        name: str,
        attrs: dict[str, Any] = {},
        dims: tuple[str, ...] = tuple(),
    ) -> "EOGroup":
        """Construct and add an EOGroup to this container

        If store is defined and open, the group is directly written by the store.
        Coordinates should be register_requested_parameter in the given key-value pair format:
        {"path/under/coordinates/group" : array_like}.
        About dimension, if a value is a path under the coordinates group, the coordinates is automatically associated.

        Parameters
        ----------
        name: str
            name of the future group
        attrs: dict[str, Any], optional
            attributes to assign to the new group
        dims: tuple[str, ...], optional
            dimensions to assign

        Returns
        -------
        EOGroup
            newly created EOGroup

        Raises
        ------
        EOObjectExistError
            If an object already exist at this path.
        """

        def local_adder(subcontainer: EOGroup, name: str) -> "EOGroup":
            return subcontainer._add_local_group(name, attrs=attrs, dims=dims)

        # register_requested_parameter as dirty to overwrite output when writing
        self._dirty = True

        if is_absolute_eo_path(name):
            return self.product.add_group(product_relative_path(self.path, name))

        # We want the method of the subtype.
        return self._recursive_add(norm_eo_path(name), local_adder)

    def tree(self, interactive: bool = True, detailed: bool = False) -> None:
        """Display the hierarchy of the product.
        Default to an interactive html representation  in interactive shell (ex : JupyterHub).
        If unavailable, print to console (STDOUT).

        Parameters
        ----------
        interactive: bool, optional
            prefer an interactive html representation to a console print.
        """
        try:  # pragma: no cover
            from IPython import display, get_ipython
            from IPython.terminal.interactiveshell import TerminalInteractiveShell

            py_type = get_ipython()  # Recover python environment from which this is used
            if interactive and py_type and not isinstance(py_type, TerminalInteractiveShell):
                # Return EOProduct if environment is interactive
                display.display(display.HTML(self._repr_html_()))
                return
        except ModuleNotFoundError:  # pragma: no cover
            import warnings

            warnings.warn("IPython not found")
        # Iterate and print EOProduct structure otherwise (CLI)
        if detailed:
            self._create_structure(self, level=0, detailed=True)
        else:
            self._create_structure(self, level=0, detailed=False)
        return

    def _create_structure(self, group: Union["EOGroup", tuple[str, "EOGroup"]], level: int, detailed: bool) -> None:
        if isinstance(group, tuple):
            group = group[1]
        if level > 0:
            indent = "|" + " " * level
        else:
            indent = ""
        for v in group.variables:
            print(f"{indent}└───Variable {v[0]}")
            # display details about variables
            if detailed:
                print(f"{indent}     Attributes:")
                for name, value in v[1].attrs.items():
                    print(f"{indent}        {name}:{value}")
                print(f"{indent}     Data:")
                print(f"{indent}        {v[1].data}")
                print(f"{indent}     Dimensions:")
                print(f"{indent}        {v[1].dims}")
                print(f"{indent}     Coordinates:")
                if hasattr(v[1], "coordinates"):
                    for name, value in v[1].coordinates.items():
                        print(f"{indent}        {name}")

        for g in group.groups:
            print(f"{indent}├───Group {g[0]}")
            self._create_structure(g, level + 2, detailed)

    def add_variable(self, name: str, data: Optional[Any] = None, **kwargs: Any) -> "EOVariable":
        """Construct and add an EOVariable to this container.

        If store is defined and open, the variable is directly written by the store.

        Parameters
        ----------
        name: str
            name of the future variable
        data: any, optional
            data to use for the variable, should be a type accepted by xarray.DataArray
        **kwargs: any
            extra arguments accepted by :obj:`eopf.product.EOVariable`

        Returns
        -------
        EOVariable
            newly created EOVariable

        Raises
        ------
        EOObjectExistError
            If an object already exist at this path.

        See Also
        --------
        xarray.DataArray
        """

        def local_adder(subcontainer: EOGroup, name: str, data: Optional[Any], **kwargs: Any) -> "EOVariable":
            return subcontainer._add_local_variable(name, data, **kwargs)

        # register_requested_parameter as dirty to overwrite output when writing
        self._dirty = True

        if is_absolute_eo_path(name):
            return self.product.add_variable(product_relative_path(self.path, name), data=data, **kwargs)

        # We want the method of the subtype.
        return self._recursive_add(norm_eo_path(name), local_adder, data, **kwargs)

    def determine_pixel_region(
        self,
        reference: "EOVariable",
        geo_region: tuple[float, ...],
    ) -> tuple[int, int, int, int]:
        """
        Determines a pixel box from a geo box.

        Parameters
        ----------
        reference:
            variable with coordinates that shall be used for determining the geo region
        geo_region:
            geo box as tuple lon,lat,width,height, width,height positive

        Returns
        -------
        pixel region as x,y,w,h
        """
        coordinate_names = reference.attrs.get("coordinates")
        if coordinate_names is not None:
            y_varname, x_varname = coordinate_names.split(" ")[-2:]
        else:
            y_varname, x_varname = "lat", "lon"

        coord_group: Optional[EOObject] = self.product["coordinates"]
        if not isinstance(coord_group, EOGroup):
            raise EOProductError("No coordinate found on product !!")
        x_var = coord_group._find_coordinate(x_varname, reference)
        y_var = coord_group._find_coordinate(y_varname, reference)
        if x_var is None:
            raise EOGroupInvalidRequestError(f"Can't find coordinates for {x_varname}")
        if y_var is None:
            raise EOGroupInvalidRequestError(f"Can't find coordinates for {y_varname}")
        if len(x_var.data.shape) == 1 and len(y_var.data.shape) == 1:
            # 1-D coordinate variables
            x_data = x_var.data.compute()
            y_data = y_var.data.compute()
            x_pos = np.arange(x_var.data.shape[0])
            if x_varname.startswith("lon"):
                # handles antimeridian
                i_min = np.min(x_pos[(x_data - geo_region[0]) % 360.0 <= 180.0])
                i_max = np.max(x_pos[(x_data - (geo_region[0] + geo_region[2])) % 360.0 > 180.0])
            else:
                i_min = np.min(x_pos[(x_data >= geo_region[0])])
                i_max = np.max(x_pos[(x_data <= (geo_region[0] + geo_region[2]))])
            # TODO handle descending orbits
            y_pos = np.arange(y_var.data.shape[0])
            if y_var[0] > y_var[1]:
                j_min = np.min(y_pos[y_data <= (geo_region[1] + geo_region[3])])
                j_max = np.max(y_pos[y_data >= geo_region[1]])
            else:
                j_min = np.min(y_pos[y_data >= geo_region[1]])
                j_max = np.max(y_pos[y_data <= (geo_region[1] + geo_region[3])])
            return i_min, j_min, i_max - i_min + 1, j_max - j_min + 1
        else:
            # 2-D coordinate variables
            # create 3-D dask array of shape (4,num_blocks_y,num_blocks_x)
            boxes_raw = da.map_blocks(
                bbox_block,
                x_var.data,
                y_var.data,
                chunksize=x_var.data.chunksize,
                region=geo_region,
                is_geographic=x_varname.startswith("lon"),
                new_axis=[0],
                meta=np.array([], dtype=np.int32),
            )
            # create pair of two dask arrays with shape (4) each
            # only the first two values of the first array and the last two values of the last array have meaning
            extrema = dask.compute(da.nanmin(boxes_raw, axis=(1, 2)), da.nanmax(boxes_raw, axis=(1, 2)))
            # convert extrema to x_min, y_min, width, height
            return extrema[0][0], extrema[0][1], extrema[1][2] - extrema[0][0] + 1, extrema[1][3] - extrema[0][1] + 1

    def load(self) -> None:
        """Load all the product in memory

        The store must be open

        Parameters
        ----------

        Raises
        ------
        StoreNotDefinedError
            Trying to read without a store
        StoreNotOpenError
            Trying to read in a closed store

        See Also
        --------
        EOProduct.open
        EOProduct.write
        """

        if self.store is None:  # pragma: no cover
            raise StoreNotDefinedError("Store must be defined")
        for key in self:
            eo_object = self[key]
            if isinstance(eo_object, EOGroup):
                eo_object.load()

    def write(self) -> None:
        """Write non synchronized subgroups, variables to the store

        the store must be opened to work

        Parameters
        ----------


        Raises
        ------
        StoreNotDefinedError
            Trying to write without a store
        StoreNotOpenError
            Trying to write in a closed store

        See Also
        --------
        EOProduct.open
        EOProduct.load_file
        """
        if self.store is None:  # pragma: no cover
            raise StoreNotDefinedError("Store must be defined to write group")
        # this write self to store
        super().write()
        # then go for sub groups and sub variables
        for name in self:
            self[name].write()
        self._dirty = False

    def subset(
        self,
        region: Optional[tuple[int, int, int, int]] = None,
        geo_region: Optional[tuple[float, ...]] = None,
        variables: Optional[list[str]] = None,
        reference: Optional[str] = None,
    ) -> "EOGroup":
        """
        Creates a spatial subset and/or band subset of this EOGroup.

        At least one of region, geo_region, and variables shall be specified.
        Unless specified as parameter reference is the variable in measurements with the highest resolution.

        Parameters
        ----------
        region: tuple
            pixel region as string x,y,w,h, w,h positive, optional
        geo_region: tuple
            geo box as string lon,lat,width,height, width,height positive, optional
        variables: list[str]
            list of variable short names to include, optional
        reference: str
            short name of measurement variable to be used for the geometry, optional

        Returns
        -------
        New EOGroup with selected extent and/or measurement variables
        """
        from .eo_variable import EOVariable

        if region is None and geo_region is None and variables is None:
            raise MissingArgumentError("either region or variables expected as parameter to Subset")
        ref_var: Optional[EOVariable]
        if reference:
            ref_var = cast(EOVariable, self.product[reference])
        else:
            ref_var = self._find_highest_resolution_variable(variables=variables)
            if ref_var is None:
                raise EOGroupResolutionError("no 2-D measurements variable found as reference resolution")
        if geo_region is not None:
            geo_box = geo_region
            if geo_box[2] <= 0 or geo_box[3] <= 0:
                raise EOGroupResolutionError(f"non-positive extent in region {geo_region}")
            pixel_box = self.determine_pixel_region(ref_var, geo_box)
        elif region:
            pixel_box = region
            if pixel_box[2] <= 0 or pixel_box[3] <= 0:
                raise EOGroupResolutionError(f"non-positive extent in region {region}")
        else:
            raise EOGroupResolutionError("Missing region information")
        return self._subset(pixel_box, ref_var.path, variables)

    def walk(self) -> Iterator["EOObject"]:
        """Iterate over all the internal hierarchy of this EOGroup

        After yielding an EOGroup, all the internal hierarchy of this one
        if yield too.

        Yields
        ------
        EOObject
        """

        for value in self.values():
            yield value
            if isinstance(value, EOGroup):
                yield from value.walk()

    @property
    def attrs(self) -> dict[str, Any]:
        """dict[str, Any]: Attributes defined by this object"""
        return self._attrs

    @property
    def groups(self) -> Iterator[tuple[str, "EOGroup"]]:
        """Iterator over the sub EOGroup of this EOGroup"""
        from eopf.store.abstract import StorageStatus

        for key, value in self._groups.items():
            yield key, value
        if self.store is not None and self.store.status == StorageStatus.OPEN:
            path_list: List[Tuple[str, str]] = []
            for key in self.store.iter(self.path):
                path = path_utils.join_path(self.path, key)
                if key not in self._groups and self.store.is_group(path):
                    path_list.append((key, path))
            for key, path in path_list:
                yield key, self[path]
        elif self.store is not None and self.store.status == StorageStatus.CLOSE:
            warnings.warn("`for in` statement can't check store")

    @property
    def variables(self) -> Iterator[tuple[str, "EOVariable"]]:
        """Iterator over the couples variable_name, EOVariable of this EOGroup"""
        from eopf.store.abstract import StorageStatus

        for key, value in self._variables.items():
            yield key, value
        if self.store is not None and self.store.status == StorageStatus.OPEN:
            path_list: List[Tuple[str, str]] = []
            for key in self.store.iter(self.path):
                path = path_utils.join_path(self.path, key)
                if key not in self._variables and self.store.is_variable(path):
                    path_list.append((key, path))
            for key, path in path_list:
                yield key, self[path]
        elif self.store is not None and self.store.status == StorageStatus.CLOSE:
            warnings.warn("`for in` statement can't check store")

    def _find_highest_resolution_variable(self, variables: Optional[list[str]] = None) -> Optional["EOVariable"]:
        reference = None
        for _, v in self.variables:
            path = v.path
            short_name = v.attrs.get("short_name")
            # skip variable with neither path nor short name is in selected variables
            if variables is not None and path not in variables and (short_name is None or short_name not in variables):
                continue
            if v.has_higher_resolution(reference):
                reference = v
        for _, g in self.groups:
            group_reference = g._find_highest_resolution_variable(variables)
            if group_reference is not None and group_reference.has_higher_resolution(reference):
                reference = group_reference
        return reference

    def _ipython_key_completions_(self) -> list[str]:  # pragma: no cover
        return [key for key in self.keys()]

    @property
    def _is_root(self) -> "bool":
        return False

    def _find_coordinate(self, var_name: str, reference: "EOVariable") -> Optional["EOVariable"]:
        v = None
        for n, v in self.variables:
            if n.startswith(var_name) and (
                v.dims == reference.dims or (len(v.dims) == 1 and v.dims[0] in reference.dims)
            ):
                return v
        for n, g in self.groups:
            v = g._find_coordinate(var_name, reference)
            if v is not None:
                return v
        return v

    @staticmethod
    def _keep_var(var_path: str, var_short_name: Optional[str], variables_to_be_kept: List[str]) -> bool:
        """Determine wether a variable should be kept in the subset,
        based on a list of variables to be kept"""

        # variables from coordinates should not be removed
        if var_path.startswith("/coordinates"):
            return True

        # check the var full path
        if var_path in variables_to_be_kept:
            return True

        # check the var short name
        if var_short_name is not None:
            if var_short_name in variables_to_be_kept:
                return True

        return False

    def _subset(
        self,
        region: tuple[int, int, int, int],
        reference: str = "",
        variables: Optional[list[str]] = None,
    ) -> "EOGroup":
        output = self._init_similar()
        retrieved_data: EOObject
        for n, v in self.variables:
            # subsetting by list of variables
            if (variables is not None) and (len(variables) > 0):
                if not EOGroup._keep_var(v.path, v.attrs.get("short_name", None), variables):
                    continue

            # subsetting by region
            retrieved_data = v.subset(region, reference=reference, variables=variables)
            if len(retrieved_data) > 0:
                output[n] = retrieved_data
        for n, g in self.groups:
            retrieved_data = g._subset(region, reference, variables)
            if len(retrieved_data) > 0:
                output[n] = retrieved_data
        return output
