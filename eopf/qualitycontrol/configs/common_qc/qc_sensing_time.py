from typing import Any, Dict

from eopf.computing import EOProcessingUnit
from eopf.logging import EOLogFactory
from eopf.product import EOProduct

logger = EOLogFactory().get_log()


class QC_Sensing_Time(EOProcessingUnit):
    def run(self, inputs: Dict[str, EOProduct], parameters: Dict[str, Any]) -> EOProduct:
        eoproduct = inputs["input"]

        ret = False

        try:
            t_start = eoproduct.attrs["properties"]["start_datetime"]
            t_stop = eoproduct.attrs["properties"]["end_datetime"]

            if t_stop >= t_start:
                ret = True
        except Exception as e:
            logger.warning(f"An error is occured while trying to check the product sensing time : {e}")

        output = EOProduct(QC_Sensing_Time.__name__)
        output.attrs[QC_Sensing_Time.__name__] = {"status": ret}

        return output
