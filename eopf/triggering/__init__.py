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
"""The eopf.triggering module simplifies the integration of processing units
with the most widespread processing orchestration systems
(Spring Cloud Data Flow, Apache Airflow, Zeebee, Apache Beam ...).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

# PEP 328 explicit relative imports are intentional here for package re-exports.
if TYPE_CHECKING:
    from .parsers import TriggeringPayloadStructure, validate_triggering_payload_structure
    from .runner import EORunner

__all__ = ["EORunner", "TriggeringPayloadStructure", "validate_triggering_payload_structure"]


# PEP 562 lazy exports keep triggering imports compatible while deferring runner/parser imports.
def __getattr__(name: str) -> Any:
    if name == "EORunner":
        from .runner import EORunner  # pylint: disable=import-outside-toplevel

        globals()[name] = EORunner
        return EORunner
    if name == "TriggeringPayloadStructure":
        from .parsers import TriggeringPayloadStructure  # pylint: disable=import-outside-toplevel

        globals()[name] = TriggeringPayloadStructure
        return TriggeringPayloadStructure
    if name == "validate_triggering_payload_structure":
        from .parsers import validate_triggering_payload_structure  # pylint: disable=import-outside-toplevel

        globals()[name] = validate_triggering_payload_structure
        return validate_triggering_payload_structure
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted([*globals(), *__all__])
