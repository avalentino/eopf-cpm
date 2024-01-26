import warnings
from types import MappingProxyType, TracebackType
from typing import (
    TYPE_CHECKING,
    Any,
    Iterable,
    MutableMapping,
    Optional,
    Type,
    Union,
    cast,
)

# TODO replace by something in compute or common utils
import numpy as np

from eopf.common import date_utils, path_utils
from eopf.exceptions import (
    InvalidProductError,
    ProductNotLoaded,
    StoreMissingAttr,
    StoreNotDefinedError,
    StoreNotOpenError,
)
from eopf.product.utils import is_absolute_eo_path, product_relative_path
from eopf.store.mapping_factory import EOMappingFactory

from ..common.constants import OpeningMode
from ..exceptions.errors import ProductAlreadyOpened
from ..exceptions.warnings import EOPFDeprecated, NoMappingFile
from ..store import EOProductStore, StorageStatus
from .eo_group import EOGroup
from .eo_variable import EOVariable

if TYPE_CHECKING:  # pragma: no cover
    from .eo_object import EOObject


class EOProduct(EOGroup):
    """A EOProduct contains EOGroups (and through them, their EOVariables),
    linked to its EOProductStore (if existing).

    Read and write both dynamically or on demand to the EOProductStore.
    It can be used in a dictionary like manner with relative and absolute paths.
    It has personal attributes and both personal and inherited coordinates.

    Parameters
    ----------
    name: str
        name of this product
    storage_driver: Union[str, EOProductStore], optional
        a EOProductStore or a string to create to a EOZarrStore
    attrs: dict[str, Any], optional
        global attributes of this product

    See Also
    --------
    eopf.product.conveniences.init_product
    """

    MANDATORY_FIELD = ("measurements", "coordinates")
    _TYPE_ATTR_STR = "product_type"

    def __init__(
        self,
        name: str,
        storage_driver: Optional[Type[EOProductStore]] = None,
        url: Optional[str] = None,
        attrs: Optional[MutableMapping[str, Any]] = None,
        type: str = "",
        strict: bool = False,
        mapping_factory: Optional[EOMappingFactory] = None,
        **kwargs: Any,
    ) -> None:
        """

        Parameters
        ----------
        name
        storage_driver
        url
        attrs
        type
        strict
        mapping_factory
        kwargs
        """
        if mapping_factory is None:
            mapping_factory = EOMappingFactory(default_mappings=True)
        self._mapping_factory = mapping_factory
        EOGroup.__init__(self, attrs=attrs)
        self._name: str = name
        self._store: Optional[EOProductStore] = None
        self._url: Optional[str] = None
        self._mode: Optional[OpeningMode] = None
        self.__type = ""
        self._strict = strict
        self.__short_names: dict[str, str] = dict()
        self.set_type(type)
        self._is_loaded = False
        self._status = StorageStatus.CLOSE
        if "storage" in kwargs:
            warnings.warn(
                "The EOProduct uses storage_driver instead of storage starting from version 1.4.0",
                EOPFDeprecated,
            )
        if storage_driver is not None:
            if url is not None:
                self._url = url
                self.__set_store(storage=storage_driver(url=url, mapping_factory=mapping_factory, **kwargs))
            else:
                raise StoreMissingAttr("Can't have a store driver without an associated url")
        elif url is not None:
            self._url = url
            self.__set_store(storage=url)

    def __del__(self) -> None:
        self.close()

    def __contains__(self, key: Any) -> bool:
        key = self.short_names.get(key, key)
        if is_absolute_eo_path(key):
            key = product_relative_path(self.path, key)
        return super().__contains__(key)

    def __delitem__(self, key: str) -> None:
        # Support short name to path conversion
        key = self.short_names.get(key, key)
        if key[0] == "/":
            self.__delitem__(key[1:])
        else:
            super().__delitem__(key)
        self._dirty = True

    def __enter__(self) -> "EOProduct":
        return self

    def __exit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc_value: Optional[BaseException],
        traceback: Optional[TracebackType],
    ) -> None:
        self.close()

    def __getitem__(self, key: str) -> "EOObject":
        # Support short name to path conversion
        key = self.short_names.get(key, key)
        return super().__getitem__(key)

    def __repr__(self) -> str:
        return f"[EOProduct]{hex(id(self))}"

    def __setitem__(self, key: str, value: "EOObject") -> None:
        # Support short name to path conversion
        key = self.short_names.get(key, key)
        super().__setitem__(key, value)
        self._dirty = True

    def __str__(self) -> str:
        return self.__repr__()

    def open(
        self,
        *,
        storage_driver: Optional[Type[EOProductStore]] = None,
        url: Optional[str] = None,
        mode: OpeningMode = OpeningMode.OPEN,
        **kwargs: Any,
    ) -> "EOProduct":
        """Setup the store to be readable or writable

        if storage is given, the store is override by the new one.

        Parameters
        ----------
        storage_driver: EOProductStore or str, optional
            the new store or a path url the target file system
        url: str, optional
            path to the product on filesystem
        mode: str, optional
            mode to open the store
        **kwargs: Any
            extra kwargs to open the store
        """
        if self._status == StorageStatus.OPEN:
            raise ProductAlreadyOpened("Can't open an already opened product")

        if storage_driver is not None:
            if url is not None:
                self._url = url
                self.__set_store(storage=storage_driver(url=url))
            else:
                raise StoreMissingAttr("Can't have a store driver without an associated url")
        elif url is not None:
            self._url = url
            self.__set_store(storage=url)
        if self.store is None:
            raise StoreNotDefinedError("Store must be defined to Open an EOProduct")
        self.store.open(mode=mode, **kwargs)
        if mode in [OpeningMode.OPEN, OpeningMode.UPDATE]:
            attributes = self.store[""].attrs
            self.attrs.update(attributes)
            if "properties" in attributes.keys() and "eopf:type" in attributes["properties"].keys():
                self.set_type(attributes["properties"]["eopf:type"])
            else:
                self.set_type("")
        if not self._strict and mode in [OpeningMode.OPEN, OpeningMode.UPDATE]:
            if "coordinates" not in self:
                warnings.warn("No coordinate group in product read. Implicitly added.")
                self["coordinates"] = EOGroup()
            else:
                # TODO : load_file all coordinates
                self["coordinates"] = self["coordinates"]
        self._mode = mode
        self._status = StorageStatus.OPEN
        return self

    def is_open(self) -> bool:
        return self._status == StorageStatus.OPEN

    def write(self) -> None:
        if self._mode in [OpeningMode.UPDATE, OpeningMode.CREATE, OpeningMode.CREATE_OVERWRITE, OpeningMode.APPEND]:
            if self.store is None:
                raise StoreNotDefinedError("Store must be defined to write an EOProduct")
            if self.store.status == StorageStatus.CLOSE:
                raise StoreNotOpenError("Store must be open to write the EOProduct")
            self.store.write_attrs("", attrs=self.attrs)
            # then go for sub groups and sub variables
            for name in self:
                self[name].write()
            # Do some finalization on store level in case of asynchrnuous stuff ( delayed)
            self.store.write()
            self._dirty = False
        else:
            warnings.warn("Can't write a product not in compatible mode")

    def close(self) -> None:
        if self.is_open():
            if self.store is not None and self.store.is_open():
                self.store.close()
            self._status = StorageStatus.CLOSE

    def add_group(self, name: str, attrs: dict[str, Any] = {}, dims: tuple[str, ...] = tuple()) -> "EOGroup":
        key = self.short_names.get(name, name)
        return super().add_group(key, attrs, dims)

    def add_variable(self, name: str, data: Optional[Any] = None, **kwargs: Any) -> "EOVariable":
        key = self.short_names.get(name, name)
        return super().add_variable(key, data, **kwargs)

    def get_default_file_name_no_extension(self) -> str:
        """
        get the default filename using the convention :
            - Take eopf:type or internal product_type (8 characters, see #97)
            - Add "_"
            - Take start_datetime as YYYYMMDDTHHMMSS
            - Add "_"
            - Take end_datetime and start_datetime and calculate the difference in seconds (between 0000 to 9999)
            - Add "_"
            - Take the last character of "platform"  (A or B)
            - Take sat:relative_orbit (between 000 and 999)
            - Add "_"
            - Take eopf:timeline: if it is NRT or 24H or STC, add "T";  if it is NTC, add "S"
            - Generate CRC on 3 characters
            - Add "."
            - Add "cog" or "nc" or "zarr" or "SAFE" depending of the chosen format
        """
        _req_attr_in_properties = ["start_datetime", "end_datetime", "platform", "sat:relative_orbit", "eopf:timeline"]
        filename = ""
        # get the product type
        product_type: str = self.product_type
        # get the properties attribute dict
        attributes_dict: dict[str, Any] = self.attrs
        if "properties" not in attributes_dict:
            raise StoreMissingAttr("Missing [properties] in attributes")
        attributes_dict_properties = attributes_dict["properties"]
        for attrib in _req_attr_in_properties:
            if attrib not in attributes_dict_properties:
                raise StoreMissingAttr(
                    f"Missing one required property in product to generate default filename : {attrib}",
                )
        start_datetime = attributes_dict_properties["start_datetime"]
        start_datetime_str = date_utils.get_date_yyyymmddthhmmss_from_tm(
            date_utils.get_datetime_from_utc(start_datetime),
        )
        end_datetime = attributes_dict_properties["end_datetime"]
        duration_in_second = int(
            (
                date_utils.get_datetime_from_utc(end_datetime) - date_utils.get_datetime_from_utc(start_datetime)
            ).total_seconds(),
        )
        platform_unit = attributes_dict_properties["platform"][-1]
        relative_orbit = attributes_dict_properties["sat:relative_orbit"]
        timeline_tag = "X"
        if attributes_dict_properties["eopf:timeline"] in ["NR", "NRT", "NRT-3h"]:
            timeline_tag = "T"
        elif attributes_dict_properties["eopf:timeline"] in ["ST", "24H", "STC", "Fast-24h"]:
            timeline_tag = "_"
        elif attributes_dict_properties["eopf:timeline"] in ["NTC", "NT"]:
            timeline_tag = "S"
        else:
            raise StoreMissingAttr("Unrecognized eopf:timeline attribute, should be NRT/24H/STC/NTC")
        crc = np.random.randint(100, 999, 1)[0]
        filename = (
            f"{product_type}_{start_datetime_str}_{duration_in_second:04d}_{platform_unit}{relative_orbit:03d}_"
            f"{timeline_tag}{crc}"
        )
        return filename

    def compute(self) -> None:
        """Ensures that all eovariables are computed"""

        if self.store is None:
            raise StoreNotDefinedError("Store must be defined")
        if self.store.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open")
        if not self._is_loaded:
            raise ProductNotLoaded("Product must be loaded, to ensure all variables have been discovered")

        attr_needed = ["sep", "iter", "is_group"]
        for attr in attr_needed:
            try:
                getattr(self.store, attr)
            except AttributeError:
                raise StoreMissingAttr(f"Store {self.store} is missing attribute: {attr}")

        def _recursive_load(level: list[str]) -> None:
            if len(level) == 1:
                node_path = ""
            else:
                node_path = path_utils.join_path(*level, sep=self.store.sep)  # type: ignore
            if self.store.is_group(node_path):  # type: ignore
                # load_file each sublevel
                for sublevel in self.store.iter(path_utils.join_path(*level, sep=self.store.sep)):  # type: ignore
                    _recursive_load([*level, sublevel])
            else:
                # call compute of each eovariable
                self[node_path] = self[node_path].compute()  # type: ignore

        _recursive_load([""])

    @property
    def coordinates(self) -> MappingProxyType[str, "EOObject"]:
        """EOGroup: Coordinates mandatory group"""
        coords = self["coordinates"]

        if not isinstance(coords, EOGroup):  # pragma: no cover (theorically impossible)
            if self._strict:
                raise InvalidProductError("coordinates must be defined at product level and must be an EOGroup")
            else:
                warnings.warn("No coordinate group in product. Returning a placeholder group.")
                return MappingProxyType({"/": EOGroup()})
        return MappingProxyType({"/": coords})

    def is_valid(self) -> bool:
        """Check if the product is a valid eopf product

        Returns
        -------
        bool

        See Also
        --------
        EOProduct.validate"""
        return all(key in self for key in self.MANDATORY_FIELD)

    # docstr-coverage: inherited
    def load(self) -> None:
        """
        Load all the variable in memory
        Need a store
        Returns
        -------

        """
        if self.store is None:
            raise StoreNotDefinedError("Store must be defined")
        if self.store.status == StorageStatus.CLOSE:
            raise StoreNotOpenError("Store must be open")
        self._is_loaded = True
        return super().load()

    # docstr-coverage: inherited
    @property
    def name(self) -> str:
        return self._name

    # docstr-coverage: inherited
    @property
    def path(self) -> str:
        return "/"

    # docstr-coverage: inherited
    @property
    def product(self) -> "EOProduct":
        return self

    # docstr-coverage: inherited
    @property
    def relative_path(self) -> Iterable[str]:
        return []

    def set_type(self, type: str, short_names: Optional[dict[str, str]] = None) -> None:
        self.product_type: str = type
        if short_names is None:
            short_names = dict()
            if type not in ["", " ", "\x00"]:
                try:
                    mapping = self._mapping_factory.get_mapping(product_type=type)
                    for data_mapping in mapping["data_mapping"]:
                        if "short_name" in data_mapping and data_mapping.get("target_path", "") not in ["", "/"]:
                            short_names[data_mapping["short_name"]] = data_mapping["target_path"]
                except KeyError:
                    warnings.warn(NoMappingFile(f"No mapping for {type}"))
        self.__short_names = short_names

    @property
    def short_names(self) -> dict[str, str]:
        return self.__short_names

    # docstr-coverage: inherited
    @property
    def store(self) -> Optional[EOProductStore]:
        return self._store

    def tree(self, interactive: bool = True, detailed: bool = False) -> None:
        """Display the hierarchy of the product.
        Default to an interactive html representation  in interactive shell (ex : JupyterHub).
        If unavailable will print to console (STDOUT).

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

    def validate(self) -> None:
        """check if the product is a valid eopf product, raise an error if is not a valid one

        Raises
        ------
        InvalidProductError
            If the product not follow the harmonized common data model

        See Also
        --------
        EOProduct.is_valid
        """
        if not self.is_valid():
            raise InvalidProductError(f"Invalid product {self}, missing mandatory groups.")

    # docstr-coverage: inherited

    def _add_local_variable(self, name: str = "", data: Any = None, new_eo: bool = True, **kwargs: Any) -> "EOVariable":
        if self._strict:
            raise InvalidProductError("Products can't directly store variables.")
        else:
            return super()._add_local_variable(name, data, **kwargs)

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
                for name, value in v[1].coordinates.items():
                    print(f"{indent}        {name}")

        for g in group.groups:
            print(f"{indent}├───Group {g[0]}")
            self._create_structure(g, level + 2, detailed)

    def _init_similar(self) -> "EOProduct":
        attrs = {k: v for (k, v) in self.attrs.items() if k != "_ARRAY_DIMENSIONS"}
        return EOProduct(self.name, attrs=attrs)

    def _find_highest_resolution_variable(self, variables: Optional[list[str]] = None) -> Optional["EOVariable"]:
        return cast(EOGroup, self.measurements)._find_highest_resolution_variable(variables)

    @property
    def _is_root(self) -> "bool":
        return True

    def _repr_html_(self) -> str:
        if self.store is not None and self.store.status == StorageStatus.CLOSE:
            warnings.warn("store closed, it will be ignored in html repr")

        from eopf.product.rendering import renderer

        return renderer("product.html", product=self)

    def _subset(
        self,
        region: tuple[int, int, int, int],
        reference: str = "",
        variables: Optional[list[str]] = None,
    ) -> "EOProduct":
        if variables is None:
            variables = []
        return cast(EOProduct, super()._subset(region, reference, variables))

    def __set_store(self, storage: Optional[Union[str, EOProductStore]] = None) -> None:
        from eopf.store.zarr import EOZarrStore

        if isinstance(storage, str):
            self._store = EOZarrStore(storage)
        elif isinstance(storage, EOProductStore):
            self._store = storage
        elif storage is not None:
            raise TypeError(f"{type(storage)} can't be used to instantiate EOProductStore.")
