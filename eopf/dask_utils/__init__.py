#
# Copyright 2026 CS - SOPRA STERIA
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
"""
dask_utils module

Handles all interactions with dask
"""

# PEP 328 explicit relative imports are intentional here for package re-exports.
from .dask_cluster_type import ClusterType
from .dask_helpers import (
    clear_computation_interrupt,
    computation_interrupted,
    get_computation_interrupt_event,
    signal_computation_interrupt,
)

__all__ = [
    "ClusterType",
    "clear_computation_interrupt",
    "computation_interrupted",
    "get_computation_interrupt_event",
    "signal_computation_interrupt",
]
