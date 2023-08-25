from eopf.config.conf import EOPFConfiguration
from eopf.logging.log import EOLogging
from eopf.triggering.dask_configuration.dask_cluster_type import ClusterType
from eopf.triggering.dask_configuration.dask_context_manager import DaskContext


def init_from_configuration() -> DaskContext:
    logger = EOLogging().get_logger("eopf.dask")
    conf = EOPFConfiguration()
    if conf.has_value("dask_context_cluster_type"):
        cluster_type_str = conf.__getattr__("dask_context_cluster_type")
        cluster_config = {}
        client_config = {}
        if cluster_type_str == ClusterType.STR.value:
            if not conf.has_value("dask_context_addr"):
                raise Exception("missing addr conf for STR cluster")
            logger.debug("Initializing an STR dask cluster")
            return DaskContext(cluster_type_str, addr=conf.__getattr__("dask_context_addr"))
        else:
            for c in conf.param_list_available:
                if c.startswith("dask_context_cluster_config_"):
                    cluster_config[c.replace("dask_context_cluster_config_", "")] = conf.__getattr__(c)
                if c.startswith("dask_context_client_config_"):
                    client_config[c.replace("dask_context_client_config_", "")] = conf.__getattr__(c)
            logger.debug(
                f"Initialising an {cluster_type_str} cluster with client conf : {client_config} "
                f"and cluster config {cluster_config}",
            )
            return DaskContext(
                cluster_type=cluster_type_str,
                client_config=client_config,
                cluster_config=cluster_config,
            )
    else:
        logger.debug("Default dask local cluster")
        return DaskContext(cluster_type=ClusterType.LOCAL.value)
