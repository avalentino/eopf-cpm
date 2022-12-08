from typing import Any

from eopf.computing import EOProcessingUnit
from eopf.logging import EOLogFactory
from eopf.product import EOProduct

logger = EOLogFactory().get_log()


class QCAbsoluteOrbit(EOProcessingUnit):
    def run(self, *eoproduct: EOProduct, **kwargs: Any) -> EOProduct:
        ret = False
        try:
            if "parameters" in kwargs:
                parameters = kwargs["parameters"]

            val_absolute_orbit = int(eoproduct[0].attrs["absolute_orbit_number"])
            val_absolute_orbit_min = int(parameters["v_min"])
            val_absolute_orbit_max = int(parameters["v_max"])
            if val_absolute_orbit > val_absolute_orbit_min and val_absolute_orbit < val_absolute_orbit_max:
                ret = True
        except Exception as e:
            logger.warning(f" An error is occured while trying to check the absolut orbit number : {e}")

        output = EOProduct(QCAbsoluteOrbit.__name__)
        output.attrs[QCAbsoluteOrbit.__name__] = {"status": ret}
        return output
