from typing import Any, Optional

from eopf import EOContainer
from eopf.computing import EOProcessingUnit
from eopf.computing.abstract import ADF
from eopf.logging import EOLogging
from eopf.product import EOProduct

logger = EOLogging().get_logger()


class QC_Relative_orbit(EOProcessingUnit):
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
            if "parameters" in kwargs:
                parameters = kwargs["parameters"]

            val_relative_orbit = int(inputs["in"].attrs["properties"]["eopf:product"]["relative_orbit_number"])
            val_relative_orbit_min = int(parameters["v_min"])
            val_relative_orbit_max = int(parameters["v_max"])
            if val_relative_orbit > val_relative_orbit_min and val_relative_orbit < val_relative_orbit_max:
                ret = True
        except Exception as e:
            logger.warning(f"An error is occured while trying to check the relative orbit number : {e}")

        output = EOProduct(QC_Relative_orbit.__name__)
        output.attrs[QC_Relative_orbit.__name__] = {"status": ret}

        return {"out": output}
