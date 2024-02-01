from typing import Any

from eopf.computing import EOProcessingUnit
from eopf.product import EOProduct


class QC_Product_Valid(EOProcessingUnit):
    def run(self, inputs: dict[str, EOProduct], **kwargs: Any) -> dict[str, EOProduct]:
        ret = False

        if inputs["in"].is_valid():
            ret = True

        output = EOProduct(QC_Product_Valid.__name__)
        output.attrs[QC_Product_Valid.__name__] = {"status": ret}

        return {"out": output}
