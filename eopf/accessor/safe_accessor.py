from typing import TYPE_CHECKING, Any, Callable, Iterator, MutableMapping, Optional

from eopf.accessor import EOAccessor, EOAccessorFactory
from eopf.exceptions.errors import AccessorInvalidRequestError
from eopf.product import EOGroup

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.eo_object import EOObject


@EOAccessorFactory.register_accessor("SafeHierarchy")
class SafeHierarchy(EOAccessor):
    """A very simple Store implementation allowing to iterate over a group direct child."""

    SAFE_HIERARCHY_FORMAT = "SafeHierarchy"

    # docstr-coverage: inherited
    def __init__(self, **kwargs: Any) -> None:
        super().__init__("", **kwargs)
        self._optional_child_dict: dict[str, Optional[Callable[[], bool]]] = dict()

    def __iter__(self) -> Iterator[str]:
        return iter(self._optional_child_dict)

    # docstr-coverage: inherited
    def is_group(self, path: str) -> bool:
        if path in ["", "/"]:
            return True
        raise NotImplementedError()

    # docstr-coverage: inherited
    def is_variable(self, path: str) -> bool:
        if path in ["", "/"]:
            return False
        raise NotImplementedError()

    # docstr-coverage: inherited
    def write_attrs(self, group_path: str, attrs: Optional[MutableMapping[str, Any]] = None) -> None:
        pass

    # docstr-coverage: inherited
    def iter(self, path: str) -> Iterator[str]:
        if path not in ["", "/"]:
            raise NotImplementedError()
        for possible_child in self._optional_child_dict:
            optional_exist_check = self._optional_child_dict[possible_child]
            # Yield for non optional and for optional that exist
            if optional_exist_check is None or optional_exist_check():
                yield possible_child

    def __delitem__(self, key: str) -> None:
        raise NotImplementedError()

    def __setitem__(self, key: str, value: "EOObject") -> None:
        # TODO what is this code doing ?
        cond1 = not isinstance(value, EOGroup)
        cond2 = key != "" and value.name not in self._optional_child_dict
        if cond1 or cond2:
            raise AccessorInvalidRequestError("Safe can't write key outside of it's defined dictionary")

    def __getitem__(self, key: str) -> "EOObject":
        if key in ["", "/"]:
            return EOGroup()
        raise KeyError(f"Invalid store group name: {key}")

    def __len__(self) -> int:
        return len(set(iter(self)))  # Non trivial since _child_lazy_list is lazy.

    def add_child(self, child_name: str, lazy_optional_check: Optional[Callable[[], bool]] = None) -> None:
        if not child_name:
            raise AccessorInvalidRequestError(f"Invalid store child name given : {child_name}")
        self._optional_child_dict[child_name] = lazy_optional_check
