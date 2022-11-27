from typing import Dict, Any
from eopf.product import EOProduct
from eopf.computing import EOProcessingUnit
from eopf.logging import EOLogFactory

logger = EOLogFactory().get_log()

class QCAbsoluteOrbit(EOProcessingUnit):

    def run(self, inputs: Dict[str, EOProduct], parameters: Dict[str, Any]) -> EOProduct:
        eoproduct = inputs["input"]
        ret = False
        try: 
            val_absolute_orbit = int(eoproduct.attrs['absolute_orbit_number'])
            val_absolute_orbit_min = int(parameters['parameters']['v_min'])
            val_absolute_orbit_max = int(parameters['parameters']['v_max'])
            if val_absolute_orbit > val_absolute_orbit_min and val_absolute_orbit < val_absolute_orbit_max:
                ret = True
        except Exception as e:
            logger.warning(f" An error is occured while trying to check the absolut orbit number : {e}")
        
        output = EOProduct(QCAbsoluteOrbit.__name__)
        output.attrs[QCAbsoluteOrbit.__name__] = {'status' : ret}
        return output
