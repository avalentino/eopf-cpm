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

pytestmark = pytest.mark.dask_only
pytest.importorskip("dask")

from eopf.computing.utils import EORechunkingUnit


@pytest.mark.unit
def test_rechunk_unit(fake_quality_datatree):
    rechunk_unit = EORechunkingUnit()
    output = rechunk_unit.run(inputs={"in": fake_quality_datatree}, chunks={"dim_0": 125, "dim_1": 125})
    print(output["in"]["measurements/radiance/oa01_radiance"])
