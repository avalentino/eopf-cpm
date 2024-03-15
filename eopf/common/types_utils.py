"""Contains useful types alias."""

from typing import Any, Literal, Mapping, Union

Chunk = Union[
    None,
    int,
    Literal["auto"],
    tuple[int, ...],
    tuple[tuple[int, ...], ...],
    Mapping[Any, Union[None, int, tuple[int, ...]]],
]
