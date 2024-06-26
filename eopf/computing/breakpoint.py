import logging
import os
from functools import wraps
from typing import Any, Callable, Dict, Optional

from eopf import EOConfiguration
from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.product import EOProduct
from eopf.store.zarr import EOZarrStore

__all__ = ["eopf_breakpoint_decorator", "eopf_class_breakpoint_decorator"]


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


def __write_product(
    product: EOProduct,
    path: AnyPath,
    mode: OpeningMode = OpeningMode.CREATE_OVERWRITE,
    **store_params: Any,
) -> EOProduct:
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
    logger = logging.getLogger("eopf.breakpoint.write_product")
    path = AnyPath.cast(path, **store_params.get("storage_options", {}))
    dir_path = path.dirname()
    if not dir_path.exists():
        dir_path.mkdir()
    with store_driver(url=dir_path, **store_params).open(mode=mode, **store_params) as st:
        logger.info(f"WRITE BREAKPOINT EOPRODUCT {path.basename} in {dir_path}")
        st[path.basename] = product
    product_path = AnyPath.cast(dir_path / (os.path.splitext(path.basename)[0] + store_driver.EXTENSION))
    return EOZarrStore(url=product_path, **store_params).open(mode=OpeningMode.OPEN, **store_params).load()


def __write_products(
    products: Dict[str, EOProduct],
    path: AnyPath,
    func_name: str,
    mode: OpeningMode = OpeningMode.CREATE_OVERWRITE,
    **store_params: Any,
) -> Dict[str, EOProduct]:
    logger = logging.getLogger("eopf.breakpoint.write_products")
    output_dict = {}
    for o in products.items():
        output_id: str = o[0]
        product_path = path / f"{func_name}_{output_id}"
        logger.info(f"WRITE BREAKPOINT FROM DICT {output_id} in {product_path}")
        output_dict[output_id] = __write_product(o[1], product_path, mode=mode, **store_params)
        output_dict[output_id].validate()
    return output_dict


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
            if isinstance(obj, dict):
                __write_products(obj, breakpoint_folder, func_in.__name__, mode=OpeningMode.CREATE_OVERWRITE)
            elif isinstance(obj, EOProduct):
                __write_product(
                    obj,
                    breakpoint_folder / f"{func_in.__name__}_{obj.name}",
                    mode=OpeningMode.CREATE_OVERWRITE,
                )
            else:
                logger.error("Wrapped data ")

            return obj

        return _method_wrapper

    return decorator


def eopf_class_breakpoint_decorator(
    identifier: str,
    methods: Optional[list[str]] = None,
) -> Callable[..., Any]:
    """
    A decorator use to wrap the run method of a processing unit with break point mechanism

    After applying this decorator, the run wrapped method will take 3 additional named parameters:


    Parameters
    ----------
    identifier : identifier of the breakpoint
    methods: Optional[list[str]]
        list of methods name to wrap, if empty, "run" method is wrapped if found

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
        local_methods = methods
        if not local_methods:
            local_methods = ["run"]
        for method_name in local_methods:
            if (
                (method_name == "__call__" or not method_name.startswith("_"))
                and hasattr(klass, method_name)
                and callable(getattr(klass, method_name))
            ):
                original_method = getattr(klass, method_name)
                setattr(
                    klass,
                    method_name,
                    eopf_breakpoint_decorator(identifier=identifier)(
                        original_method,
                    ),
                )
        return klass

    return class_decorator
