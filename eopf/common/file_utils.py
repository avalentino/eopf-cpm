import json
from pathlib import Path
from typing import Any, Dict

import fsspec

from eopf.exceptions import JSONParsingError


def load_json_file(json_path: str) -> Any:
    """
    Load a json file and raise exception if not correctly read
    """
    with open(json_path) as json_file:
        try:
            json_data = json.load(json_file)
            return json_data
        except json.JSONDecodeError as e:
            raise JSONParsingError(f"Error parsing json file {json_path} : {e}")


def exists(url: Any, **storage_options: Dict[str, Any]) -> bool:
    # If the url is not an str or a Path it is most likely a memory mapper like zapp.memory
    if not isinstance(url, str) or isinstance(url, Path):
        return True
    if url.startswith("s3:") or url.startswith("zip::s3:"):
        try:
            url_stripped = url.replace("zip::", "")
            s3_filesystem = fsspec.filesystem("s3", **storage_options)
            return s3_filesystem.exists(url_stripped)
        except FileNotFoundError:
            return False
    else:
        try:
            url_stripped = url.replace("zip::", "")
            local_filesystem = fsspec.filesystem("file")
            return local_filesystem.exists(url_stripped)
        except FileNotFoundError:
            return False


def is_dir(url: Any, **storage_options: Dict[str, Any]) -> bool:
    # If the url is not an str or a Path it is most likely a memory mapper like zapp.memory
    if not isinstance(url, str) or isinstance(url, Path):
        return True
    if url.startswith("s3:") or url.startswith("zip::s3:"):
        try:
            url_stripped = url.replace("zip::", "")
            s3_filesystem = fsspec.filesystem("s3", **storage_options)
            return s3_filesystem.isdir(url_stripped)
        except FileNotFoundError:
            return False
    else:
        try:
            url_stripped = url.replace("zip::", "")
            local_filesystem = fsspec.filesystem("file")
            return local_filesystem.isdir(url_stripped)
        except FileNotFoundError:
            return False


def is_file(url: Any, **storage_options: Dict[str, Any]) -> bool:
    # If the url is not an str or a Path it is most likely a memory mapper like zapp.memory
    if not isinstance(url, str) or isinstance(url, Path):
        return True
    if url.startswith("s3:") or url.startswith("zip::s3:"):
        try:
            url_stripped = url.replace("zip::", "")
            s3_filesystem = fsspec.filesystem("s3", **storage_options)
            return s3_filesystem.isfile(url_stripped)
        except FileNotFoundError:
            return False
    else:
        try:
            url_stripped = url.replace("zip::", "")
            local_filesystem = fsspec.filesystem("file")
            return local_filesystem.isfile(url_stripped)
        except FileNotFoundError:
            return False


class AnyPath:
    """
    Wrapper of different types of path (local, remote, archives, ...)

    This class relies on fsspec to do most of the job.
    """

    def __init__(self, url: Any, fs=None, **kwargs):
        """
        Constructor, build the adequate fsspec filesystem. The keyword arguments are passed directly
        to fsspec.

        :param url: Input URL
        :param fs: Input filesystem to share (None by default)
        """
        self._path = url
        if isinstance(fs, fsspec.spec.AbstractFileSystem):
            self._fs = fs
        else:
            self._fs = fsspec.filesystem("file")

    def exists(self) -> bool:
        """
        Check if path exists

        :return: True if path exists
        """
        return self._fs.exists(self._path)

    def isfile(self) -> bool:
        """
        Check if path is an existing file

        :return: True if path is an existing file
        """
        return self._fs.isfile(self._path)

    def isdir(self) -> bool:
        """
        Check if path is an existing directory

        :return: True if path is an existing directory
        """
        return self._fs.isdir(self._path)

    def __len__(self) -> int:
        """
        Get number of paths under me (directory entries or archive content)
        """
        if self.isdir():
            return len(self._fs.ls(self._path, details=False))
        return 0

    def ls(self) -> list:
        """
        List any file under this path
        """
        if self.isdir():
            return [AnyPath(path, fs=self._fs) for path in self._fs.ls(self._path, details=False)]

        return []
