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

"""Lightweight singleton metaclass."""

from typing import Any


class Singleton(type):
    """
    Singleton pattern holder to use as metaclass.

    Can hold multiple singleton in the same cache.
    """

    _instances: dict[Any, Any] = {}

    def __call__(cls, *args: Any, **kwargs: Any) -> Any:
        """Return the existing singleton instance or create it."""
        if cls not in cls._instances:
            cls._instances[cls] = super(Singleton, cls).__call__(*args, **kwargs)
        return cls._instances[cls]

    def clear(cls, *, gc_collect: bool = False) -> None:
        """Clear the cached singleton instance for this class."""
        cls._instances.pop(cls, None)
        if gc_collect:
            import gc

            gc.collect()

    def is_instantiated(cls) -> bool:
        """Return whether this singleton class currently has a cached instance."""
        return cls in cls._instances
