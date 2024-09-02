from typing import Any

from xarray.core.datatree import DataTree

from eopf.computing import EOProcessingUnit
from eopf.product import EOProduct


class TestDummyProcessor(EOProcessingUnit):
    __test__ = False

    def run(self, inputs: dict[str, EOProduct | DataTree], **kwargs: Any) -> dict[str, EOProduct | DataTree]:
        return inputs

    def get_mandatory_input_list(self, **kwargs: Any) -> list[str]:
        return []
