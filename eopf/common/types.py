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

"""
types.py

utilities to handle type issues

Numpy etc


"""

from __future__ import annotations

from typing import Literal, Union, Mapping, Any, TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    try:
        from zarr import Array as ZarrArray
        from zarr import Group as ZarrGroup
    except ImportError:
        ZarrArray = np.ndarray  # type: ignore[misc, assignment, unused-ignore]
        ZarrGroup = Any  # type: ignore[misc, assignment, unused-ignore]
    try:
        # this is V3 only
        from zarr.storage import StoreLike as ZarrStoreLike
    except ImportError:
        ZarrStoreLike = Any  # type: ignore[misc, assignment, unused-ignore]

ZarrFormat = Literal[2, 3]

__all__ = [
    "ZarrStoreLike",
    "ZarrFormat",
    "ZarrArray",
    "ZarrGroup",
]
Chunk = Union[
    None,
    int,
    Literal["auto"],
    tuple[int, ...],
    Mapping[Any, int | Literal["auto"] | tuple[int, ...] | None],
]


class Singleton(type):
    """
    Singleton pattern holder to use as metaclass

    Can hold multiple singleton in the same

    """

    _instances: dict[Any, Any] = {}

    def __call__(cls, *args: Any, **kwargs: Any) -> Any:
        if cls not in cls._instances:
            cls._instances[cls] = super(Singleton, cls).__call__(*args, **kwargs)
        return cls._instances[cls]

    def clear(cls, *, gc_collect: bool = False) -> None:
        cls._instances.pop(cls, None)
        if gc_collect:
            import gc

            gc.collect()

    def is_instantiated(cls) -> bool:
        return cls in cls._instances
