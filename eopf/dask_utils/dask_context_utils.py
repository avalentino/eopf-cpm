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
dask_context_utils.py

Utility functions for dask context creation

"""

import logging
from collections.abc import Callable
from functools import wraps
from typing import Any

from eopf.config.config import EOConfiguration
from eopf.dask_utils.dask_cluster_type import ClusterType
from eopf.dask_utils.dask_context_manager import DaskContext

EOConfiguration().register_requested_parameter(
    "dask_context__cluster_type",
    param_is_optional=True,
    description="Dask cluster type to use in init_from_eo_configuration",
)

EOConfiguration().register_requested_parameter(
    "dask_context__performance_report_file",
    param_is_optional=True,
    description="Dask performance file to use in init_from_eo_configuration",
)
EOConfiguration().register_requested_parameter(
    "dask_context__task_stream_file",
    param_is_optional=True,
    description="Dask task stream HTML file to use in init_from_eo_configuration",
)
EOConfiguration().register_requested_parameter(
    "dask_context__memory_sampler_file",
    param_is_optional=True,
    description="Dask memory sampler CSV file to use in init_from_eo_configuration",
)
EOConfiguration().register_requested_parameter(
    "dask_context__forward_worker_logger",
    param_is_optional=True,
    description="Logger name to forward from distributed workers in init_from_eo_configuration",
)
EOConfiguration().register_requested_parameter(
    "dask_context__forward_worker_logger_level",
    param_is_optional=True,
    description="Logging level used when forwarding distributed worker logs in init_from_eo_configuration",
)
EOConfiguration().register_requested_parameter(
    "dask_context__wait_for_workers",
    param_is_optional=True,
    description="Whether DaskContext waits for workers after client creation",
)
EOConfiguration().register_requested_parameter(
    "dask_context__wait_timeout",
    param_is_optional=True,
    description="Timeout in seconds when waiting for Dask workers",
)
EOConfiguration().register_requested_parameter(
    "dask_context__wait_raises",
    param_is_optional=True,
    description="Whether DaskContext raises when waiting for workers times out",
)
EOConfiguration().register_requested_parameter(
    "dask_context__connect_timeout",
    param_is_optional=True,
    description="Timeout in seconds when creating or connecting to a Dask Gateway cluster",
)
EOConfiguration().register_requested_parameter(
    "dask_context__auto_gc",
    param_is_optional=True,
    description="Whether DaskContext registers the worker auto-garbage-collection plugin",
)

_NESTED_CONFIG_PREFIXES = {
    "dask_context__cluster_config__": "cluster_config",
    "dask_context__cluster_config__auth__": "auth_config",
    "dask_context__client_config__": "client_config",
    "dask_context__memory_sampler_config__": "memory_sampler_config",
}

_DIRECT_CONFIG_FIELDS = {
    "dask_context__performance_report_file": "performance_report_file",
    "dask_context__task_stream_file": "task_stream_file",
    "dask_context__memory_sampler_file": "memory_sampler_file",
    "dask_context__forward_worker_logger": "forward_worker_logger",
    "dask_context__wait_for_workers": "wait_for_workers",
    "dask_context__wait_raises": "wait_raises",
    "dask_context__auto_gc": "auto_gc",
}

_DIRECT_CONFIG_CONVERTERS = {
    "dask_context__forward_worker_logger_level": (
        "forward_worker_logger_level",
        int,
    ),
    "dask_context__wait_timeout": ("wait_timeout", int),
    "dask_context__connect_timeout": ("connect_timeout", int),
}


def init_from_eo_configuration() -> DaskContext:
    """
    Init a Dask Context using EOConfiguration parameters

    Returns
    -------
    A dask context, default to local cluster if no configuration is provided

    """
    conf = EOConfiguration()
    # init defaults
    config_values: dict[str, Any] = {
        "cluster_config": {},
        "auth_config": {},
        "client_config": {},
        "performance_report_file": None,
        "task_stream_file": None,
        "memory_sampler_file": None,
        "memory_sampler_config": {},
        "forward_worker_logger": None,
        "forward_worker_logger_level": logging.NOTSET,
        "wait_for_workers": None,
        "wait_timeout": None,
        "wait_raises": None,
        "connect_timeout": None,
        "auto_gc": None,
    }
    cluster_type_str = conf.dask_context__cluster_type
    cluster_type = ClusterType(cluster_type_str)

    for param_name in conf.param_list_available:
        for prefix, target in _NESTED_CONFIG_PREFIXES.items():
            if param_name.startswith(prefix):
                config_values[target][param_name.removeprefix(prefix)] = getattr(conf, param_name)
                break
        else:
            if param_name in _DIRECT_CONFIG_FIELDS:
                config_values[_DIRECT_CONFIG_FIELDS[param_name]] = getattr(conf, param_name)
            elif param_name in _DIRECT_CONFIG_CONVERTERS:
                target, converter = _DIRECT_CONFIG_CONVERTERS[param_name]
                config_values[target] = converter(getattr(conf, param_name))

    if config_values["auth_config"]:
        config_values["cluster_config"]["auth"] = config_values["auth_config"]

    return DaskContext(
        cluster_type=cluster_type,
        client_config=config_values["client_config"],
        cluster_config=config_values["cluster_config"],
        performance_report_file=config_values["performance_report_file"],
        task_stream_file=config_values["task_stream_file"],
        memory_sampler_file=config_values["memory_sampler_file"],
        memory_sampler_config=config_values["memory_sampler_config"],
        wait_for_workers=config_values["wait_for_workers"],
        wait_timeout=config_values["wait_timeout"],
        wait_raises=config_values["wait_raises"],
        connect_timeout=config_values["connect_timeout"],
        forward_worker_logger=config_values["forward_worker_logger"],
        forward_worker_logger_level=config_values["forward_worker_logger_level"],
        auto_gc=config_values["auto_gc"],
    )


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
    ...            "type": "jupyterhub",
    ...            "api_token": "xxxxxxxxxxxxxx"
    ...        },
    ...        "image": "registry.eopf.copernicus.eu/cpm/eopf-cpm:feat-create-docker-image",
    ...        "worker_memory": 4,
    ...        "n_workers" : 8
    ...    },
    ...    "client_config": {
    ...        "timeout" : "320s"
    ...    }
    ... }
    ...
    >>> @remote_dask_cluster_decorator(dask_config)
    >>> def convert_to_native_python_type():
    ...     safe_store = EOSafeStore("data/olci.SEN3")
    ...     nc_store = EONetCDFStore("data/olci.nc")
    ...     convert(safe_store, nc_store)
    """
    logger = logging.getLogger("eopf.dask_utils.dask_utils")

    def wrap_outer(fn: Callable[[Any, Any], Any]) -> Any:
        @wraps(fn)
        def wrap_inner(*args: Any, **kwargs: Any) -> Any:
            with DaskContext(
                cluster_type=ClusterType.GATEWAY,
                cluster_config=config["cluster_config"],
                client_config=config["client_config"],
            ) as ctx:
                if ctx.client is not None:
                    logger.info(f"Dask dashboard address: {ctx.client.dashboard_link}")
                return fn(*args, **kwargs)

        return wrap_inner

    return wrap_outer
