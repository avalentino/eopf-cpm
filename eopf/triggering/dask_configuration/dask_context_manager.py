import importlib
from typing import Any, Optional

from dask.distributed import Client
from importlib_metadata import PackageNotFoundError

from eopf.exceptions import TriggeringConfigurationError
from eopf.logging.log import EOLogging
from eopf.triggering.dask_configuration.dask_cluster_type import (
    ClusterType,
    get_enum_from_value,
)


class DaskContext:
    """Representation of a dask context used to run
    dask with the correct configuration.

    Parameters
    ----------
    cluster_type: type of cluster use
        can be one of:

            * **None**: disable distributed execution
            * **local**: configure a :py:class:`~dask.distributed.LocalCluster`
            * **ssh**: configure a :py:func:`~dask.distributed.SSHCluster`
            * **kubernetes**: configure a :py:class:`~dask_kubernetes.KubeCluster`
            * **pbs**: configure a :py:class:`~dask_jobqueue.PBSCluster`
            * **sge**: configure a :py:class:`~dask_jobqueue.SGECluster`
            * **lsf**: configure a :py:class:`~dask_jobqueue.LSFCluster`
            * **slurm**: configure a :py:class:`~dask_jobqueue.SLURMCluster`
            * **slurm**: configure a :py:class:`~dask_jobqueue.SLURMCluster`
            * **yarn**: configure a :py:class:`~dask_yarn.YarnCluster`
            * **gateway**: configure a :py:class:`~dask_gateway.GatewayCluster`
            * **str**: to pass simple cluster address
            * **custom**: to use Custom cluster class specified by following element in **cluster_config** element.

                - **module**: python path to module containing custom cluster
                - **cluster**: cluster class name
    addr: str
        only for **str** cluster_type, specified cluster address to join.
    cluster_config: dict
        key value pairs of parameters to give to the cluster
    client_config: dict
        element to configure :py:class:`~dask.distributed.Client`
    """

    def __init__(
        self,
        cluster_type: Optional[str] = None,
        addr: Optional[Any] = None,
        cluster_config: dict[str, Any] = {},
        client_config: dict[str, Any] = {},
    ) -> None:
        self._cluster: Optional[Any] = None
        self._logger = EOLogging().get_logger("eopf.triggering.dask_context_manager")
        self._client: Optional[Client] = None
        self._client_config: dict[str, Any] = client_config
        if cluster_type is None:
            return
        self._logger.info(
            f"Initialising an {cluster_type} cluster with client conf : {client_config} "
            f"and cluster config {cluster_config}",
        )
        cluster_type_enum = get_enum_from_value(cluster_type)
        if cluster_type_enum == ClusterType.LOCAL:
            from dask.distributed import LocalCluster

            self._cluster = LocalCluster(**cluster_config)
            self._logger.info(f"DASK Cluster : {str(self._cluster)}")
        elif cluster_type_enum == ClusterType.SSH:
            from dask.distributed import SSHCluster

            self._cluster = SSHCluster(**cluster_config)
            self._logger.info(f"DASK Cluster : {str(self._cluster)}")
        elif cluster_type_enum == ClusterType.KUBERNETES:
            try:
                from dask_kubernetes import KubeCluster

                self._cluster = KubeCluster(**cluster_config)
                self._logger.info(f"DASK Cluster : {str(self._cluster)}")
            except ModuleNotFoundError:
                raise PackageNotFoundError("Package dask_kubernetes should be installed.")
        elif cluster_type_enum == ClusterType.PBS:
            try:
                from dask_jobqueue import PBSCluster

                self._cluster = PBSCluster(**cluster_config)
                self._logger.info(f"DASK Cluster : {str(self._cluster)}")
            except ModuleNotFoundError:
                raise PackageNotFoundError("Package dask_jobqueue should be installed.")
        elif cluster_type_enum == ClusterType.SGE:
            try:
                from dask_jobqueue import SGECluster

                self._cluster = SGECluster(**cluster_config)
                self._logger.info(f"DASK Cluster : {str(self._cluster)}")
            except ModuleNotFoundError:
                raise PackageNotFoundError("Package dask_jobqueue should be installed.")
        elif cluster_type_enum == ClusterType.LSF:
            try:
                from dask_jobqueue import LSFCluster

                self._cluster = LSFCluster(**cluster_config)
                self._logger.info(f"DASK Cluster : {str(self._cluster)}")
            except ModuleNotFoundError:
                raise PackageNotFoundError("Package dask_jobqueue should be installed.")
        elif cluster_type_enum == ClusterType.SLURM:
            try:
                from dask_jobqueue import SLURMCluster

                self._cluster = SLURMCluster(**cluster_config)
                self._logger.info(f"DASK Cluster : {str(self._cluster)}")
            except ModuleNotFoundError:
                raise PackageNotFoundError("Package dask_jobqueue should be installed.")
        elif cluster_type_enum == ClusterType.YARN:
            try:
                from dask_yarn import YarnCluster

                self._cluster = YarnCluster(**cluster_config)
                self._logger.info(f"DASK Cluster : {str(self._cluster)}")
            except ModuleNotFoundError:
                raise PackageNotFoundError("Package dask_yarn should be installed.")
        elif cluster_type_enum == ClusterType.GATEWAY:
            try:
                import dask
                from dask_gateway import GatewayCluster
                from dask_gateway.auth import get_auth

                # one of ("kerberos", "jupŷterhub", "basic") or a python pass to the auth class
                auth_kwargs = cluster_config.pop("auth", {})
                workers = cluster_config.pop("workers", 1)
                auth_type = auth_kwargs.pop("auth")
                dask.config.set({"gateway.auth.kwargs": auth_kwargs})
                auth = get_auth(auth_type)

                cluster = GatewayCluster(**cluster_config, auth=auth)
                if isinstance(workers, int):
                    cluster.scale(workers)
                elif isinstance(workers, dict):
                    cluster.adapt(**workers)
                self._cluster = cluster
            except ModuleNotFoundError:
                raise PackageNotFoundError("Package dask_yarn should be installed.")
        elif cluster_type_enum == ClusterType.STR:
            cluster = addr
            self._cluster = cluster
            self._logger.info(f"DASK Cluster : {str(self._cluster)}")
        elif cluster_type_enum == ClusterType.CUSTOM:
            try:
                module_name = cluster_config.pop("module")
                cluster_class_name = cluster_config.pop("cluster")
                self._cluster = getattr(importlib.import_module(module_name), cluster_class_name)(**cluster_config)
                self._logger.info(f"DASK Cluster : {str(self._cluster)}")
            except ModuleNotFoundError:
                raise ModuleNotFoundError(f"Module {module_name} not found, corresponding package should be installed")
        else:
            raise TriggeringConfigurationError("Invalid dask context configuration")
        self._logger.info(f"DASK Cluster : {str(self._cluster)}")

    def __enter__(self) -> "DaskContext":
        self._logger.debug("Starting dask client")
        print("Starting dask client")
        if self._cluster is not None:
            self._cluster.__enter__()
            self._client = Client(self._cluster, **self._client_config)
            self._logger.info(f"DASK Client : {str(self._client)}")
            self._client.__enter__()
        return self

    def __exit__(self, *args: Any, **kwargs: Any) -> None:
        self._logger.debug("Stopping dask client")
        print("Stopping dask client")
        if self._client is not None:
            self._client.__exit__(*args, **kwargs)
            self._client = None
        if self._cluster is not None:
            self._cluster.__exit__(*args, **kwargs)
            self._cluster = None

    @property
    def cluster(self) -> Optional[Any]:
        return self._cluster

    @property
    def client(self) -> Optional[Client]:
        return self._client
