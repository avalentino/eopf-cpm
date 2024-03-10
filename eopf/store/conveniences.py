import contextlib
import os.path
from typing import TYPE_CHECKING, Any, Iterator, MutableMapping, Optional, Type, Union

from distributed import get_client

import eopf.product as product
import eopf.store as store
from eopf import EOConfiguration, EOProduct
from eopf.common import path_utils
from eopf.common.constants import OpeningMode, ProductType
from eopf.daskconfig import init_from_eo_configuration
from eopf.exceptions import MissingConfigurationParameterError
from eopf.exceptions.errors import EOStoreException
from eopf.logging import EOLogging
from eopf.product.eo_variable import EOVariable
from eopf.store import EOProductStore
from eopf.store.cog import EOCogStore
from eopf.store.l0_writers import L0Writers
from eopf.store.safe import EOSafeStore
from eopf.store.store_factory import EOStoreFactory

EOConfiguration().register_requested_parameter("store__convert__use_multithreading", True, True)

if TYPE_CHECKING:  # pragma: no cover
    from eopf.daskconfig.dask_context_manager import DaskContext


def format_storage_options_kwargs(in_kwargs: dict[str, Any]) -> dict[str, Any]:
    """
    This function will set as a sub group "storage_options" the storage info
    the "key", "secret" and "client_kwargs" are available in first level dict of kwargs

    Parameters
    ----------
    in_kwargs: input kwargs

    Returns
    -------
    in_kwargs if ["key", "secret", "client_kwargs"] are not in or
    {"storage_options" : {"key": key, "secret": secret, "client_kwargs": client}, in_kwargs_no_store_options}

    """
    mandatory_storage_keys = ["key", "secret", "client_kwargs"]
    if all([mk in in_kwargs.keys() for mk in mandatory_storage_keys]):
        key = in_kwargs.pop("key")
        secret = in_kwargs.pop("secret")
        client = in_kwargs.pop("client_kwargs")
        return dict(storage_options={"key": key, "secret": secret, "client_kwargs": client}, **in_kwargs)
    return in_kwargs


def create_product(
    filename: str,
    name: str,
    attrs: Optional[MutableMapping[str, Any]] = None,
    product_type: str = "",
    strict: bool = False,
) -> EOProduct:
    store_class: Type[EOProductStore] = EOStoreFactory.get_product_store_by_file(filename)
    return store_class.create_product(filename, name=name, attrs=attrs, product_type=product_type, strict=strict)


def convert_file(
    source_filename: str,
    target_filename: str = "",
    base_dir: str = "",
    output_extension: str = "zarr",
    source_kwargs: Optional[dict[str, Any]] = None,
    target_kwargs: Optional[dict[str, Any]] = None,
) -> EOProductStore:
    if target_kwargs is None:
        target_kwargs = {}
    if source_kwargs is None:
        source_kwargs = {}
    if source_filename.endswith(os.path.sep):
        source_filename = source_filename[:-1]
    source_store_driver: Type[EOProductStore] = EOStoreFactory.get_product_store_by_file(source_filename)
    if target_filename == "":
        if base_dir == "":
            raise MissingConfigurationParameterError("Mandatory basepath if no output filename provided")
        output_filename = os.path.join(
            base_dir,
            product.EOProduct("default", url=source_filename, storage_driver=source_store_driver)
            .open()
            .get_default_file_name_no_extension()
            + "."
            + output_extension,
        )
    else:
        output_filename = target_filename
    # create target store based on extension
    target_store_driver: Type[EOProductStore] = EOStoreFactory.get_product_store_by_filename(output_filename)
    return convert(
        source_store_driver(source_filename),
        target_store_driver(output_filename),
        source_kwargs,
        target_kwargs,
    )


def convert(
    source: EOProductStore,
    target: EOProductStore,
    source_kwargs: Optional[dict[str, Any]] = None,
    target_kwargs: Optional[dict[str, Any]] = None,
) -> EOProductStore:
    """Help to convert a source store format to another by
    writing everything in the target store.

    `source` is open in 'r' mode, and `target` in 'w' mode.

    Parameters
    ----------
    source: EOProductStore
        store to read to retrieve data
    target: EOProductStore
        store to write retrieved data
    source_kwargs: dict, optional
        specific arguments to open the source store
    target_kwargs: dict, optional
        specific arguments to open the write store

    source_kwargs and target_kwargs are dictionaries with the following information
    needed to be connected to the s3 cloud :
        source_kwargs = {
        "key": "xxxxxxxxxxxxxxxxxx",
        "secret": "xxxxxxxxxxxxxxxxxxxxx",
        "client_kwargs": {
            "endpoint_url": "http://s3.eu-central-2.url.com",
            "region_name": "eu-central-2" }}

    Returns
    -------
    EOProductStore the target store updated
    """
    if target_kwargs is None:
        target_kwargs = {}
    if source_kwargs is None:
        source_kwargs = {}
    LOGGER = EOLogging().get_logger("eopf.store.convert")

    def _pass_reconversion_attrs() -> None:
        if isinstance(target, EOSafeStore) and target.product_type in [
            ProductType.S02MSIL1C.name,
            ProductType.S02MSIL2A.name,
            ProductType.S01SSMOCN.name,
            ProductType.S01SIWOCN.name,
        ]:
            # pass to mapping manager to handle regex urls
            # TODO : ugly
            target._mapping_manager._reconversion_attrs = source[""].attrs
        elif isinstance(target, EOSafeStore) and target.product_type in [
            ProductType.S03OLCL0_.name,
            ProductType.S03SLSL0_.name,
            ProductType.S03ALTL0_.name,
            ProductType.S03MWRL0_.name,
        ]:
            # pass to the store so that it can pass it to the accessor
            import numpy as np

            if isinstance(source["conditions/packet_data_length"], EOVariable):
                target._reconversion_attrs = np.asarray(source["conditions/packet_data_length"].data)

    def _pass_cog_attrs() -> None:
        if isinstance(source, EOSafeStore) and source.product_type in [
            ProductType.S01SEWGRH.name,
            ProductType.S01SIWGRH.name,
            ProductType.S01SWVGRH.name,
            ProductType.S01SSMGRH.name,
            ProductType.S01SEWSLC.name,
            ProductType.S01SIWSLC.name,
            ProductType.S01SWVSLC.name,
            ProductType.S01SSMSLC.name,
        ]:
            # for s1 l1 cog store needs the sub_image values
            polarisation = {
                "meanings": source["coordinates/images/polarisation"].attrs["flag_meanings"],
                "values": source["coordinates/images/polarisation"].attrs["flag_values"],
            }
            target._reconversion_attrs = {"polarisation": polarisation}

    def _convert(level: list[str]) -> None:
        if len(level) == 1:
            node_path = ""
            target.write_attrs(node_path, source[node_path].attrs)
            LOGGER.debug(f"Getting attributes: {source[node_path].attrs}")
        else:
            node_path = path_utils.join_path(*level, sep=source.sep)
            LOGGER.debug(f"converting: {node_path} to {path_utils.join_path(*level, sep=target.sep)}")
            target[path_utils.join_path(*level, sep=target.sep)] = source[node_path]
        if source.is_group(node_path):
            for sublevel in source.iter(path_utils.join_path(*level, sep=source.sep)):
                _convert([*level, sublevel])

    def _reconvert() -> None:
        """Conversion from zarr to safe"""

        # S1 L0 conversion
        l0_prods = [
            ProductType.S01SIWRAW.name,
            ProductType.S01SEWRAW.name,
            ProductType.S01SWVRAW.name,
            ProductType.S01SSMRAW.name,
            ProductType.S02MSIL0_.name,
            ProductType.S03OLCL0_.name,
            ProductType.S03SLSL0_.name,
            ProductType.S03ALTL0_.name,
            ProductType.S03MWRL0_.name,
        ]
        if isinstance(target, EOSafeStore) and target.product_type in l0_prods:
            from eopf.product import EOProduct

            source_eop = EOProduct("source_product", storage_driver=source.__class__, url=source.url)
            source_eop.open()
            source_eop.load()
            if isinstance(target, EOSafeStore) and target.product_type in [
                ProductType.S01SIWRAW.name,
                ProductType.S01SEWRAW.name,
                ProductType.S01SWVRAW.name,
                ProductType.S01SSMRAW.name,
            ]:
                L0Writers.S1L0Writer(source_eop, target.url)
            elif isinstance(target, EOSafeStore) and target.product_type in [ProductType.S02MSIL0_.name]:
                raise EOStoreException("Product format not supported")
                # L0Writers.S2L0Writer(source_eop, target.url)
            else:
                L0Writers.S3L0Writer(source_eop, target.url)
        else:
            _convert([""])

    source_kwargs = format_storage_options_kwargs(source_kwargs.copy())
    target_kwargs = format_storage_options_kwargs(target_kwargs.copy())
    source_kwargs.setdefault("mode", OpeningMode.OPEN)
    target_kwargs.setdefault("mode", OpeningMode.CREATE)

    # Check if a dask client is already available, if not instanciate default
    dask_context_manager: Union[Any, DaskContext] = contextlib.nullcontext()
    if EOConfiguration().store__convert__use_multithreading:
        LOGGER.info("MultiThread Convert enabled")
        try:
            client = get_client()
            if client is None:
                # default to multithread local cluster
                dask_context_manager = init_from_eo_configuration()
        except Exception:
            # no client ? # default to EOConfigured one
            dask_context_manager = init_from_eo_configuration()

    with dask_context_manager:
        with source.open(**source_kwargs), target.open(**target_kwargs):
            # get the module LOGGER
            LOGGER = EOLogging().get_logger("eopf.store.conveniences")
            LOGGER.debug(f"Converting {source} to {target}")
            LOGGER.debug(f"Using dask context {dask_context_manager}")
            if isinstance(target, store.safe.EOSafeStore):
                # reconversion from zarr may need some additional attrs
                _pass_reconversion_attrs()
                _reconvert()
            elif isinstance(source, EOSafeStore) and isinstance(target, EOCogStore):
                # S1 L1 needs addionat attrs for conversion to cog format
                _pass_cog_attrs()
                _convert([""])
            else:
                _convert([""])
    return target


@contextlib.contextmanager
def open_store(
    store_or_product: Union[EOProduct, EOProductStore],
    mode: OpeningMode = OpeningMode.OPEN,
    **kwargs: Any,
) -> Iterator[Union[EOProduct, EOProductStore]]:
    """Open an EOProductStore in the given mode.

    help you to open EOProductStore from EOProduct or directly to use
    it as a standard python open function.

    Parameters
    ----------
    store_or_product: EOProductStore or EOProduct
        store to open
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
        store_or_product.open(mode=mode, **kwargs)
        yield store_or_product
    finally:
        store_or_product.close()
