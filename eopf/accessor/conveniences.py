import contextlib
from typing import Any, Iterator

from eopf.accessor import EOAccessor


@contextlib.contextmanager
def open_accessor(accessor: EOAccessor, mode: str = "r", **kwargs: Any) -> Iterator[EOAccessor]:
    """Open an EOProductStore in the given mode.

    help you to open EOProductStore from EOProduct or directly to use
    it as a standard python open function.

    Parameters
    ----------
    accessor: EOAccessor
        accessor to open
    mode: str, optional
        mode to open the store (default = 'r')
    kwargs: any
        store specific kwargs

    Returns
    -------
    store
        store opened with given arguments

    See Also
    --------
    EOProductStore.open
    """

    try:
        print(f"Opening : {accessor}")
        accessor.open(mode=mode, **kwargs)
        yield accessor
    finally:
        accessor.close()
