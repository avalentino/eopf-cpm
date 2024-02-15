from functools import wraps
from typing import Any, Callable

from distributed import Client, LocalCluster

from eopf.config.config import EOConfiguration
from eopf.daskconfig.dask_cluster_type import ClusterType
from eopf.daskconfig.dask_context_manager import DaskContext
from eopf.logging.log import EOLogging


def init_from_eo_configuration() -> DaskContext:
    logger = EOLogging().get_logger("eopf.dask")
    conf = EOConfiguration()
    if conf.has_value("dask_context__cluster_type"):
        cluster_type_str = conf.__getattr__("dask_context__cluster_type")
        cluster_config = {}
        auth_config = {}
        client_config = {}
        if cluster_type_str == ClusterType.STR.value:
            if not conf.has_value("dask_context__addr"):
                raise Exception("missing addr conf for STR cluster")
            logger.debug("Initializing an STR dask cluster")
            return DaskContext(cluster_type_str, addr=conf.__getattr__("dask_context__addr"))
        else:
            for c in conf.param_list_available:
                if c.startswith("dask_context__cluster_config__"):
                    if c.startswith("dask_context__cluster_config__auth__"):
                        auth_config[c.replace("dask_context__cluster_config__auth__", "")] = conf.__getattr__(c)
                    else:
                        cluster_config[c.replace("dask_context__cluster_config__", "")] = conf.__getattr__(c)
                if c.startswith("dask_context__client_config__"):
                    client_config[c.replace("dask_context__client_config__", "")] = conf.__getattr__(c)
            logger.debug(
                f"Initialising an {cluster_type_str} cluster with client conf : {client_config} "
                f"and cluster config {cluster_config}",
            )
            if len(auth_config) > 0:
                cluster_config["auth"] = auth_config
            return DaskContext(
                cluster_type=ClusterType(cluster_type_str),
                client_config=client_config,
                cluster_config=cluster_config,
            )
    else:
        logger.debug("Default dask local cluster")
        return DaskContext(cluster_type=ClusterType.LOCAL)


def remote_dask_cluster_decorator(config: dict[Any, Any]) -> Any:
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
    >>> dask_config = {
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
    >>> @remote_dask_cluster_decorator(dask_config)
    >>> def convert_to_native():
    ...     safe_store = EOSafeStore("data/olci.SEN3")
    ...     nc_store = EONetCDFStore("data/olci.nc")
    ...     convert(safe_store, nc_store)
    """
    logger = EOLogging().get_logger("eopf.daskconfig.dask_utils")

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


def local_dask_cluster_decorator(cluster_config: dict[Any, Any]) -> Any:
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
    ... @local_dask_cluster_decorator(config=cluster_config)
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
