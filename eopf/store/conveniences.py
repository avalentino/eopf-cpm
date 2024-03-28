import contextlib
import os.path
from typing import TYPE_CHECKING, Any, MutableMapping, Optional, Type, Union

from distributed import get_client

from eopf import EOConfiguration, EOProduct
from eopf.common.constants import OpeningMode
from eopf.daskconfig import init_from_eo_configuration
from eopf.exceptions import MissingConfigurationParameterError
from eopf.logging import EOLogging
from eopf.store import EOProductStore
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
    **kwargs: Any,
) -> EOProduct:
    store_class: Type[EOProductStore] = EOStoreFactory.get_product_store_by_file(filename)
    return store_class.create_product(
        filename,
        name=name,
        attrs=attrs,
        product_type=product_type,
        strict=strict,
        **kwargs,
    )


def convert_file(
    source_filename: str,
    target_filename: str = "",
    base_dir: str = "",
    output_extension: str = "zarr",
    source_kwargs: Optional[dict[str, Any]] = None,
    target_kwargs: Optional[dict[str, Any]] = None,
) -> EOProduct:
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
            source_store_driver(url=source_filename)
            .open(**format_storage_options_kwargs(source_kwargs))
            .load()
            .get_default_file_name_no_extension()
            + "."
            + output_extension,
        )

    else:
        output_filename = target_filename
    # create target store based on extension
    # create the open kwargs by removing the storage_options args
    open_source_kwargs = source_kwargs.copy()
    open_source_kwargs = format_storage_options_kwargs(open_source_kwargs)
    open_source_kwargs.pop("storage_options", None)
    open_target_kwargs = target_kwargs.copy()
    open_target_kwargs = format_storage_options_kwargs(open_target_kwargs)
    open_target_kwargs.pop("storage_options", None)
    # get the target store
    target_store_driver: Type[EOProductStore] = EOStoreFactory.get_product_store_by_filename(output_filename)
    return convert(
        source_store_driver(source_filename, **format_storage_options_kwargs(source_kwargs)),
        target_store_driver(output_filename, **format_storage_options_kwargs(target_kwargs)),
        open_source_kwargs,
        open_target_kwargs,
    )


def convert(
    source: EOProductStore,
    target: EOProductStore,
    source_kwargs: Optional[dict[str, Any]] = None,
    target_kwargs: Optional[dict[str, Any]] = None,
) -> EOProduct:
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
            product = source.load()
            target["default"] = product
            return product
