import contextlib
from abc import ABC
from typing import Any

from eopf.computing.abstract import EOProcessingUnit
from eopf.logging import EOLogging
from eopf.product.eo_product import EOProduct

from ..common.constants import OpeningMode
from .dask_configuration.dask_context_manager import DaskContext
from .parser.dask_context_parser import EODaskContextParser
from .parser.general import EOProcessParser, parse_store_params
from .parser.io import EOIOParser, ModificationMode
from .parser.logging import EOLoggingConfParser
from .parser.workflow import EOBreakPointParser, EOTriggerWorkflowParser


class EOTrigger(ABC):
    """Abstract base class provide to implement trigger interface"""

    PARSERS = (
        EOIOParser,
        EODaskContextParser,
        EOBreakPointParser,
        EOTriggerWorkflowParser,
        EOLoggingConfParser,
    )

    @staticmethod
    def run(
        payload: dict[str, Any],
    ) -> None:
        """Generic method that apply the algorithm of the processing unit
        from the payload and write the result product.

        Parameters
        ----------
        payload: dict[str, Any]
            dict of metadata to find and run the processing unit, create the output product
            and write it.
        """
        logger = EOLogging().get_logger()
        logger.debug(f" >> {EOTrigger.run.__qualname__}")
        print(payload)
        (processing_unit, io_config, dask_context, logging_config) = EOTrigger.extract_from_payload(payload)
        inputs_products = io_config["inputs"]
        mode = io_config["file_mode"]
        modif_mode = io_config["modification_mode"]

        with dask_context, contextlib.ExitStack() as stack:
            if (
                dask_context is not None
                and hasattr(dask_context, "client")
                and hasattr(dask_context.client, "dashboard_link")
            ):
                logger.info(f"Dask dashboard : {dask_context.client.dashboard_link}")  # type: ignore
            products: list[EOProduct] = []
            for input_product in inputs_products:
                store_params = parse_store_params(input_product["parameters"])
                product = input_product["instance"].open(mode=mode, **store_params)
                stack.enter_context(product)
                products.append(product)

            if isinstance(processing_unit, EOProcessingUnit):
                output = processing_unit.run_validating(*products)
            else:
                output = processing_unit.run(*products)
            if modif_mode == ModificationMode.NEWPRODUCT:
                output_store = io_config["output"]
                # setting the right name for the output product by updating the store url
                store = output_store["instance"]
                store_params = parse_store_params(output_store["parameters"])
                print(output_store)
                print(io_config)
                stack.enter_context(
                    output.open(
                        mode=OpeningMode.CREATE, storage_driver=store, url=output_store["path"], **store_params
                    ),
                )
            if modif_mode in [ModificationMode.INPLACE, ModificationMode.NEWPRODUCT]:
                output.write()
                logger.info("Starting the computation on the cluster ...")

        logger.info("Computation finished and output product written! ")

    @staticmethod
    def extract_from_payload(
        payload: dict[str, Any],
    ) -> tuple[EOProcessingUnit, dict[str, Any], DaskContext, dict[str, Any]]:
        """Retrieve all the information from the given payload

        the payload should have this keys:

            * 'workflow': describe the processing workflow to run
            * 'breakpoints': configure workflow element as breakpoint
            * 'I/O': configure Input/Output element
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
