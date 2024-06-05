from typing import Any, Optional

from eopf import EOContainer
from eopf.computing import EOProcessingUnit
from eopf.computing.abstract import ADF
from eopf.logging import EOLogging
from eopf.product import EOProduct

logger = EOLogging().get_logger()


class QC_Sensing_Time(EOProcessingUnit):
    def run(
        self,
        inputs: dict[str, EOProduct | EOContainer],
        adfs: Optional[dict[str, ADF]] = None,
        **kwargs: Any,
    ) -> dict[str, EOProduct | EOContainer]:
        if isinstance(inputs["in"], EOContainer):
            raise TypeError("Only EOProduct supported on this ProcessingUnit")

        ret = False
        try:
            t_start = inputs["in"].attrs["properties"]["start_datetime"]
            t_stop = inputs["in"].attrs["properties"]["end_datetime"]

            if t_stop >= t_start:
                ret = True
        except Exception as e:
            logger.warning(f"An error is occured while trying to check the product sensing time : {e}")

        output = EOProduct(QC_Sensing_Time.__name__)
        output.attrs[QC_Sensing_Time.__name__] = {"status": ret}

        return {"out": output}
