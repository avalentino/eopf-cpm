import importlib
from pathlib import Path
from typing import Any, Optional, Union

import dask.config
from dask.distributed import Client
from distributed import get_client, performance_report
from importlib_metadata import PackageNotFoundError

from eopf.daskconfig.dask_cluster_type import ClusterType
from eopf.exceptions import TriggeringConfigurationError
from eopf.logging.log import EOLogging


class DaskContext:
    """Representation of a dask context used to run
    dask with the correct configuration.

    Parameters
    ----------
    cluster_type: type of cluster use
        can be one of:

            * **None**: don't create a new cluster, just connect to one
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
    performance_report_file : Optional[str]
        path to report file
    """

    def __init__(
        self,
        cluster_type: Optional[ClusterType] = None,
        addr: Optional[Any] = None,
        cluster_config: Optional[dict[str, Any]] = None,
        client_config: Optional[dict[str, Any]] = None,
        performance_report_file: Optional[Union[str, Path]] = None,
    ) -> None:
        self._cluster: Optional[Any] = None
        self._logger = EOLogging().get_logger("eopf.triggering.dask_context_manager")
        self._client: Optional[Client] = None
        self._performance_report_file = performance_report_file
        self._performance_report: Optional[performance_report] = None
        # See https://distributed.dask.org/en/latest/diagnosing-performance.html
        if self._performance_report_file:
            self._performance_report = performance_report(filename=self._performance_report_file)

        if client_config:
            self._client_config: dict[str, Any] = client_config
        else:
            self._client_config = {}
        if cluster_config:
            self._cluster_config: dict[str, Any] = cluster_config
        else:
            self._cluster_config = {}
        self._logger.info(
            f"Initialising an {cluster_type} cluster with client conf : {client_config} "
            f"and cluster config {cluster_config}",
        )
        try:
            client = get_client()
            # if a client exist log its infos
            if client is not None:
                self._logger.warning(f"A Dask client is already active: {id(client)} : {client}")
        except Exception:
            self._logger.debug("No Dask client found")

        if self._performance_report_file:
            self._logger.info(f"Performance report file requested : {self._performance_report_file}")

        if cluster_type is None:
            return

        if cluster_type == ClusterType.LOCAL:
            """
            Starts a local cluster. Options from dask documentation
            https://distributed.dask.org/en/latest/api.html#distributed.LocalCluster:
            name=None, n_workers=None, threads_per_worker=None, processes=None, loop=None, start=None, host=None,
            ip=None, scheduler_port=0, silence_logs=30, dashboard_address=':8787', worker_dashboard_address=None,
            diagnostics_port=None, services=None, worker_services=None, service_kwargs=None, asynchronous=False,
            security=None, protocol=None, blocked_handlers=None, interface=None, worker_class=None,
            scheduler_kwargs=None, scheduler_sync_interval=1, **worker_kwargs

            """
            from dask.distributed import LocalCluster

            self._cluster = LocalCluster(**self._cluster_config)
            self._logger.info(f"DASK Cluster : {str(self._cluster)}")
        elif cluster_type == ClusterType.SSH:
            from dask.distributed import SSHCluster

            self._cluster = SSHCluster(**self._cluster_config)
            self._logger.info(f"DASK Cluster : {str(self._cluster)}")
        elif cluster_type == ClusterType.KUBERNETES:
            try:
                from dask_kubernetes import KubeCluster

                self._cluster = KubeCluster(**self._cluster_config)
                self._logger.info(f"DASK Cluster : {str(self._cluster)}")
            except ModuleNotFoundError:
                raise PackageNotFoundError("Package dask_kubernetes should be installed.")
        elif cluster_type == ClusterType.PBS:
            try:
                from dask_jobqueue import PBSCluster

                self._cluster = PBSCluster(**self._cluster_config)
                self._logger.info(f"DASK Cluster : {str(self._cluster)}")
            except ModuleNotFoundError:
                raise PackageNotFoundError("Package dask_jobqueue should be installed.")
        elif cluster_type == ClusterType.SGE:
            try:
                from dask_jobqueue import SGECluster

                self._cluster = SGECluster(**self._cluster_config)
                self._logger.info(f"DASK Cluster : {str(self._cluster)}")
            except ModuleNotFoundError:
                raise PackageNotFoundError("Package dask_jobqueue should be installed.")
        elif cluster_type == ClusterType.LSF:
            try:
                from dask_jobqueue import LSFCluster

                self._cluster = LSFCluster(**self._cluster_config)
                self._logger.info(f"DASK Cluster : {str(self._cluster)}")
            except ModuleNotFoundError:
                raise PackageNotFoundError("Package dask_jobqueue should be installed.")
        elif cluster_type == ClusterType.SLURM:
            try:
                from dask_jobqueue import SLURMCluster

                self._cluster = SLURMCluster(**self._cluster_config)
                self._logger.info(f"DASK Cluster : {str(self._cluster)}")
            except ModuleNotFoundError:
                raise PackageNotFoundError("Package dask_jobqueue should be installed.")
        elif cluster_type == ClusterType.YARN:
            try:
                from dask_yarn import YarnCluster

                self._cluster = YarnCluster(**self._cluster_config)
                self._logger.info(f"DASK Cluster : {str(self._cluster)}")
            except ModuleNotFoundError:
                raise PackageNotFoundError("Package dask_yarn should be installed.")
        elif cluster_type == ClusterType.GATEWAY:
            try:
                from dask_gateway import Gateway
                from dask_gateway.auth import get_auth

                # setup gateway Auth
                # one of ("kerberos", "jupŷterhub", "basic") or a python pass to the auth class
                auth_kwargs = self._cluster_config.pop("auth", {})
                workers = self._cluster_config.pop("workers", 1)
                auth_type = auth_kwargs.pop("auth")
                auth_class = get_auth(auth_type)
                auth = auth_class(**auth_kwargs)
                # setup gateway
                gateway_url = self._cluster_config.pop("address")
                gateway = Gateway(address=gateway_url, auth=auth)
                available_clusters = gateway.list_clusters()
                # reuse existing cluster ?
                previous_cluster_name = self._cluster_config.pop("reuse_cluster", None)
                if previous_cluster_name is not None and any(
                    previous_cluster_name == cluster.name for cluster in available_clusters
                ):
                    self._logger.info(f"Reusing previous cluster {previous_cluster_name}")
                    self._logger.debug(
                        f"Previous cluster status page : {gateway_url}/clusters/{previous_cluster_name}/status",
                    )
                    cluster = gateway.connect(previous_cluster_name)
                else:
                    self._logger.info(f"Creating new cluster with config {self._cluster_config}")
                    cluster = gateway.new_cluster(**self._cluster_config)
                # scale the cluster
                if isinstance(workers, int):
                    cluster.scale(workers)
                elif isinstance(workers, dict):
                    cluster.adapt(**workers)
                # register to self
                self._cluster = cluster
            except ModuleNotFoundError:
                raise PackageNotFoundError("Package dask_gateway should be installed.")
        elif cluster_type == ClusterType.STR:
            cluster = addr
            self._cluster = cluster
            self._logger.info(f"DASK Cluster : {str(self._cluster)}")
        elif cluster_type == ClusterType.CUSTOM:
            try:
                module_name = self._cluster_config.pop("module")
                cluster_class_name = self._cluster_config.pop("cluster")
                self._cluster = getattr(importlib.import_module(module_name), cluster_class_name)(
                    **self._cluster_config,
                )
                self._logger.info(f"DASK Cluster : {str(self._cluster)}")
            except ModuleNotFoundError:
                raise ModuleNotFoundError(f"Module {module_name} not found, corresponding package should be installed")
        else:
            raise TriggeringConfigurationError("Invalid dask context configuration")
        self._logger.info(f"DASK Cluster : {str(self._cluster)}")

    def __del__(self) -> None:
        if self._cluster is not None:
            self._cluster.close()
        self._cluster = None
        self._client = None
        self._performance_report = None

    def __enter__(self) -> "DaskContext":
        self._logger.debug(f"Starting dask client and cluster {self}")
        if self._cluster is not None:
            self._cluster.__enter__()
            self._logger.debug(f"Starting dask cluster : {id(self._cluster)}")
            self._client = Client(self._cluster, **self._client_config)
        else:
            self._client = Client(**self._client_config)
        self._logger.info(f"DASK Client : {str(self._client)}")
        self._logger.debug(f"Starting dask client : {id(self._client)}")
        self._client.__enter__()
        self._client.run(lambda dask_worker: dask_worker.transfer_outgoing_log)
        self._client.run(lambda dask_worker: dask_worker.transfer_incoming_log)
        if self._performance_report:
            self._performance_report.__enter__()
        return self

    def __exit__(self, *args: Any, **kwargs: Any) -> None:
        self._logger.debug(f"Stopping dask client and cluster {self}")
        if self._performance_report:
            self._performance_report.__exit__(*args, **kwargs)
        if self._client is not None:
            self._logger.debug(f"Stopping dask client : {id(self._client)}")
            self._client.close()
            self._client.__exit__(*args, **kwargs)
            self._client = None
        if self._cluster is not None:
            self._logger.debug(f"Stopping dask cluster : {id(self._cluster)}")
            self._cluster.close()
            self._cluster.__exit__(*args, **kwargs)
            self._cluster = None
        # Deactivate automatic 'dask.distributed' scheduler search as this one is deactivated
        dask.config.set(scheduler=None)

    @property
    def cluster(self) -> Optional[Any]:
        return self._cluster

    @property
    def client(self) -> Optional[Client]:
        return self._client

    def __str__(self) -> str:
        return f"cluster : {self.cluster}, client : {self.client}"
