"""
This module provides type definition, interface and documentation about common arguments


match_criteria: :obj:`sentineltoolkit.typedefs.PathMatchingCriteria`
    - ``"last_creation_date"`` the product creation date (last part of filename)
      is used to define the most recent data
    - ``"last_modified_time"`` the file/directory modified time (in sense of file system mtime)
      is used to define the most recent data

path_or_pattern: :obj:`sentineltoolkit.typedefs.PathOrPattern`
    example of path:
        - ``"s3://s2-input/Auxiliary/MSI/S2A_ADF_REOB2_xxxxxxx.json"``
        - ``"s3://s3-input/Auxiliary/OL1/S3A_ADF_OLINS_xxxxxxx.zarr"``
        - ``"/home/username/data/S3A_ADF_OLINS_xxxxxxx.zarr"``
        - ``"/d/data/S3A_ADF_OLINS_xxxxxxx.zarr"``
        - ``"D:\\data\\S3A_ADF_OLINS_xxxxxxx.zarr"`` <-- WARNING, don't forget to escape backslash
    example of patterns:
        - ``"s3://s2-input/Auxiliary/MSI/S2A_ADF_REOB2_*.json"``
"""

__all__ = ["Credentials", "PathMatchingCriteria", "PathOrPattern"]

from typing import Any, Literal, TypeAlias

PathMatchingCriteria: TypeAlias = Literal["last_creation_date", "last_modified_time"]  # can be extended


PathOrPattern: TypeAlias = Any  # Need to support at least str, Path, cpm Adf, cpm AnyPath. Data can be zipped or not!


class Credentials:
    """
    Class storing credential information
    """

    """List of targets available for :meth:`to_kwargs`. Each derived class must define this list."""
    available_targets: list[Any] = []

    def to_kwargs(self, *, url: str | None = None, target: Any = None, **kwargs: Any) -> dict[str, Any]:
        raise NotImplementedError

    @classmethod
    def from_env(cls) -> "Credentials":
        """
        Tries to generate credential instance from environment variables
        """
        raise NotImplementedError

    @classmethod
    def from_kwargs(cls, **kwargs: Any) -> "Credentials":
        """
        Tries to generate credential instance from given kwargs
        """
        raise NotImplementedError
