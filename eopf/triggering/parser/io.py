import enum
from abc import abstractmethod
from typing import Any, Optional, Type

from eopf.exceptions import TriggeringConfigurationError
from eopf.product import EOProduct
from eopf.store import EOProductStore
from eopf.store.store_factory import EOStoreFactory

from ...common.constants import OpeningMode
from .general import EOTriggeringKeyParser


class ModificationMode(enum.Enum):
    NEWPRODUCT = "newproduct"
    INPLACE = "inplace"
    READONLY = "readonly"


class ProductStoreParser(EOTriggeringKeyParser):
    MANDATORY_KEYS = ("id", "path", "store_type")
    OPTIONAL_KEYS = ("store_params",)

    def _parse(self, data_to_parse: Any, **kwargs: Any) -> tuple[Any, list[str]]:
        errors = self.check_mandatory(data_to_parse) + self.check_unknown(data_to_parse)
        store_type = data_to_parse.get("store_type")

        if store_type and not EOStoreFactory.check_product_store_available(store_type):
            errors.append(
                f"{store_type=} not recognized, should be one of "
                f"{tuple(EOStoreFactory.get_product_stores_available().keys())}.",
            )
        if errors:
            return None, errors
        data_parsed = {
            "instance": self.instanciate(**data_to_parse),
            "path": data_to_parse.get("path"),
            "parameters": data_to_parse.get("store_params", {}),
        }
        return data_parsed, errors

    def instanciate_store_driver(
        self,
        path: Optional[str] = None,
        store_type: Optional[str] = None,
        **kwargs: Any,
    ) -> Type[EOProductStore]:
        """Instantiate an EOProductStore from the given inputs

        Parameters
        ----------
        path: str
            path to the corresponding product
        store_type: str
            key for the EOStoreFactory to retrieve the correct type of store

        Returns
        -------
        Type[EOProductStore]

        See Also
        --------
        eopf.product.store.EOProductStore
        eopf.product.store.store_factory.EOStoreFactory
        """
        if store_type is not None and path is not None:
            return EOStoreFactory.get_product_store_by_format(store_type)
        if path is not None:
            return EOStoreFactory.get_product_store_by_file(path)
        raise TriggeringConfigurationError("Either path or store_type requested")

    @abstractmethod
    def instanciate(self, **kwargs: Any) -> Any:
        ...


class EOOutputProductStoreParser(ProductStoreParser):
    """I/O output section Parser"""

    KEY = "output_product"

    def instanciate(self, path: str = "", store_type: str = "", **kwargs: Any) -> Any:
        return self.instanciate_store_driver(path=path, store_type=store_type)

    def parse(self, data_to_parse: Any, **kwargs: Any) -> Any:
        return super().parse(data_to_parse, **kwargs)[0]


class EOInputProductParser(ProductStoreParser):
    """I/O inputs_products section Parser"""

    KEY = "inputs_products"

    def instanciate(self, id: str = "", path: str = "", store_type: str = "", **kwargs: Any) -> Any:
        return self.instanciate_product(id=id, path=path, store_type=store_type)

    def instanciate_product(self, id: str = "", path: str = "", store_type: str = "", **kwargs: Any) -> EOProduct:
        """Instantiate an EOProduct from the given inputs

        Parameters
        ----------
        id: str
            name to give to the product
        path: str
            path to the corresponding product
        store_type: str
            key for the EOStoreFactory to retrieve the correct type of
            store

        Returns
        -------
        EOProduct

        See Also
        --------
        eopf.product.EOProduct
        """
        store_driver: Type[EOProductStore] = self.instanciate_store_driver(path, store_type=store_type)
        return EOProduct(id, storage_driver=store_driver, url=path)


class EOIOParser(EOTriggeringKeyParser):
    """I/O section Parser"""

    KEY = "I/O"
    MANDATORY_KEYS = ("inputs_products",)
    OPTIONAL_KEYS = ("output_product", "modification_mode")

    @property
    def modif_mode_mapping(self) -> dict[ModificationMode, OpeningMode]:
        return {
            ModificationMode.INPLACE: OpeningMode.UPDATE,
            ModificationMode.READONLY: OpeningMode.OPEN,
            ModificationMode.NEWPRODUCT: OpeningMode.OPEN,
        }

    def _parse(self, data_to_parse: Any, **kwargs: Any) -> Any:
        errors = self.check_mandatory(data_to_parse) + self.check_unknown(data_to_parse)
        if errors:
            return None, errors
        loaded_io_config: dict[str, Any] = {}
        modification_mode = ModificationMode(data_to_parse.get("modification_mode", ModificationMode.NEWPRODUCT.value))
        loaded_io_config["file_mode"] = self.modif_mode_mapping[modification_mode]
        loaded_io_config["modification_mode"] = modification_mode
        if modification_mode == ModificationMode.NEWPRODUCT:
            loaded_io_config["output"] = EOOutputProductStoreParser().parse(data_to_parse)
        loaded_io_config["inputs"] = EOInputProductParser().parse(data_to_parse)
        return loaded_io_config, errors

    def parse(self, data_to_parse: Any, **kwargs: Any) -> Any:
        return super().parse(data_to_parse, **kwargs)[0]
