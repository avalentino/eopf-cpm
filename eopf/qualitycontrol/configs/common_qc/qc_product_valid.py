from typing import Any, Dict

from eopf.computing import EOProcessingUnit
from eopf.product import EOProduct


class QC_Product_Valid(EOProcessingUnit):
    def run(self, inputs: Dict[str, EOProduct], parameters: Dict[str, Any]) -> EOProduct:
        eoproduct = inputs["input"]

        ret = False

        if eoproduct.is_valid():
            ret = True

        output = EOProduct(QC_Product_Valid.__name__)
        output.attrs[QC_Product_Valid.__name__] = {"status": ret}

        return output
