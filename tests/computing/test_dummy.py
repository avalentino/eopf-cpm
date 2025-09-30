#
# Copyright (C) 2025 ESA
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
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
