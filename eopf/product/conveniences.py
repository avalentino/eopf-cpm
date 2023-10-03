import contextlib
from typing import Any, Iterator, Optional, Union

from eopf.logging import EOLogging
from eopf.product import EOProduct
from eopf.store import EOProductStore


def init_product(
    product_name: str, *, storage: Optional[Union[str, EOProductStore]] = None, **kwargs: Any
) -> EOProduct:
    """Convenience function to create a valid EOProduct base.

    Parameters
    ----------
    product_name: str
        name of the product to create
    storage: Union[str, EOProductStore], optional
        a EOProductStore or a string to create to a EOZarrStore
    **kwargs: any
        Any valid named arguments for EOProduct

    Returns
    -------
    EOProduct
        newly created product

    See Also
    --------
    eopf.product.EOProduct
    eopf.product.EOProduct.is_valid
    """
    product = EOProduct(product_name, storage=storage, **kwargs)

    for group_name in product.MANDATORY_FIELD:
        product.add_group(group_name)
    return product
