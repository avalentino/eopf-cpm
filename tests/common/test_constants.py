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

from eopf import OpeningMode


@pytest.mark.unit
@pytest.mark.parametrize(
    "modestr, expectedenum",
    [
        (
            "w",
            OpeningMode.CREATE,
        ),
        (
            "w",
            OpeningMode.CREATE,
        ),
        (
            "r",
            OpeningMode.OPEN,
        ),
        (
            "r+",
            OpeningMode.UPDATE,
        ),
        (
            "a",
            OpeningMode.APPEND,
        ),
        (
            "APPEND",
            OpeningMode.APPEND,
        ),
    ],
)
def test_opening_mode_from_str(modestr, expectedenum):
    assert OpeningMode.cast(modestr) == expectedenum
