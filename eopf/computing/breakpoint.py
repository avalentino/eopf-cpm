import logging
import os
from functools import wraps
from typing import Any, Callable, Type

import xarray

from eopf import EOConfiguration, EOGroup, EOVariable
from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.product import EOProduct
from eopf.store.zarr import EOZarrStore

"""
 Parameter
"""


EOConfiguration().register_requested_parameter(
    name="breakpoints__activate_all",
    default_value=False,
    description="Global ON/OFF switch for the breakpoints",
)
EOConfiguration().register_requested_parameter(
    name="breakpoints__folder",
    param_is_optional=True,
    description="Folder to put breakpoints in",
)


"""
 Data writing functions
"""


def write_product(
    product: EOProduct,
    path: AnyPath,
) -> None:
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
    None
    """
    store_driver = EOZarrStore
    logger = logging.getLogger("eopf.breakpoint.write_product")
    dir_path = path.dirname()
    if not dir_path.exists():
        dir_path.mkdir()
    with store_driver(url=dir_path).open(mode=OpeningMode.CREATE_OVERWRITE) as st:
        logger.info(f"WRITE BREAKPOINT EOPRODUCT {path.basename} in {dir_path}")
        st[path.basename] = product


def write_eogroup(
    eogroup: EOGroup,
    path: AnyPath,
) -> None:
    store_driver = EOZarrStore
    logger = logging.getLogger("eopf.breakpoint.write_group")
    dir_path = path.dirname()
    if not dir_path.exists():
        dir_path.mkdir()
    with store_driver(url=dir_path).open(mode=OpeningMode.CREATE_OVERWRITE) as st:
        logger.info(f"WRITE BREAKPOINT EOGROUP {path.basename} in {dir_path}")
        st[path.basename] = eogroup


def write_eovar(
    eovar: EOVariable,
    path: AnyPath,
) -> None:
    logger = logging.getLogger("eopf.breakpoint.write_group")
    logger.info(f"WRITE BREAKPOINT EOVariable {path / eovar.name}")
    eovar.data.to_netcdf((path / eovar.name).path)


def write_xarray_dataarray(
    da: xarray.DataArray,
    path: AnyPath,
) -> None:
    logger = logging.getLogger("eopf.breakpoint.write_xarray_dataarray")
    logger.info(f"WRITE BREAKPOINT XARRAY DATAARRAY {path / da.name}")
    da.to_netcdf((path / da.name).path)


"""
 function writer registry

"""


class TypeFunctionWritersDispatcher:
    _type_function_map: dict[Type[Any], Callable[..., Any]] = {
        EOProduct: write_product,
        EOGroup: write_eogroup,
        EOVariable: write_eovar,
    }

    @staticmethod
    def register_handler(type_: Type[Any], func: Callable[..., Any]) -> None:
        if not isinstance(type_, type):
            raise TypeError("The first argument must be a type.")
        if not callable(func):
            raise TypeError("The second argument must be a callable.")
        if type_ in TypeFunctionWritersDispatcher._type_function_map:
            raise ValueError(f"A handler for type {type_} is already registered.")

        TypeFunctionWritersDispatcher._type_function_map[type_] = func

    @staticmethod
    def handle_value(value: Any, path: AnyPath) -> None:
        value_type = type(value)
        if value_type == dict:
            for v, k in value.items:
                TypeFunctionWritersDispatcher.handle_value(v, path / f"{k}_")
        elif value_type == list:
            for v, k in enumerate(value):
                TypeFunctionWritersDispatcher.handle_value(v, path / f"n{k}_")
        elif value_type in TypeFunctionWritersDispatcher._type_function_map:
            handler = TypeFunctionWritersDispatcher._type_function_map[value_type]
            handler(value, path)
        else:
            raise Exception("No handler for this type")


"""
 Functions
"""


def declare_as_breakpoint(identifier: str, data: Any) -> None:
    eopf_breakpoint_decorator(identifier)(lambda x: x)(data)


"""
Decorators
"""


def eopf_breakpoint_decorator(
    identifier: str,
) -> Callable[..., Any]:
    """A decorator use to wrap callable with break point mechanism

    After applying this decorator, the wrapped callable will take 3 named parameters:

    Parameters
    ----------
    identifier: name of the breakpoint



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
            **kwargs: Any,
        ) -> Any:
            logger = logging.getLogger("eopf.breakpoint")

            if not bool(EOConfiguration().get("breakpoints__activate_all", default=False)):
                if not bool(EOConfiguration().get(f"breakpoints__{identifier}", default=False)):
                    logger.debug(f"Breakpoint {identifier} is deactived")
                    return func_in(*args, **kwargs)

            if EOConfiguration().has_value("breakpoints__folder"):
                brkp_path = EOConfiguration().get("breakpoints__folder")
                breakpoint_folder = AnyPath.cast(brkp_path) / identifier
            else:
                breakpoint_folder = AnyPath.cast(os.getcwd()) / "breakpoints" / identifier
            breakpoint_folder.mkdir(exist_ok=True)

            logger.info(f"WRITE Breakpoint for {func_in.__name__} in {breakpoint_folder}")
            obj = func_in(*args, **kwargs)
            try:
                TypeFunctionWritersDispatcher.handle_value(obj, breakpoint_folder)
            except Exception as err:
                logger.error(err)

            return obj

        return _method_wrapper

    return decorator
