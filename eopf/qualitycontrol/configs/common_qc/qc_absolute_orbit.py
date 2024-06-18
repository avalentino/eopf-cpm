from typing import Any, Optional

from datatree import DataTree

from eopf import EOContainer
from eopf.computing import EOProcessingUnit
from eopf.computing.abstract import ADF
from eopf.logging import EOLogging
from eopf.product import EOProduct

logger = EOLogging().get_logger()


class QCAbsoluteOrbit(EOProcessingUnit):
    def run(
        self,
        inputs: dict[str, EOProduct | EOContainer | DataTree[Any]],
        adfs: Optional[dict[str, ADF]] = None,
        **kwargs: Any,
    ) -> dict[str, EOProduct | EOContainer | DataTree[Any]]:
        if isinstance(inputs["in"], EOContainer):
            raise TypeError("Only EOProduct supported on this ProcessingUnit")
        if isinstance(inputs["in"], DataTree):
            raise TypeError("Only EOProduct supported on this ProcessingUnit")
        ret = False
        try:
            if "parameters" in kwargs:
                parameters = kwargs["parameters"]

            val_absolute_orbit = int(inputs["in"].attrs["absolute_orbit_number"])
            val_absolute_orbit_min = int(parameters["v_min"])
            val_absolute_orbit_max = int(parameters["v_max"])
            if val_absolute_orbit_min < val_absolute_orbit < val_absolute_orbit_max:
                ret = True
        except Exception as e:
            logger.warning(f" An error is occured while trying to check the absolut orbit number : {e}")

        output = EOProduct(QCAbsoluteOrbit.__name__)
        output.attrs[QCAbsoluteOrbit.__name__] = {"status": ret}
        return {"out": output}
