#
# Copyright (C) 2025 ESA
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
from typing import Any, Dict, Iterator, MutableMapping, Sequence

from eopf import EOContainer, EOProduct, OpeningMode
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

    def allowed_mode(cls) -> Sequence[OpeningMode]:
        return [
            OpeningMode.OPEN,
            OpeningMode.CREATE,
            OpeningMode.CREATE_OVERWRITE,
            OpeningMode.CREATE_NO_OVERWRITE,
            OpeningMode.UPDATE,
            OpeningMode.APPEND,
        ]
