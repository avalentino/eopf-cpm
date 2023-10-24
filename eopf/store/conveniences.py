import contextlib
import os.path
from functools import wraps
from typing import Any, Callable, Iterator, MutableMapping, Optional, Type, Union

from dask.distributed import Client, LocalCluster

import eopf.product as product
import eopf.store as store
from eopf import EOProduct
from eopf.common import path_utils
from eopf.common.constants import OpeningMode
from eopf.exceptions import MissingConfigurationParameter
from eopf.exceptions.errors import EOStoreException
from eopf.logging import EOLogging
from eopf.store import EOProductStore
from eopf.store.cog import EOCogStore
from eopf.store.l0_writers import L0Writers
from eopf.store.safe import EOSafeStore
from eopf.store.store_factory import EOStoreFactory


def format_kwargs(convert_kwargs: dict[str, Any]) -> dict[str, Any]:
    mandatory_storage_keys = ["key", "secret", "client_kwargs"]
    if all([mk in convert_kwargs.keys() for mk in mandatory_storage_keys]):
        key = convert_kwargs.pop("key")
        secret = convert_kwargs.pop("secret")
        client = convert_kwargs.pop("client_kwargs")
        return dict(storage_options={"key": key, "secret": secret, "client_kwargs": client}, **convert_kwargs)
    return convert_kwargs


def create_product(
    filename: str,
    name: str,
    attrs: Optional[MutableMapping[str, Any]] = None,
    type: str = "",
    strict: bool = False,
) -> EOProduct:
    store_class: Type[EOProductStore] = EOStoreFactory.get_product_store_by_file(filename)
    return store_class.create_product(filename, name=name, attrs=attrs, type=type, strict=strict)


def convert_file(
    source_filename: str,
    target_filename: str = "",
    base_dir: str = "",
    output_extension: str = "zarr",
    source_kwargs: Optional[dict[str, str]] = None,
    target_kwargs: Optional[dict[str, str]] = None,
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
            raise MissingConfigurationParameter("Mandatory basepath if no output filename provided")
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
    target_store_driver: Type[EOProductStore] = EOStoreFactory.get_product_store_by_file(output_filename)
    return convert(
        source_store_driver(source_filename), target_store_driver(output_filename), source_kwargs, target_kwargs
    )


def convert(
    source: EOProductStore,
    target: EOProductStore,
    source_kwargs: Optional[dict[str, Any]] = None,
    target_kwargs: Optional[dict[str, Any]] = None,
) -> store.EOProductStore:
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
        if target.product_type in ["S2MSIL1C", "S2MSIL2A", "S1SSMOCN", "S1SIWOCN"]:  # type: ignore
            # pass to mapping manager to handle regex urls
            # TODO : ugly
            target._mapping_manager._reconversion_attrs = source[""].attrs  # type: ignore
        elif target.product_type in ["S3OLCL0_", "S3SLSL0_", "S3ALTL0_", "S3MWRL0_"]:  # type: ignore
            # pass to the store so that it can pass it to the accessor
            import numpy as np

            target._reconversion_attrs = np.asarray(source["conditions/packet_data_length"].data)

    def _pass_cog_attrs() -> None:
        if source.product_type in ["S1_L1_GRD", "S1_L1_SLC"]:  # type: ignore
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
            "S1SIWRAW",
            "S1SEWRAW",
            "S1SWVRAW",
            "S1SSMRAW",
            "S2MSIL0_",
            "S3OLCL0_",
            "S3SLSL0_",
            "S3ALTL0_",
            "S3MWRL0_",
        ]
        if target.product_type in l0_prods:  # type: ignore
            from eopf.product import EOProduct

            source_eop = EOProduct("source_product", storage_driver=source.__class__, url=source.url)
            source_eop.open()
            source_eop.load()
            if target.product_type in ["S1SIWRAW", "S1SEWRAW", "S1SWVRAW", "S1SSMRAW"]:  # type: ignore
                L0Writers.S1L0Writer(source_eop, target.url)
            elif target.product_type in ["S2MSIL0_"]:  # type: ignore
                raise EOStoreException("Product format not supported")
                # L0Writers.S2L0Writer(source_eop, target.url)
            else:
                L0Writers.S3L0Writer(source_eop, target.url)
        else:
            _convert([""])

    source_kwargs = format_kwargs(source_kwargs.copy())
    target_kwargs = format_kwargs(target_kwargs.copy())
    source_kwargs.setdefault("mode", OpeningMode.OPEN)
    target_kwargs.setdefault("mode", OpeningMode.CREATE)

    with open_store(source, **source_kwargs), open_store(target, **target_kwargs):
        # get the module LOGGER
        LOGGER = EOLogging().get_logger("eopf.store.conveniences")
        LOGGER.debug(f"Converting {source} to {target}")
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


def remote_dask_cluster(config: dict[Any, Any]) -> Any:
    """Wrapper function used to setup a remote dask cluster and run the wrapped function on it

    Parameters
    ----------
    config: Dict
        dictionary with dask cluster configuration parameters

    Returns
    ----------
    Any: the return of the wrapped function

    Examples
    --------
    >>> dask_context = {
    ...    "cluster_type": "gateway",
    ...    "cluster_config": {
    ...        "address": "http://xxx.xxx.xxx.xxx/services/dask-gateway",
    ...        "auth": {
    ...            "auth": "jupyterhub",
    ...            "api_token": "xxxxxxxxxxxxxx"
    ...        },
    ...        "image": "registry.eopf.copernicus.eu/cpm/eopf-cpm:feat-create-docker-image",
    ...        "worker_memory": 4,
    ...        "workers" : 8
    ...    },
    ...    "client_config": {
    ...        "timeout" : "320s"
    ...    }
    ... }
    ...
    >>> @remote_dask_cluster(dask_context)
    >>> def convert_to_native():
    ...     safe_store = EOSafeStore("data/olci.SEN3")
    ...     nc_store = EONetCDFStore("data/olci.nc")
    ...     convert(safe_store, nc_store)
    """
    logger = EOLogging().get_logger("eopf.store.conveniences")

    def wrap_outer(fn: Callable[[Any, Any], Any]) -> Any:
        @wraps(fn)
        def wrap_inner(*args: Any, **kwargs: Any) -> Any:
            if config:
                from dask_gateway import Gateway
                from dask_gateway.auth import JupyterHubAuth

                gateway_api_token = config["cluster_config"]["auth"]["api_token"]
                gateway_url = config["cluster_config"]["address"]
                processor_image = config["cluster_config"]["image"]
                workers = config["cluster_config"].get("workers", 2)
                worker_mem = config["cluster_config"].get("worker_memory", 4)

                auth = JupyterHubAuth(api_token=gateway_api_token)
                gateway = Gateway(address=gateway_url, auth=auth)
                if len(gateway.list_clusters()) > 0:
                    cluster = gateway.connect(gateway.list_clusters()[0].name)
                    cluster_addr = f"{gateway_url}/clusters/{gateway.list_clusters()[0].name}/status"
                    logger.info(f"A cluster was found, reusing, open dashboard at: {cluster_addr}")
                else:
                    cluster = gateway.new_cluster(image=processor_image, worker_memory=worker_mem)
                    cluster_addr = f"{gateway_url}/clusters/{gateway.list_clusters()[0].name}/status"
                    logger.info(f"Cluster created, open dashboard at: {cluster_addr}")
                cluster.scale(workers)
                client = cluster.get_client()
                client.__enter__()
            result = fn(*args, **kwargs)
            return result

        return wrap_inner

    return wrap_outer


def local_dask_cluster(cluster_config: dict[Any, Any]) -> Any:
    """
    Wrapper function used to setup a local dask cluster and run the wrapped function on it
    This wrapper can run with / without a pre-defined configuration.
    Note that the call of the wrapped function must be made inside
    the if __name__ == "__main__" if used in python standalone programs,
    this is not required for dynamic environments like IPython.

    Parameters
    ----------
    cluster_config: Dict
        dictionary with dask cluster configuration parameters

    Returns
    ----------
    Any: the return of the wrapped function

    Examples
    --------
    ... "cluster_config": {
    ...     "n_workers": 2,
    ...     "worker_memory": "2GB",
    ...     "threads_per_worker" : 2
    ... }
    ...
    ... @local_dask_cluster(config=cluster_config)
    ... def conv_to_zarr(input_prod, output_prod):
    ...     ss = EOSafeStore(input_prod)
    ...     zs = EOZarrStore(output_prod)
    ...     convert(ss, zs)
    ...
    ... if __name__ == "__main__":
    ...     input_path = <...>
    ...     output_path = <...>
    ...     conv_to_zarr(input_path, output_path)
    """
    logger = EOLogging().get_logger("eopf.store.conveniences")

    def wrap_outer(fn: Callable[[Any, Any], Any]) -> Any:
        @wraps(fn)
        def wrap_inner(*args: Any, **kwargs: Any) -> Any:
            n_workers = cluster_config.get("n_workers", 4)
            memory_limit = cluster_config.get("memory_limit", "8GB")
            worker_threads = cluster_config.get("threads_per_worker", 2)
            with LocalCluster(
                n_workers=n_workers,
                threads_per_worker=worker_threads,
                memory_limit=memory_limit,
            ) as cluster, Client(
                cluster,
            ) as client:  # noqa
                logger.info(f"Dask dashboard address: {client.dashboard_link}")
                return fn(*args, **kwargs)

        return wrap_inner

    return wrap_outer


@contextlib.contextmanager
def open_store(
    store_or_product: Union[EOProduct, EOProductStore], mode: OpeningMode = OpeningMode.OPEN, **kwargs: Any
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
        if isinstance(store_or_product, EOProduct):
            store = store_or_product.store
            if store is not None:
                store.close()
        else:
            store_or_product.close()
