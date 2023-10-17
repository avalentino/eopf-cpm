from abc import ABC, abstractmethod
from typing import Any

import numpy as np

from eopf.product import EOProduct


class EOProcessingBase(ABC):
    """
    Define base functionalities for all Processing elements such as identifier and representation
    """

    @property
    def identifier(self) -> Any:
        """Identifier of the processing step"""
        return self._identifier

    def __init__(self, identifier: Any = ""):
        self._identifier = identifier or str(id(self))

    def __str__(self) -> str:
        return f"{self.__class__.__name__}<{self.identifier}>"

    def __repr__(self) -> str:
        return f"[{id(self)}]{str(self)}"


class EOProcessingStep(EOProcessingBase):
    """Converts one or several input dask arrays (of one or several variables)
    into one dask array (of one intermediate or output variable). Usually,
    application happens delayed, data is computed only when written or used.

    Derived abstract classes come with specific implementations of apply
    that e.g. call da.map_blocks() on the arrays with a function provided
    in the concrete implementation of ProcessingStep. See BlockProcessingStep.

    Parameters
    ----------
    identifier: str, optional
        a string to identify this processing step (useful for logging)

    See Also
    --------
    dask.array.Array
    """

    def __init__(self, identifier: Any = ""):
        super().__init__(identifier)

    @abstractmethod
    def apply(
        self, *inputs: np.ndarray[Any, np.dtype[Any]], **kwargs: Any
    ) -> np.ndarray[Any, np.dtype[Any]]:  # pragma: no cover
        """Abstract method that is applied for one block of the inputs.

        It creates a new numpy array from numpy arrays.

        Parameters
        ----------
        *inputs: numpy.ndarray
            input arrays with same number of chunks each
        **kwargs: any
            any needed kwargs

        Returns
        -------
        numpy.ndarray
        """


class EOProcessingUnit(EOProcessingBase):
    """Abstract base class of processors i.e. processing units
    that provide valid EOProducts with coordinates etc.

    Parameters
    ----------
    identifier: str, optional
        a string to identify this processing unit (useful for logging and tracing)

    See Also
    --------
    eopf.product.EOProduct
    """

    def __init__(self, identifier: Any = "") -> None:
        super().__init__(identifier)

    @abstractmethod
    def run(self, *inputs: EOProduct, **kwargs: Any) -> EOProduct:  # pragma: no cover
        """Abstract method to provide an interface for algorithm implementation

        Parameters
        ----------
        *inputs: EOProduct
            all the product to process in this processing unit
        **kwargs: any
            any needed kwargs
        """

    def run_validating(self, *inputs: EOProduct, **kwargs: Any) -> EOProduct:
        """Transforms input products into a new valid EOProduct with new variables.

        Parameters
        ----------
        *inputs: EOProduct
            inputs products to combine
        **kwargs: any
            any needed kwargs

        Returns
        -------
        EOProduct
        """
        result_product = self.run(*inputs, **kwargs)
        self.validate_product(result_product)
        return result_product

    def validate_product(self, product: EOProduct) -> None:
        """verify that the given product is valid.

        If the product is invalid, raise an exception

        See Also
        --------
        eopf.product.EOProduct.validate
        """
        product.validate()
