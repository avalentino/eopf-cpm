from typing import Any, Dict

from eopf.computing import EOProcessingUnit
from eopf.logging import EOLogFactory
from eopf.product import EOProduct

logger = EOLogFactory().get_log()


class QC_Relative_orbit(EOProcessingUnit):
    def run(self, inputs: Dict[str, EOProduct], parameters: Dict[str, Any]) -> EOProduct:
        eoproduct = inputs["input"]
        ret = False

        try:
            val_relative_orbit = int(eoproduct.attrs["properties"]["eopf:product"]["relative_orbit_number"])
            val_relative_orbit_min = int(parameters["parameters"]["v_min"])
            val_relative_orbit_max = int(parameters["parameters"]["v_max"])
            if val_relative_orbit > val_relative_orbit_min and val_relative_orbit < val_relative_orbit_max:
                ret = True
        except Exception as e:
            logger.warning(f"An error is occured while trying to check the relative orbit number : {e}")

        output = EOProduct(QC_Relative_orbit.__name__)
        output.attrs[QC_Relative_orbit.__name__] = {"status": ret}

        return output
