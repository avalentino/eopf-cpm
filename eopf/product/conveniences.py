from typing import Any, Optional, Type

from eopf import EOGroup
from eopf.product import EOProduct
from eopf.store import EOProductStore


def init_product(
    product_name: str,
    *,
    url: Optional[str] = None,
    storage_driver: Optional[Type[EOProductStore]] = None,
    **kwargs: Any,
) -> EOProduct:
    """Convenience function to create a valid EOProduct base.

    Parameters
    ----------
    url
    product_name: str
        name of the product to create
    storage_driver: Union[str, EOProductStore], optional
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
    product = EOProduct(product_name, url=url, storage_driver=storage_driver, **kwargs)

    # TODO : open the product ?
    for group_name in product.MANDATORY_FIELD:
        product[group_name] = EOGroup(group_name)
    return product
