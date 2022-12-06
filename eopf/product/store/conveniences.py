from functools import wraps
from typing import Any, Callable

from dask.distributed import Client, LocalCluster

from eopf.product.store.abstract import EOProductStore
from eopf.product.utils import join_path


def check_kwargs(connection_kwargs: dict[str, Any], source: Any = None) -> dict[str, Any]:
    other_accepted_kwargs = [
        "delayed_writing",
        "s3",
        "storage_options",
        "driver",
        "compress",
        "predictor",
        "num_threads",
        "zlib",
        "complevel",
        "shuffle",
    ]
    mandatory_storage_keys = ["key", "secret", "client_kwargs"]
    mandatory_client_keys = ["endpoint_url", "region_name"]
    if not connection_kwargs:
        # if kwargs are not defined
        return {}
    # handle new f.s. for zipped sources
    if hasattr(source, "url"):
        if source.url.startswith("zip"):  # type: ignore
            return dict(storage_options=dict(s3=connection_kwargs))

    # Do not modify if kwargs contains any other arguments different that connection's one.
    if any([other_key in connection_kwargs.keys() for other_key in other_accepted_kwargs]):
        return connection_kwargs

    # check storage keys
    if not all([key in connection_kwargs.keys() for key in mandatory_storage_keys]):
        raise ValueError("S3 credentials dict must contain key, secret, client_kwargs at top level")
    # check client keys
    if not all([key in connection_kwargs["client_kwargs"].keys() for key in mandatory_client_keys]):
        raise ValueError("S3 credentials dict must contain endpoint_url and region name in client kwargs")
    # place credentials into another container with "storage_options", used by s3fs connector.
    return dict(storage_options=connection_kwargs)


def convert(
    source: EOProductStore,
    target: EOProductStore,
    source_kwargs: dict[str, Any] = {},
    target_kwargs: dict[str, Any] = {},
) -> EOProductStore:
    """Help to convert a source store format to another by
    writting everything in the target store.

    `source` is open in 'r' mode, and `target` in 'w' mode.

    Parameters
    ----------
    source: EOProductStore
        store to read to retrieve data
    target: EOProductStore
        store to write retrived data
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
    EOProductStore
    """
    from eopf.product import open_store

    def _pass_reconversion_attrs() -> None:

        if target.product_type in ["S2_MSIL1C", "S2_MSIL2A", "S1_OCN_SM", "S1_OCN_IW"]:  # type: ignore
            # pass to mapping manager to handle regex urls
            target._accessor_manager._reconversion_attrs = source[""].attrs  # type: ignore
        elif target.product_type == "S3_L0":  # type: ignore
            # pass to the store so that it can pass it to the accessors
            import numpy as np

            target._reconversion_attrs = np.asarray(source["conditions/packet_data_length"].data)

    def _pass_cog_attrs() -> None:

        if source.product_type == "S1_L1":  # type: ignore
            # for s1 l1 cog store needs the sub_image values
            flag_values = source["coordinates/images/polarisation"].attrs["flag_values"]
            flag_meanings = source["coordinates/images/polarisation"].attrs["flag_meanings"]
            values = source["coordinates/images/polarisation"].data
            dict_polarisation = {"flag_values": flag_values, "flag_meanings": flag_meanings, "values": values}
            target._reconversion_attrs = dict_polarisation

    def _convert(level: list[str]) -> None:
        if len(level) == 1:
            node_path = ""
            target.write_attrs(node_path, source[node_path].attrs)
        else:
            node_path = join_path(*level, sep=source.sep)
            target[join_path(*level, sep=target.sep)] = source[node_path]
        if source.is_group(node_path):
            for sublevel in source.iter(join_path(*level, sep=source.sep)):
                _convert([*level, sublevel])

    def _reconvert() -> None:
        """Conversion from zarr to safe"""

        # S1 L0 conversion
        if target.product_type in ["S1_L0", "S2_L0"]:  # type: ignore
            from eopf.product.core import EOProduct
            from eopf.product.store.memmap_accessors import L0Writers

            source_eop = EOProduct("source_product", storage=source)
            source_eop.open()
            source_eop.load()
            if target.product_type == "S1_L0":  # type: ignore
                L0Writers.S1L0Writer(source_eop, target.url)
            else:
                L0Writers.S2L0Writer(source_eop, target.url)
        else:
            _convert([""])

    source_kwargs = check_kwargs(source_kwargs.copy(), source)
    target_kwargs = check_kwargs(target_kwargs.copy())
    source_kwargs.setdefault("mode", "r")
    target_kwargs.setdefault("mode", "w")

    from eopf.product.store import EOCogStore, EOSafeStore

    with (open_store(source, **source_kwargs), open_store(target, **target_kwargs)):
        if isinstance(target, EOSafeStore):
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
    >>> def conv():
    ...     safe_store = EOSafeStore("data/olci.SEN3")
    ...     nc_store = EONetCDFStore("data/olci.nc")
    ...     convert(safe_store, nc_store)
    """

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
                    print(f"A cluster was found, reusing, open dashboard at: {cluster_addr}")
                else:
                    cluster = gateway.new_cluster(image=processor_image, worker_memory=worker_mem)
                    cluster_addr = f"{gateway_url}/clusters/{gateway.list_clusters()[0].name}/status"
                    print(f"Cluster created, open dashboard at: {cluster_addr}")
                cluster.scale(workers)
                client = cluster.get_client()
                client.__enter__()
            result = fn(*args, **kwargs)
            return result

        return wrap_inner

    return wrap_outer


def local_dask_cluster(config: dict[Any, Any]) -> Any:
    """
    Wrapper function used to setup a local dask cluster and run the wrapped function on it
    This wrapper can run with / without a pre-defined configuration.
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
    ...        "workers": 4,
    ...        "worker_memory": 8GB,
    ...        "threads_per_worker" : 2
    ...    },
    ...    "client_config": {
    ...        "timeout" : "320s"
    ...    }
    ... }

    """

    def wrap_outer(fn: Callable[[Any, Any], Any]) -> Any:
        @wraps(fn)
        def wrap_inner(*args: Any, **kwargs: Any) -> Any:
            workers = config["cluster_config"].get("workers", 4)
            worker_mem = config["cluster_config"].get("worker_memory", "8GB")
            worker_threads = config["cluster_config"].get("threads_per_worker", 2)
            with LocalCluster(
                n_workers=workers,
                threads_per_worker=worker_threads,
                memory_limit=worker_mem,
            ) as cluster, Client(
                cluster,
            ) as client:  # noqa
                return fn(*args, **kwargs)

        return wrap_inner

    return wrap_outer
