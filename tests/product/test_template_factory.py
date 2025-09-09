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
import pytest

from eopf.product.template_factory import EOPFTemplateFactory


@pytest.mark.unit
def test_template_factory():
    template = EOPFTemplateFactory().get_template(product_type="S02MSIL1C")
    assert template is not None
    produ = EOPFTemplateFactory().create_from_tempate(template)
    assert produ is not None
