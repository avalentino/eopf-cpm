import logging.config
from typing import Any

import dask.config
from distributed.config import initialize_logging

DEFAULT_FMT: str = (
    "%(asctime)s : %(levelname)s : %(module)s : %(funcName)s : %(lineno)d : "
    "(Process Details : (%(process)d, %(processName)s), "
    "Thread Details : (%(thread)d, %(threadName)s))\nLog : %(message)s"
)


def configure_dask_logging(cluster_type: Any, logging_config: dict[str, Any], default_fmt: str = DEFAULT_FMT) -> None:
    if cluster_type is not None:
        distributed_config = {"distributed": {"logging": logging_config}}
        if "version" not in logging_config:
            distributed_config["distributed"].setdefault("admin", {})["log-format"] = logging_config.pop(
                "distributed.admin.log-format",
                default_fmt,
            )
        dask.config.set({"distributed.logging": logging_config})
        initialize_logging(distributed_config)
    else:
        logging.config.dictConfig(logging_config)
