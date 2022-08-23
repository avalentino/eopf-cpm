import logging.config
from typing import Any

import dask.config
from distributed.config import initialize_logging


def configure_dask_logging(cluster_type: Any, logging_config: dict[str, Any]) -> None:
    if cluster_type is not None:
        dask.config.set({"distributed.logging": logging_config})
        initialize_logging({"distributed": {"logging": logging_config}})
    else:
        logging.config.dictConfig(logging_config)
