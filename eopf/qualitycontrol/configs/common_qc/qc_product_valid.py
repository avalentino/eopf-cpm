from typing import Any, Optional

from datatree import DataTree

from eopf import EOContainer
from eopf.computing import EOProcessingUnit
from eopf.computing.abstract import ADF
from eopf.product import EOProduct


class QC_Product_Valid(EOProcessingUnit):
    def run(
        self,
        inputs: dict[str, EOProduct | EOContainer | DataTree[Any]],
        adfs: Optional[dict[str, ADF]] = None,
        **kwargs: Any,
    ) -> dict[str, EOProduct | EOContainer | DataTree[Any]]:
        if isinstance(inputs["in"], EOContainer):
            raise TypeError("Only EOProduct supported on this ProcessingUnit")

        ret = False

        if inputs["in"].is_valid():
            ret = True

        output = EOProduct(QC_Product_Valid.__name__)
        output.attrs[QC_Product_Valid.__name__] = {"status": ret}

        return {"out": output}
