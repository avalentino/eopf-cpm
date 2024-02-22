import logging
import os
import os.path as osp
from typing import TYPE_CHECKING, Any, Iterator, Optional

from netCDF4 import Dataset

import eopf
from eopf.accessor import EOAccessor, EOAccessorFactory
from eopf.accessor.abstract import EOReadOnlyAccessor
from eopf.common.constants import OpeningMode
from eopf.exceptions import AccessorNotOpenError
from eopf.formatting.decorators import formatable_method, unformatable_method
from eopf.logging.log import EOLogging
from eopf.product.eo_variable import EOVariable
from eopf.store.mapping_factory import EOMappingFactory

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.eo_object import EOObject


eopf.EOLogging().setup_basic_config(level=logging.DEBUG)


@EOAccessorFactory.register_accessor("simple_netcdf_accessor")
class simple_netcdf_accessor(EOReadOnlyAccessor):
    """
    Simple example of accesssor to retrieve a specific variable from a netcdf file contained in the following Safe
    product: S3A_OL_1_EFR____20220116T092821_20220116T093121_20220117T134858_0179_081_036_2160_LN1_O_NT_002.SEN3
    """

    # docstr-coverage: inherited
    def __init__(self, url: str, **kwargs: Any) -> None:
        """
        Initialization step for our accessor

        Parameters
        ----------
        url: str
        kwargs: intialize parameters of our accessor
        """
        super().__init__(url)

        # Define your eopf-cpm logger
        self.LOGGER = EOLogging().get_logger(name="eopf.accessor.netcdf_accessors")
        self._root: Optional[Dataset] = None

    # docstr-coverage: inherited
    def open(self, mode: OpeningMode = OpeningMode.OPEN, **kwargs: Any) -> "EOAccessor":
        """
        Method to open the netcdf dataset contained in the file

        Parameters
        ----------
        mode: OpeningMode.OPEN
            Operattion type on your product
        kwargs:
            other parameters
        """
        # Read the netCDF dataset in memory
        self._ds = Dataset(self.url, mode="r")

    # docstr-coverage: inherited
    @formatable_method()
    def __getitem__(self, key: str) -> "EOObject":
        """
        Get a specific item from the input file (here we want to extract a variable
        from a netcdf file contained in our safe product)

        Parameters
        ----------
        key: str
            key of the variable you want to recover

        Returns
        -------
        EOVariable created from the revovered data
        """
        data = self._ds[key]
        # dim = len(data)
        return EOVariable(data=data, dims=data.dimensions)

    # docstr-coverage: inherited
    def __len__(self) -> int:
        """
        Returns
        -------
        Dimensions of the netcdf dataset
        """
        return len(self._ds.dimensions)

    # docstr-coverage: inherited
    @unformatable_method()
    def is_group(self, path: str) -> bool:
        raise NotImplementedError()

    # docstr-coverage: inherited
    @unformatable_method()
    def is_variable(self, path: str) -> bool:
        if self._ds is None:
            raise AccessorNotOpenError("Accessor must be open before calls")
        return True

    # docstr-coverage: inherited
    @unformatable_method()
    def iter(self, path: str) -> Iterator[str]:
        raise NotImplementedError()


# Define path to your mapping file
path_to_mapping_tutorial = osp.abspath(
    os.path.join(os.getcwd(), "docs", "source", "developer-guide", "store-developer-guide", "tutorial"),
)
path_to_mapping_file = osp.join(path_to_mapping_tutorial, "simple_mapping_file.json")

# Path to your input safe product
url_to_safe_product = osp.join(
    path_to_mapping_tutorial,
    "S3A_OL_1_EFR____20220116T092821_20220116T093121_20220117T134858_0179_081_036_2160_LN1_O_NT_002.SEN3",
)

# Register your new mapping file
my_mapping_factory = EOMappingFactory()
my_mapping_factory.register_mapping(path_to_mapping_file)


# Create and then open a new EOProduct based on your mapping file and your custom accessor
product = eopf.EOProduct(
    "test",
    storage_driver=eopf.EOSafeStore,
    url=url_to_safe_product,
    mapping_factory=my_mapping_factory,
)
product.open()
# product.tree()

# Let's check that your new variable is created in your EOProduct
print(product["/conditions/meteo/total_ozone"])
