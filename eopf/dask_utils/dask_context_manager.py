#
# Copyright 2026 CS - SOPRA STERIA
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""
dask_context_manager.py

Dask context manager implementation

"""

import logging
import math
from importlib.metadata import PackageNotFoundError
from importlib.util import find_spec
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Optional, Union

import dask.config
import distributed
import psutil
from dask.distributed import Client
from dask.system import CPU_COUNT
from dask.utils import parse_bytes
from distributed import LocalCluster, get_client, get_task_stream, performance_report
from distributed.diagnostics import MemorySampler

from eopf.common import functions_utils
from eopf.dask_utils.auto_gc_plugin import AutoGCPlugin
from eopf.dask_utils.dask_cluster_type import ClusterType
from eopf.dask_utils.dask_helpers import wait_for_workers
from eopf.exceptions import TriggeringConfigurationError
from eopf.exceptions.errors import DaskClusterNotFound, DaskClusterTimeout, TimeOutError

if TYPE_CHECKING:
    pass


logger = logging.getLogger(__name__)


class DaskContext:
    """
    Representation of a dask context used to run
    dask with the correct configuration in a context manager

    Parameters
    ----------
    cluster_type: type of cluster to use
        can be one of:

            * **None**: don't create a new cluster, just connect to one
            * **local**: configure a :py:class:`~dask.distributed.LocalCluster`
            * **gateway**: configure a :py:class:`~dask_gateway.GatewayCluster`
            * **address**: to pass simple cluster address in the addr parameter
    address: str
        deprecated shortcut for the scheduler address. Prefer
        ``cluster_type=ClusterType.ADDRESS`` with the address in
        ``client_config``.
    cluster_config: dict
        key value pairs of parameters to give to the cluster constructor
    client_config: dict
        element to configure :py:class:`~dask.distributed.Client`
    performance_report_file : Optional[str]
        path to report file
    task_stream_file : Optional[str]
        path to task stream HTML file
    memory_sampler_file : Optional[str]
        path to CSV file containing sampled memory usage
    memory_sampler_config : Optional[dict]
        config for the memory sampler, mainly interval and measure. If a measures list is in dict, one csv file will be
        exported per measure.
    wait_for_workers: bool
        Whether to wait for the configured minimum workers after client creation.
    wait_timeout: int
        Timeout in seconds for worker readiness.
    wait_raises: bool
        Whether worker readiness timeout should raise.
    connect_timeout: int
        Timeout in seconds for Dask Gateway cluster creation or connection.
    forward_worker_logger: Optional[str]
        Activate worker log forward on this logger name
    forward_worker_logger_level: int
        Logging level used when forwarding worker logs
    auto_gc: bool
        Whether to register the worker plugin that runs garbage collection
        after task execution.
    """

    def __init__(
        self,
        cluster_type: ClusterType | str,
        *,
        cluster_config: Optional[dict[str, Any]] = None,
        client_config: Optional[dict[str, Any]] = None,
        performance_report_file: Optional[Union[str, Path]] = None,
        task_stream_file: Optional[Union[str, Path]] = None,
        memory_sampler_file: Optional[Union[str, Path]] = None,
        memory_sampler_config: Optional[dict[str, Any]] = None,
        wait_for_workers: Optional[bool] = None,
        wait_timeout: Optional[int] = None,
        wait_raises: Optional[bool] = None,
        connect_timeout: Optional[int] = None,
        forward_worker_logger: Optional[str] = None,
        forward_worker_logger_level: int = logging.NOTSET,
        auto_gc: Optional[bool] = None,
    ) -> None:
        self._cluster_type = self._validated_cluster_type(cluster_type)
        self._client_config = client_config if client_config else {}
        self._cluster_config = cluster_config if cluster_config else {}
        self._wait_workers = self._value_or_default(wait_for_workers, False)
        self._wait_timeout = self._value_or_default(wait_timeout, 120)
        self._wait_raises = self._value_or_default(wait_raises, True)
        self._connect_timeout = self._value_or_default(connect_timeout, 60)
        self._performance_report_file = performance_report_file
        self._task_stream_file = task_stream_file
        self._memory_sampler_file = Path(memory_sampler_file) if memory_sampler_file is not None else None
        self._memory_sampler_config = memory_sampler_config if memory_sampler_config is not None else {}
        self._forward_worker_logger: Optional[str] = forward_worker_logger
        self._forward_worker_logger_level: Optional[int] = forward_worker_logger_level
        self._auto_gc = self._value_or_default(auto_gc, True)

        # internal state
        self._cluster: Optional[Any] = None
        self._client: Optional[Client] = None
        self._performance_report: Optional[performance_report] = None
        self._task_stream: Optional[get_task_stream] = None
        self._memory_sampler: Optional[MemorySampler] = None
        self._memory_sampler_contexts: list[Any] = []
        self._minimum_workers: int = 0

        # See https://distributed.dask.org/en/latest/diagnosing-performance.html
        # init performance report
        self._init_performance_report()

        # Init memory sampler
        self._init_memory_sampler(self._cluster_type)

        logger.info(
            f"Initialising an {cluster_type} cluster with client conf : {self._client_config} "
            f"and cluster config {self._cluster_config}",
        )

        # detect any other client, this might cause conflict on the cluster
        self._detect_existing_client()

        # setup cluster
        self._setup_cluster(self._cluster_type)

    @staticmethod
    def _validated_cluster_type(cluster_type: ClusterType | str) -> ClusterType:
        if cluster_type is None:
            raise ValueError("Cluster type cannot be None")
        return ClusterType(cluster_type)

    @staticmethod
    def _value_or_default[T](value: Optional[T], default: T) -> T:
        if value is None:
            return default
        return value

    def _setup_cluster(self, cluster_type: ClusterType | None) -> None:
        setup_dict: dict[ClusterType | None, Callable[[], None]] = {
            None: lambda: logger.info("No cluster requested"),
            ClusterType.LOCAL: self._setup_local_cluster,
            ClusterType.GATEWAY: self._setup_gateway_cluster,
            ClusterType.ADDRESS: self._setup_address_cluster,
        }
        if self._cluster_type not in setup_dict:
            raise TriggeringConfigurationError("Unhandled dask context cluster type")
        # Setup the cluster
        setup_dict[self._cluster_type]()
        if cluster_type is not None:
            logger.info(f"DASK Cluster : {str(self._cluster)}")

    def __str__(self) -> str:
        cluster_type = self._cluster_type.value if self._cluster_type is not None else None
        return f"cluster_type : {cluster_type}, cluster : {self._cluster}, client : {self._client}"

    def __del__(self) -> None:
        """
        Destructor to clean resources

        Returns
        -------

        """
        if self._client is not None:
            self._client.close()
        if self._cluster is not None:
            self._cluster.close()
        self._cluster = None
        self._client = None
        self._performance_report = None
        self._task_stream = None
        self._memory_sampler = None
        self._memory_sampler_contexts = []

    def __enter__(self) -> "DaskContext":
        """
        Context manager enter

        Returns
        -------

        """

        logger.debug("Starting dask client and cluster")

        if self._cluster is not None:
            self._cluster.__enter__()
            logger.debug(f"Starting dask cluster : {id(self._cluster)}")
            self._client = Client(address=self._cluster, **self._client_config)
        else:
            logger.debug(f"No cluster created at init(), using Client({self._client_config})")
            self._client = Client(**self._client_config)
        # Initiate client
        logger.info(f"Dask Client : {str(self._client)}")
        logger.debug(f"Starting dask client : {id(self._client)}")
        if self._auto_gc:
            self._client.register_plugin(AutoGCPlugin(), name="auto-gc")
        self._client.__enter__()
        self._log_dashboard_status()
        # Wait for the minimum workers to be available:
        if self._wait_workers:
            logger.info(f"Waiting for {self._minimum_workers} workers to be ready")
            try:
                wait_for_workers(self._minimum_workers, timeout=self._wait_timeout)
            except DaskClusterTimeout:
                logger.warning("Minimum number of worker not reached !")
                if self._wait_raises:
                    raise

        # Forwarding workers logs
        if self._forward_worker_logger is not None:
            self._client.forward_logging(
                logger_name=self._forward_worker_logger,
                level=self._forward_worker_logger_level,
            )

        if self._performance_report:
            self._performance_report.__enter__()
        self._init_task_stream()
        if self._task_stream:
            self._task_stream.__enter__()
        if self._memory_sampler is not None:
            self._memory_sampler_contexts = self._start_memory_sampler_contexts()
        return self

    def _log_dashboard_status(self) -> None:
        """Log the dashboard link only when dashboard dependencies are installed."""
        if self._client is None:
            return
        if find_spec("bokeh") is None:
            logger.warning(
                "Dask dashboard requested but 'bokeh' is not installed. Install it with the eopf[visualize] target.",
            )
            return
        logger.info(f"Dask dashboard address: {self._client.dashboard_link}")

    def __exit__(self, *args: Any, **kwargs: Any) -> None:
        """
        Context manager exit

        Parameters
        ----------
        args
        kwargs

        Returns
        -------

        """

        logger.debug(f"Stopping dask client and cluster {self}")
        if self._performance_report:
            try:
                self._performance_report.__exit__(*args, **kwargs)
            except RecursionError:
                logger.error(
                    "Well known dask recursion error in performance report writing, skipping the generation",
                )
        if self._task_stream:
            self._task_stream.__exit__(*args, **kwargs)
        for memory_sampler_context in reversed(self._memory_sampler_contexts):
            memory_sampler_context.__exit__(*args, **kwargs)
        if self._memory_sampler_contexts:
            self._export_memory_sampler_csv()

        if self._client is not None:
            logger.debug(f"Stopping dask client : {id(self._client)}")
            logger.debug(f"processing : {self._client.processing()}")
            if self._auto_gc:
                self._client.unregister_worker_plugin(name="auto-gc")
            self._client.__exit__(*args, **kwargs)

        if self._cluster is not None:
            logger.debug(f"Stopping dask cluster : {id(self._cluster)}")
            self._cluster.__exit__(*args, **kwargs)

        self._client = None
        self._memory_sampler_contexts = []
        self._cluster = None

    @property
    def cluster(self) -> Any:
        """
        Get the cluster

        Returns
        -------

        """
        if self._cluster is None:
            raise ValueError("No dask cluster !!!")
        return self._cluster

    @property
    def client(self) -> Client:
        """
        Get the client

        Returns
        -------

        """
        if self._client is None:
            raise ValueError("No dask client !!!")
        return self._client

    @property
    def client_or_none(self) -> Client | None:
        return self._client

    def _init_memory_sampler(self, cluster_type: ClusterType | None) -> None:
        """
        Init the memory sampler

        Parameters
        ----------
        cluster_type

        Returns
        -------

        """

        if self._memory_sampler_file:
            if cluster_type in (
                ClusterType.LOCAL,
                ClusterType.GATEWAY,
                ClusterType.ADDRESS,
            ):
                self._memory_sampler = MemorySampler()
                logger.info(
                    f"Memory sampler CSV requested : {self._memory_sampler_file}, config={self._memory_sampler_config}",
                )
            else:
                logger.warning("Memory sampling can't be produced in a no dask distributed environment")

    def _init_performance_report(self) -> None:
        if not self._performance_report_file:
            return

        if self._cluster_type in (
            ClusterType.LOCAL,
            ClusterType.GATEWAY,
            ClusterType.ADDRESS,
        ):
            # if bokeh is missing disable reports
            if find_spec("bokeh") is None:
                logger.warning(
                    "Performance report requested but 'bokeh' is not installed. "
                    "Install it with pip or use the eopf[visualize] target",
                )
                self._performance_report = None
                return
            self._performance_report = performance_report(filename=self._performance_report_file)
            logger.info(f"Performance report file requested : {self._performance_report_file}")
        else:
            logger.warning("Performance report can't be produced in a no dask distributed environment")

    def _init_task_stream(self) -> None:
        if not self._task_stream_file:
            return

        if self._cluster_type in (
            ClusterType.LOCAL,
            ClusterType.GATEWAY,
            ClusterType.ADDRESS,
        ):
            if find_spec("bokeh") is None:
                logger.warning(
                    "Task stream requested but 'bokeh' is not installed. "
                    "Install it with pip or use the eopf[visualize] target",
                )
                self._task_stream = None
                return
            self._task_stream = get_task_stream(plot="save", filename=str(self._task_stream_file))
            logger.info(f"Task stream file requested : {self._task_stream_file}")
        else:
            logger.warning("Task stream can't be produced in a no dask distributed environment")

    def _detect_existing_client(self) -> None:
        """
        Detect any other client as this might cause conflict on the cluster

        For we keep going with a warning

        Returns
        -------

        """
        try:
            client = get_client()
            # if a client exist log its infos
            if client is not None:
                logger.warning(
                    f"A Dask client is already active: {id(client)} : {client}"
                    f", creating a new one can result in"
                    f"strange behaviour",
                )
        except ValueError:
            logger.debug("No Dask client active, proceeding")

    def _setup_address_cluster(self) -> None:
        if "address" not in self._client_config:
            raise TriggeringConfigurationError(
                "address parameter or in client config is mandatory for STR cluster connexion",
            )

    def _setup_local_cluster(self) -> None:
        """
        Starts a local cluster. Options from dask documentation
        https://distributed.dask.org/en/latest/api.html#distributed.LocalCluster:
        name=None, n_workers=None, memory_limit: str, float, int, or None, default “auto”,
        threads_per_worker=None, processes=None, loop=None, start=None, host=None,
        ip=None, scheduler_port=0, silence_logs=30, dashboard_address=':8787', worker_dashboard_address=None,
        diagnostics_port=None, services=None, worker_services=None, service_kwargs=None, asynchronous=False,
        security=None, protocol=None, blocked_handlers=None, interface=None, worker_class=None,
        scheduler_kwargs=None, scheduler_sync_interval=1, **worker_kwargs

        """
        self.__compute_local_n_workers()
        self._minimum_workers = self._cluster_config.get("n_workers", 0)
        self._cluster = LocalCluster(**self._cluster_config)

    def __compute_local_n_workers(self) -> None:
        """
        Compute the local workers to use depending on parameters
        Particularly if you want a memory driven cluster size, dask doesn't provide this feature
        If you already provides a n_worker parameter the minimum between possible and your number will be set

        Warnings
        --------
        - Memory limit as per Dask documentation is worker wise. This means that threads_per_worker shares it.


        Returns
        -------
        None, the _cluster_config is filled instead

        """
        if "memory_limit" in self._cluster_config and isinstance(self._cluster_config["memory_limit"], str):
            # Compute the overall possible number of worker possible on the machine
            available_memory = round(psutil.virtual_memory().available / (1024**3))
            memory_limit_gb = parse_bytes(self._cluster_config["memory_limit"]) / (1024**3)
            nb_possible_workers = min(math.floor(available_memory / memory_limit_gb), CPU_COUNT)
            n_workers = min(nb_possible_workers, self._cluster_config.get("n_workers", CPU_COUNT))
            # Minimum one worker
            n_workers = max(n_workers, 1)
            self._cluster_config["n_workers"] = n_workers

    def _setup_gateway_cluster(self) -> None:
        try:
            from dask_gateway import Gateway  # pylint: disable=import-outside-toplevel
            from dask_gateway.auth import get_auth  # pylint: disable=import-outside-toplevel
            from dask_gateway.client import ClusterStatus  # pylint: disable=import-outside-toplevel

            auth = self._gateway_auth(get_auth)
            n_workers: Optional[int | dict[str, Any]] = self._cluster_config.pop("n_workers", None)
            gateway_url = self._cluster_config.pop("address", None)  # can be omitted if in a dask gateway environment
            gateway = Gateway(address=gateway_url, auth=auth)
            gateway_options = gateway.cluster_options(use_local_defaults=False)
            logger.info(
                "Available options on gateway: %s",
                [{"name": name, "value": value} for name, value in gateway_options.items()],
            )

            previous_cluster_name: Optional[str] = self._cluster_config.pop("reuse_cluster", None)
            connect_timeout = self._connect_timeout
            if previous_cluster_name is not None:
                cluster = self._connect_gateway_cluster(
                    gateway=gateway,
                    gateway_url=gateway_url,
                    previous_cluster_name=previous_cluster_name,
                    running_status=ClusterStatus.RUNNING,
                    connect_timeout=connect_timeout,
                )
            else:
                cluster = self._create_gateway_cluster(gateway=gateway, connect_timeout=connect_timeout)

            if n_workers is not None:
                self._scale_gateway_cluster(cluster, n_workers)
            self._cluster = cluster
        except ModuleNotFoundError as exc:
            raise PackageNotFoundError("Package dask_gateway should be installed.") from exc

    def _gateway_auth(self, get_auth: Callable[[str | None], Any]) -> Any:
        """
        Build Dask Gateway authentication from cluster configuration.

        The ``auth`` block is optional because gateway deployments may provide
        authentication through their environment.
        """
        if "auth" not in self._cluster_config:
            return None

        auth_kwargs = self._cluster_config.pop("auth")
        dask.config.set(gateway__auth__kwargs=auth_kwargs)
        auth_type = auth_kwargs.pop("type", None)
        return get_auth(auth_type)

    def _connect_gateway_cluster(
        self,
        *,
        gateway: Any,
        gateway_url: str | None,
        previous_cluster_name: str,
        running_status: Any,
        connect_timeout: int,
    ) -> Any:
        """Connect to a named running gateway cluster or raise a typed error."""
        available_clusters = [cluster.name for cluster in gateway.list_clusters() if cluster.status == running_status]
        if previous_cluster_name not in available_clusters:
            raise DaskClusterNotFound(
                f"Previous cluster not found on the gateway : {previous_cluster_name}, "
                f"available : {available_clusters}",
            )

        logger.info(f"Reusing previous cluster {previous_cluster_name}")
        logger.debug(f"Previous cluster status page : {gateway_url}/clusters/{previous_cluster_name}/status")
        try:
            return functions_utils.run_with_timeout(
                gateway.connect,
                timeout=connect_timeout,
                cluster_name=previous_cluster_name,
                **self._cluster_config,
            )
        except TimeOutError as exc:
            raise DaskClusterTimeout(
                f"Connecting to Dask Gateway cluster {previous_cluster_name} "
                f"timed out after {connect_timeout} seconds.",
            ) from exc

    def _create_gateway_cluster(self, *, gateway: Any, connect_timeout: int) -> Any:
        """Create a new gateway cluster with timeout-aware error translation."""
        logger.info(f"Creating new cluster with config {self._cluster_config}")
        try:
            return functions_utils.run_with_timeout(
                gateway.new_cluster,
                **self._cluster_config,
                timeout=connect_timeout,
            )
        except TimeOutError as exc:
            raise DaskClusterTimeout(f"Creating a new cluster timed out after {connect_timeout} seconds.") from exc

    def _scale_gateway_cluster(
        self,
        cluster: distributed.SpecCluster,
        n_workers: int | dict[str, Any],
    ) -> None:
        """
        Scale a cluster

        Parameters
        ----------
        cluster: cluster to scale
        n_workers ; int or dict["minimum" : ..., "maximum":...[,"active" : ...]]

        Returns
        -------

        """
        if isinstance(n_workers, int):
            cluster.scale(n_workers)
            self._minimum_workers = n_workers
        elif isinstance(n_workers, dict):
            cluster.adapt(
                minimum=n_workers["minimum"],
                maximum=n_workers["maximum"],
                active=n_workers.get("active", True),
            )
            self._minimum_workers = n_workers["minimum"]

    def _export_memory_sampler_csv(self) -> None:
        if self._memory_sampler is None or self._memory_sampler_file is None:
            return
        memory_df = self._memory_sampler.to_pandas()
        columns = list(memory_df.columns)

        if len(columns) <= 1:
            for column in columns:
                memory_df[f"{column}_mib"] = (memory_df[column] / (1024**2)).round(6)
            memory_df.to_csv(self._memory_sampler_file, index_label="timestamp")
            return

        for column in columns:
            column_df = memory_df[[column]].dropna(subset=[column]).copy()
            column_df[f"{column}_mib"] = (column_df[column] / (1024**2)).round(6)
            column_df.to_csv(self._get_memory_sampler_output_path(column), index_label="timestamp")

    def _get_memory_sampler_output_path(self, column: str) -> Path:
        if self._memory_sampler_file is None:
            raise ValueError("Memory sampler file is not configured")

        return self._memory_sampler_file.with_name(
            f"{self._memory_sampler_file.stem}_{column}{self._memory_sampler_file.suffix}",
        )

    def _start_memory_sampler_contexts(self) -> list[Any]:
        if self._memory_sampler is None:
            return []

        sampler_contexts: list[Any] = []
        base_config = dict(self._memory_sampler_config)
        measures = base_config.pop("measures", None)

        if measures is None:
            label = "dask_context"
            if "measure" in base_config:
                measure = base_config["measure"]
                label = f"dask_context_{measure}"
            context = self._memory_sampler.sample(label, client=self._client, **base_config)
            context.__enter__()
            sampler_contexts.append(context)
            return sampler_contexts

        for measure in measures:
            measure_config = dict(base_config)
            measure_config["measure"] = measure
            context = self._memory_sampler.sample(f"dask_context_{measure}", client=self._client, **measure_config)
            context.__enter__()
            sampler_contexts.append(context)

        return sampler_contexts
