import copy
import warnings
from types import TracebackType
from typing import TYPE_CHECKING, Any, Iterable, MutableMapping, Optional, Type, cast

# TODO replace by something in compute or common utils
import numpy as np

from eopf.common import date_utils
from eopf.common.file_utils import AnyPath
from eopf.exceptions import InvalidProductError, StoreMissingAttr
from eopf.exceptions.errors import MappingMissingError
from eopf.exceptions.warnings import EOPFDeprecated, NoMappingFile
from eopf.logging import EOLogging
from eopf.product.eo_group import EOGroup
from eopf.product.eo_variable import EOVariable
from eopf.product.utils.eopath_utils import is_absolute_eo_path, product_relative_path
from eopf.store import StorageStatus
from eopf.store.mapping_manager import EOPFAbstractMappingManager, EOPFMappingManager

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.eo_object import EOObject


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
    """

    MANDATORY_FIELD = ("measurements",)
    _TYPE_ATTR_STR = "product_type"

    def __init__(
        self,
        name: str,
        attrs: Optional[MutableMapping[str, Any]] = None,
        type: str = "",
        strict: bool = False,
        mapping_manager: EOPFAbstractMappingManager = EOPFMappingManager(),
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
        self.product_type: Optional[str] = type
        self._logger = EOLogging().get_logger("eopf.product.eoproduct")
        self._mapping_manager = mapping_manager
        EOGroup.__init__(self, attrs=attrs)
        self._name: str = name
        self._strict = strict
        self.__short_names: dict[str, str] = dict()
        self.set_type(type)
        self._status = StorageStatus.OPEN
        if "storage" in kwargs or "storage_driver" in kwargs:
            warnings.warn(
                "The EOProduct has no store attached since version 2.0.0",
                EOPFDeprecated,
            )

    def __deepcopy__(self, memo: dict[int, Any]) -> "EOProduct":
        new_instance: EOProduct = EOProduct(
            self.name,
            copy.deepcopy(self.attrs),
            self.product_type if self.product_type is not None else "",
            self._strict,
            self._mapping_manager,
        )
        self.copy_tree(new_instance)
        memo[id(self)] = new_instance
        return new_instance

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
        if self.product_type is None:
            raise StoreMissingAttr("Missing product type")
        product_type: str = self.product_type
        # get the properties attribute dict
        attributes_dict: dict[str, Any] = self.attrs
        if "stac_discovery" not in attributes_dict:
            raise StoreMissingAttr("Missing [stac_discovery] in attributes")
        if "properties" not in attributes_dict["stac_discovery"]:
            raise StoreMissingAttr("Missing [properties] in attributes[stac_discovery]")
        attributes_dict_properties = attributes_dict["stac_discovery"]["properties"]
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
        elif attributes_dict_properties["eopf:timeline"] in ["ST", "24H", "STC", "Fast-24h", "AL"]:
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

    def set_type(self, type: str, url: Optional[AnyPath] = None, short_names: Optional[dict[str, str]] = None) -> None:
        self.product_type = type
        if short_names is None:
            if type not in ["", " ", "\x00"]:
                try:
                    mapping, short_names = self._mapping_manager.parse_mapping(product_type=type, product_url=url)
                    if mapping is None:
                        raise KeyError(f"No mapping found for type {type}")
                except (KeyError, MappingMissingError):
                    warnings.warn(NoMappingFile(f"No mapping for {type}"))
        self.__short_names = short_names if short_names is not None else dict()

    @property
    def short_names(self) -> dict[str, str]:
        return self.__short_names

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

    def _init_similar(self) -> "EOProduct":
        attrs = {k: v for (k, v) in self.attrs.items() if k != "_ARRAY_DIMENSIONS"}
        return EOProduct(self.name, attrs=attrs)

    @property
    def is_root(self) -> "bool":
        """
        Is this object a root of the data tree ?
        """
        return True

    def _repr_html_(self, prettier: bool = True) -> str:
        """Returns the html representation of the current product displaying the tree.

        Parameters
        ----------
        prettier: str
            Flag for using SVG as label for each Product, Group, Variable, Attribute.
        """
        from eopf.common.file_utils import AnyPath
        from eopf.product.rendering import renderer

        cur_dir = AnyPath("")
        css_file = cur_dir / "eopf/product/templates/static/css/style.css"

        with css_file.open(mode="r") as css:
            css_content = css.read()

        css_str = f"<style>{css_content}</style>\n"
        rendered_template = renderer("product.html", product=self, prettier=prettier)
        final_str = css_str + rendered_template

        return final_str

    def subset(
        self,
        region: tuple[int, int, int, int],
        reference: Optional[str] = "",
    ) -> "EOProduct":
        return cast(EOProduct, super().subset(region, reference))

    def __enter__(self) -> "EOProduct":
        return self

    def __exit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc_value: Optional[BaseException],
        traceback: Optional[TracebackType],
    ) -> None:
        self._status = StorageStatus.CLOSE
