from typing import Any, Dict, Iterator, MutableMapping

from eopf import EOContainer, EOProduct
from eopf.common.file_utils import AnyPath
from eopf.product.conveniences import init_product
from eopf.store import EOProductStore
from eopf.store.store_factory import EOStoreFactory


@EOStoreFactory.register_store("empty")
class EmptyTestStore(EOProductStore):
    """
    Act like an always empty store
    """

    def load(self, name: str = "", **kwargs: Dict[str, Any]) -> EOProduct | EOContainer:
        return init_product(name, **kwargs)

    def load_container(self, name: str = "", **kwargs: Dict[str, Any]) -> EOContainer:
        return EOContainer("empty")

    def __iter__(self) -> Iterator[Any]:
        return iter()

    def __getitem__(self, k: Any) -> Any:
        # return EOVariable("test", data = [], attrs = {})
        raise KeyError()

    def __len__(self) -> int:
        return 0

    def __setitem__(self, k: Any, v: Any) -> None:
        print(k, v)
        pass

    def __delitem__(self, v: Any) -> None:
        raise KeyError()

    def is_group(self, path: str) -> bool:
        return False

    def is_variable(self, path: str) -> bool:
        return False

    def is_product(self, path: str) -> bool:
        return False

    def iter(self, path: str) -> Iterator[str]:
        return iter([])

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any] = ...):
        return super().write_attrs(group_path, attrs)

    @staticmethod
    def is_valid_url(file_path: str | AnyPath) -> bool:
        return True
