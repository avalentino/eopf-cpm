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

from eopf.product.eo_validation import ValidationMode


@pytest.mark.unit
@pytest.mark.parametrize(
    "validation_mode, list_mode",
    [
        (ValidationMode.STAC | ValidationMode.STRUCTURE, [ValidationMode.STAC, ValidationMode.STRUCTURE]),
        (
            ValidationMode.STAC | ValidationMode.STRUCTURE | ValidationMode.MODEL,
            [ValidationMode.STAC, ValidationMode.STRUCTURE, ValidationMode.MODEL],
        ),
        (ValidationMode.FULL, [ValidationMode.STAC, ValidationMode.STRUCTURE, ValidationMode.MODEL]),
        (ValidationMode.NONE, [ValidationMode.NONE]),
    ],
)
def test_validation_mode_flags(validation_mode, list_mode):
    for p in list_mode:
        assert p in validation_mode


@pytest.mark.unit
@pytest.mark.parametrize(
    "validation_mode, list_mode",
    [
        (ValidationMode.STAC, [ValidationMode.STAC, ValidationMode.STRUCTURE]),
        (
            ValidationMode.STAC | ValidationMode.MODEL,
            [ValidationMode.STAC, ValidationMode.STRUCTURE, ValidationMode.MODEL],
        ),
    ],
)
def test_validation_mode_flags_error(validation_mode, list_mode):
    with pytest.raises(AssertionError):
        for p in list_mode:
            assert p in validation_mode
