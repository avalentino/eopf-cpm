import contextlib
import os
from abc import ABC
from typing import Any

from eopf.computing.abstract import EOProcessingUnit, EOProcessor
from eopf.conf import conf_loader
from eopf.product.core.eo_product import EOProduct

from .conf.dask_configuration import DaskContext
from .conf.logging import configure_dask_logging
from .parser.dask_context import EODaskContextParser
from .parser.general import EOProcessParser
from .parser.io import EOIOParser, ModificationMode
from .parser.logging import EOLoggingConfParser
from .parser.workflow import EOBreakPointParser, EOTriggerWorkflowParser


class EOTrigger(ABC):
    """Abstract base class provide to implement trigger interface"""

    PARSERS = (
        EOIOParser(),
        EODaskContextParser(),
        EOBreakPointParser(),
        EOTriggerWorkflowParser(),
        EOLoggingConfParser(),
    )

    @staticmethod
    def run(
        payload: dict[str, Any],
    ) -> None:
        """Generic method that apply the algortihm of the processing unit
        from the payload and write the result product.

        Parameters
        ----------
        payload: dict[str, Any]
            dict of metadata to find and run the processing unit, create the ouput product
            and write it.
        """
        (processing_unit, io_config, dask_context, logging_config) = EOTrigger.extract_from_payload(payload)
        inputs_products = io_config["inputs"]
        mode = io_config["file_mode"]
        modif_mode = io_config["modification_mode"]
        with (dask_context, contextlib.ExitStack() as stack):
            configure_dask_logging(dask_context.cluster, logging_config)
            products: list[EOProduct] = []
            for input_product in inputs_products:
                store_params = EOTrigger.parse_store_params(input_product["parameters"])
                product = input_product["instance"].open(mode=mode, **store_params)
                stack.enter_context(product)
                products.append(product)

            if isinstance(processing_unit, EOProcessor):
                output = processing_unit.run_validating(*products)
            else:
                output = processing_unit.run(*products)
            if modif_mode == ModificationMode.NEWPRODUCT:
                output_store = io_config["output"]
                # setting the right name for the output product by updating the store url
                store = output_store["instance"]
                store.url = os.path.join(store.url, output.name)
                store_params = EOTrigger.parse_store_params(output_store["parameters"])
                stack.enter_context(
                    output.open(mode="w", storage=store, **store_params),
                )
            if modif_mode in [ModificationMode.INPLACE, ModificationMode.NEWPRODUCT]:
                output.write()

    @staticmethod
    def extract_from_payload(
        payload: dict[str, Any],
    ) -> tuple[EOProcessingUnit, dict[str, Any], DaskContext, dict[str, Any]]:
        """Retrieve all the information from the given payload

        the payload should have this keys:

            * 'workflow': describe the processing workflow to run
            * 'breakpoints': configure workflow element as breakpoint
            * 'I/O': configure Input/Ouput element
            * 'dask_context': configure dask scheduler and execution
            * 'logging': configure logging

        See :ref:`triggering-usage`

        Parameters
        ----------
        payload: dict[str, Any]

        Returns
        -------
        tuple:
            All component corresponding to the metadata
        """
        result = EOProcessParser(*EOTrigger.PARSERS).parse(payload)

        dask_context = result["dask_context"]
        io_config = result["I/O"]
        processing_unit = result["workflow"]
        logging_config = result["logging"]
        return (
            processing_unit,
            io_config,
            dask_context,
            logging_config,
        )

    @staticmethod
    def parse_store_params(store_params: dict[str, Any]) -> dict[str, Any]:
        """Retrieve store parameters depending on the used secrets_type"""

        secrets_type = store_params.pop("secrets_type", None)

        if secrets_type:
            # TODO manage mandatory keys
            if secrets_type == "config":
                conf = conf_loader()
                # TODO raise an exception if the s3_alias is not available
                s3_alias = store_params.pop("s3_alias", "")
                s3_cloud = conf.secrets[s3_alias]

                return {
                    "storage_options": {
                        "key": s3_cloud["key"],
                        "secret": s3_cloud["secret"],
                        "client_kwargs": {
                            "endpoint_url": s3_cloud["endpoint_url"],
                            "region_name": s3_cloud["region_name"],
                        },
                    },
                }

            elif secrets_type == "env_vars":

                env_vars = store_params.pop("storage_options", {})
                key = os.environ.get(env_vars["key"], "")
                secret = os.environ.get(env_vars["secret"], "")
                endpoint_url = os.environ.get(env_vars["client_kwargs"]["endpoint_url"], "")
                region_name = os.environ.get(env_vars["client_kwargs"]["region_name"], "")

                return {
                    "storage_options": {
                        "key": key,
                        "secret": secret,
                        "client_kwargs": {"endpoint_url": endpoint_url, "region_name": region_name},
                    },
                }
                # get envs

            else:  # clear mode
                return {"storage_options": store_params.pop("storage_options", {})}

        else:
            return {}
