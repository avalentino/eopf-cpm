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

from eopf.common import env_utils


@pytest.mark.unit
def test_env_context():
    with env_utils.env_context({"TRUC": "MACHIN"}) as e:
        assert "TRUC" in e.keys()


@pytest.mark.unit
def test_env_context_eopf():
    with env_utils.env_context_eopf() as e:
        assert "EOPF_ROOT" in e.keys()
