import enum
import logging
import os
import warnings
from functools import wraps
from typing import Any, Callable, Optional, Tuple, Union

from eopf import EOContainer
from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.exceptions.errors import EOStoreCantLoadContainerError
from eopf.product import EOProduct
from eopf.store.zarr import EOZarrStore

__all__ = ["BreakMode", "eopf_breakpoint_decorator", "eopf_class_breakpoint_decorator"]


class BreakMode(enum.Enum):
    """Given mode for EOPF BreakPoint"""

    FORCE_WRITE = "FORCE_WRITE"
    WRITE = "WRITE"
    RETRIEVE = "RETRIEVE"
    SKIP = "SKIP"


def __retrieve_product(storage: str | AnyPath, **store_params: Any) -> Optional[EOProduct | EOContainer]:
    """Try to retrieve a zarr product from storage information.

    If the product can't be reach, return None.

    Parameters
    ----------
    storage: str
        uri to the zarr product
    store_params: Any
        parameters to access to the product , if breakpoints are stored in a s3 cloud
        don't forget to provide storage_options within store_params

    Returns
    -------
    None or EOProduct
    """
    store_driver = EOZarrStore

    storage = AnyPath.cast(storage, **store_params.get("storage_options", {}))

    logger = logging.getLogger("eopf.breakpoint")
    try:
        try:
            # First try to open it as container
            return (
                store_driver(url=storage, **store_params).open().load_container(os.path.splitext(storage.basename)[0])
            )
        except EOStoreCantLoadContainerError:
            # Try EOProduct then
            return store_driver(url=storage, **store_params).open().load(os.path.splitext(storage.basename)[0])
    except Exception as e:
        logger.debug(f"The breakpoint is not found due to: {e}")
        return None


def __write_product(
    product: EOProduct | EOContainer,
    path: str | AnyPath,
    mode: OpeningMode = OpeningMode.CREATE_OVERWRITE,
    **store_params: Any,
) -> EOProduct | EOContainer:
    """Write a product in zarr.

    Parameters
    ----------
    product: EOProduct
        product to write
    path: str
        uri to the zarr object
    store_params: Any
        parameters to access to the zarr

    Returns
    -------
    EOProduct
    """
    store_driver = EOZarrStore

    path = AnyPath.cast(path, **store_params.get("storage_options", {}))
    dir_path = path.dirname()
    if not dir_path.exists():
        dir_path.mkdir()
    with store_driver(url=dir_path, **store_params).open(mode=mode, **store_params) as st:
        st[path.basename] = product
    product_path = AnyPath.cast(dir_path / (os.path.splitext(path.basename)[0] + store_driver.EXTENSION))
    if isinstance(product, EOContainer):
        return (
            EOZarrStore(url=product_path, **store_params).open(mode=OpeningMode.OPEN, **store_params).load_container()
        )
    else:
        return EOZarrStore(url=product_path, **store_params).open(mode=OpeningMode.OPEN, **store_params).load()


def eopf_breakpoint_decorator(
    dummy_func: Optional[Callable[..., Any]] = None,
    allowed_mode: Tuple[BreakMode, ...] = tuple(BreakMode),
    retrieve: Callable[..., Any] = __retrieve_product,
    write: Callable[..., Any] = __write_product,
) -> Callable[..., Any]:
    """A decorator use to wrap callable with break point mechanism

    After applying this decorator, the wrapped callable will take 3 named parameters:

    * break_mode: BreakMode
        indicate the current break mode (the data should be write or retrieve ?)
    * storage_dict: dict[ id, dict[ "storage": uri, "store_params" : stor_params]]
        for each output id provides the uri (where to read / write)
        and store_params parameters to open the target file.
        for example { "l1a" : {"uri" : "/data/l1a.zarr"} }

    Parameters
    ----------
    dummy_func: callable, optional
        Callable we want to use to replace the actual function, for a fake producer for example
    allowed_mode: list
        list of BreakMode that are allowed for this breakpoint (default: all)
    retrieve: callable
        callable used to retrieve the desire object, should return same object type as func
        or None if object can't be retrieve
    write: callable
        callable used to write the desire object, should return same object type as func

    Returns
    -------
    callable

    Examples
    --------
    >>> from eopf.computing.breakpoint import eopf_breakpoint_decorator
    >>> from eopf.product import EOGroup, EOProduct
    >>> @eopf_breakpoint_decorator
    ... def my_function(groups: list[EOGroup]) -> dict[str,EOProduct]:
    ...    product = EOProduct("new_product")
    ...    for group in groups:
    ...        product[group.name] = group
    ...    return {"out": product}
    """

    def decorator(func_in: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(func_in)
        def _method_wrapper(
            *args: Any,
            break_mode: Union[BreakMode, str] = BreakMode.SKIP,
            storage_dict: Optional[dict[str, dict[str, Any]]] = None,
            **kwargs: Any,
        ) -> dict[str, EOProduct]:
            logger = logging.getLogger("eopf.breakpoint")
            if not isinstance(break_mode, (BreakMode, str)):
                raise TypeError(
                    f"Unrecognized break_mode {break_mode}, "
                    f"should be an instance of BreakMode but is {type(break_mode)}",
                )
            if isinstance(break_mode, str):
                break_mode = BreakMode(break_mode)

            if break_mode not in allowed_mode:
                warnings.warn(f"BreakPoint Mode {break_mode} not allowed. BreakPoint it's skip.")
                return func_in(*args, **kwargs)

            if break_mode == BreakMode.SKIP:
                logger.info(f"SKIP Breakpoint for {func_in}")
                return func_in(*args, **kwargs)

            # validate the content of the storage_dict, if any irregularity we completely skip the breakpoint
            if not storage_dict:
                logger.info(f"SKIP Breakpoint for {func_in} because of empty storage_dict")
                return func_in(*args, **kwargs)

            if break_mode == BreakMode.RETRIEVE:
                logger.info(f"RETRIEVE Breakpoint for {func_in}")
                output_dict: dict[str, EOProduct] = {}
                for p in storage_dict.items():
                    if not isinstance(p[1], dict):
                        raise TypeError(
                            "Expected dict with storage and [Optional]store_params key in breakpoint storage_dict",
                        )
                    store_params: dict[str, Any] = {}
                    if "storage" not in p[1]:
                        raise KeyError(
                            "Expected dict with storage and [Optional]store_params key in breakpoint storage_dict",
                        )
                    storage: str = p[1]["storage"]
                    if "store_params" in p[1]:
                        store_params = p[1]["store_params"]
                    obj = retrieve(storage, **store_params)
                    if obj is not None:
                        output_dict[p[0]] = obj
                    else:
                        logger.warning(f"Not Able to retrieve BREAKPOINT for {p[0]}")
                return output_dict

            if break_mode == BreakMode.FORCE_WRITE or break_mode == BreakMode.WRITE:
                logger.info(f"WRITE Breakpoint for {func_in}")
                obj = func_in(*args, **kwargs)
                if not isinstance(obj, dict):
                    logger.error("Wrapped function is not returning dict[str, EOProduct], skipping breakpoint")
                    return obj
                output_dict = {}
                for o in obj.items():
                    output_id: str = o[0]
                    if output_id in storage_dict:
                        if not isinstance(storage_dict[output_id], dict):
                            raise TypeError(
                                "Expected dict with storage and [Optional]store_params key in breakpoint storage_dict",
                            )
                        store_params = {}
                        storage = storage_dict[output_id]["storage"]
                        if len(storage_dict[output_id]) > 1:
                            store_params = storage_dict[output_id]["store_params"]
                        logger.info(f"WRITE BREAKPOINT {output_id} in {storage} with {store_params} parameters")
                        if break_mode == BreakMode.FORCE_WRITE:
                            output_dict[output_id] = write(
                                o[1],
                                storage,
                                mode=OpeningMode.CREATE_OVERWRITE,
                                **store_params,
                            )
                        else:
                            output_dict[output_id] = write(o[1], storage, mode=OpeningMode.CREATE, **store_params)
                    else:
                        logger.warning(f"WRITE BREAKPOINT {output_id} not available in storage_dict")
                        output_dict[output_id] = o[1]
                return output_dict

            # nothing requested proceed
            return func_in(*args, **kwargs)

        return _method_wrapper

    if dummy_func:
        return decorator(dummy_func)
    return decorator


def eopf_class_breakpoint_decorator(
    dummy_klass: Optional[type] = None,
    allowed_mode: Tuple[BreakMode, ...] = tuple(BreakMode),
    methods: Optional[list[str]] = None,
    retrieve: Callable[..., Any] = __retrieve_product,
    write: Callable[..., Any] = __write_product,
) -> Callable[..., Any]:
    """
    A decorator use to wrap the run method of a processing unit with break point mechanism

    After applying this decorator, the run wrapped method will take 3 additional named parameters:

    * break_mode: BreakMode
        indicate the current break mode (the data should be write or retrieve ?)
    * storage_dict: dict[ id, dict[ "storage": uri, "store_params" : stor_params]] for each output id provides the uri
      (where to read / write) and store_params parameters to open the target file.
      for example { "l1a" : {"uri" : "/data/l1a.zarr"}

    Parameters
    ----------
    dummy_klass: type, optional
        class to wrap methods instead of the decorated one, for example to have a fake
    allowed_mode: list
        list of BreakMode that are allowed for this breakpoint (default: all)
    methods: Optional[list[str]]
        list of methods name to wrap, if empty, no methods are wrapped
    retrieve: callable
        callable used to retrieve the desire object, should return same object type as the wrapped method
        or None if object can't be retrieve
    write: callable
        callable used to write the desire object, should return same object type as the wrapped method

    Returns
    -------
    callable

    Examples
    --------
    >>> from eopf.computing import EOProcessingUnit
    >>> from eopf.computing.breakpoint import eopf_breakpoint_decorator
    >>> from eopf.product import EOGroup, EOProduct
    >>> @eopf_class_breakpoint_decorator
    ... class MyProcessingUnit(EOProcessingUnit):
    ...    def run(self, inputs: dict[str, EOProduct], **kwargs: Any) -> dict[str, EOProduct]:
    ...     outputs:  = {}
    ...     for inp in inputs.items():
    ...         product = EOProduct("new_product")
    ...         for var_name, variable in inp[1].measurements:
    ...             product.measurements[var_name] = variable
    ...         outputs[inp[0]] = product
    ...     return outputs
    """

    def class_decorator(klass: type) -> type:
        # No methods asked to be modified
        if not methods:
            return klass
        for method_name in methods:
            if (
                (method_name == "__call__" or not method_name.startswith("_"))
                and hasattr(klass, method_name)
                and callable(getattr(klass, method_name))
            ):
                original_method = getattr(klass, method_name)
                setattr(
                    klass,
                    method_name,
                    eopf_breakpoint_decorator(allowed_mode=allowed_mode, retrieve=retrieve, write=write)(
                        original_method,
                    ),
                )
        return klass

    if dummy_klass:
        return class_decorator(dummy_klass)
    return class_decorator
