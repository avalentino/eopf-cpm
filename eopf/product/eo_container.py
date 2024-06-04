from copy import deepcopy
from typing import (
    TYPE_CHECKING,
    Any,
    Hashable,
    ItemsView,
    Iterable,
    Iterator,
    Optional,
    Union,
)

import numpy as np

from eopf.common import date_utils
from eopf.common.constants import EOPF_CPM_PATH
from eopf.common.file_utils import AnyPath
from eopf.exceptions import StoreMissingAttr
from eopf.product.eo_object import EOObject
from eopf.product.rendering import renderer

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.eo_product import EOProduct


class EOContainer(EOObject):
    """
    specialized dict to retain products and do additional things such as stac attributes etc

    """

    @staticmethod
    def create_from_products(name: str, products: Iterable["EOProduct"]) -> "EOContainer":
        """

        Parameters
        ----------
        name
        products

        Returns
        -------

        """
        container = EOContainer(name)
        for pr in products:
            container[pr.name] = pr
        return container

    def __init__(
        self,
        name: str,
        attrs: Optional[dict[str, Any]] = None,
        type: Optional[str] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(name, **kwargs)
        self._prod_dict: dict[str, "EOProduct"] = {}
        self._category_attr: dict[str, Any] = {"stac_discovery": {"properties": {"eopf:category": "eocontainer"}}}
        self._attrs: dict[str, Any] = dict(attrs) if attrs is not None else self._category_attr
        if type is not None:
            self._attrs["stac_discovery"]["eopf:type"] = type

    def assign_dims(self, dims: tuple[Hashable, ...]) -> None:
        pass

    @property
    def attrs(self) -> dict[str, Any]:
        return self._attrs

    def __setitem__(self, key: str, value: "EOProduct") -> None:
        from eopf.product import EOProduct

        if key == "":
            raise KeyError("Empty key is not accepted as product name")
        if not isinstance(value, EOProduct):
            raise TypeError(f"Only EOProducts accepted in EOContainer not {type(value)}")
        # If no attrs set and no product set yet then we copy this product attributes
        if len(self._prod_dict) == 0 and self._attrs == self._category_attr:
            self._attrs = deepcopy(value.attrs)
            if "stac_discovery" in self._attrs:
                if "properties" in self._attrs["stac_discovery"]:
                    self._attrs["stac_discovery"]["properties"].update(
                        self._category_attr["stac_discovery"]["properties"],
                    )
                else:
                    self._attrs["stac_discovery"]["properties"] = self._category_attr["stac_discovery"]["properties"]
            else:
                self._attrs["stac_discovery"] = self._category_attr["stac_discovery"]
        else:
            try:
                if (
                    self._attrs["stac_discovery"]["properties"]["eopf:type"]
                    != value.attrs["stac_discovery"]["properties"]["eopf:type"]
                ):
                    raise TypeError("Can't have different product types in container")
            except KeyError:
                pass

        self._prod_dict[key] = value

    def __getitem__(self, item: str) -> "EOProduct":
        return self._prod_dict[item]

    def __delitem__(self, key: str) -> None:
        del self._prod_dict[key]
        # We no longer have any products, the attributes are voided
        if len(self._prod_dict) == 0:
            self._attrs = self._category_attr

    def __iter__(self) -> Iterator["EOProduct"]:
        yield from iter(self._prod_dict)

    def __len__(self) -> int:
        return len(self._prod_dict)

    def __str__(self) -> str:
        return self.__repr__()

    def __repr__(self) -> str:
        return f"[EOProduct]{hex(id(self))}"

    def _repr_html_(self, prettier: bool = True) -> str:
        """Returns the html representation of the current container displaying the tree.

        Parameters
        ----------
        prettier: str
            Flag for using SVG as label for each Product, Group, Variable, Attribute.
        """

        eopf_cpm_path = AnyPath(EOPF_CPM_PATH)
        css_file = eopf_cpm_path / "product/templates/static/css/style.css"

        with css_file.open(mode="r") as css:
            css_content = css.read()

        css_str = f"<style>{css_content}</style>\n"
        rendered_template = renderer("container.html", container=self, prettier=prettier)
        final_str = css_str + rendered_template

        return final_str

    def _print_tree_structure(self, obj: Union["EOObject", tuple[str, "EOObject"]], level: int, detailed: bool) -> None:
        if isinstance(obj, tuple):
            cont = obj[1]
        else:
            cont = obj
        if not isinstance(cont, EOContainer):
            return
        if level > 0:
            indent = "|" + " " * level
        else:
            indent = ""
        for v in cont.items():
            print(f"{indent}└───Products {v[0]}")
            v[1]._print_tree_structure(v, level + 1, detailed)

    def items(self) -> ItemsView[str, "EOProduct"]:
        yield from self._prod_dict.items()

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
        # get the product type
        if "eopf:type" not in attributes_dict["stac_discovery"]["properties"]:
            raise StoreMissingAttr("Missing eopf:type attributes")
        product_type: str = attributes_dict["stac_discovery"]["properties"]["eopf:type"]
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

    @property
    def is_root(self) -> "bool":
        """
        Container are considered root
        Returns
        -------

        """
        return True
