import json
import os
import re
from pathlib import Path
from typing import Any, Optional, Self

import fsspec
import s3fs
import yaml
from fsspec.implementations.local import make_path_posix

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


def load_yaml_file(yaml_path: str) -> Any:
    """
    Load a json file and raise exception if not correctly read
    """
    with open(yaml_path) as yaml_file:
        yaml_data = yaml.safe_load(yaml_file)
        return yaml_data


def exists(url: Any, **storage_options: dict[str, Any]) -> bool:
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


def is_dir(url: Any, **storage_options: dict[str, Any]) -> bool:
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


def is_file(url: Any, **storage_options: dict[str, Any]) -> bool:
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

    def __init__(
        self,
        url: str,
        parent: Self | fsspec.spec.AbstractFileSystem = None,
        trim_archive_component: bool = True,
        auto_open_archives: bool = True,
        **kwargs: dict[str, Any],
    ):
        """
        Constructor, build the adequate fsspec filesystem. The keyword arguments are passed directly
        to fsspec.

        :param url: Input URL
        :param parent: Parent object to share its filesystem (None by default)
        :param trim_archive_component: Flag to skip the first component when opening archives. A lot
            of archives are just a "folder" compressed to an archive "folder.zip". When listing, the
            content of the archive, this flag allows to directly skip the first component in a path
            like "folder/some_file.txt".
        """

        path = url
        self._root = None
        self._fs = fsspec.filesystem("file")

        # remove any "zip::" prefix
        open_archive = auto_open_archives
        if path.startswith("zip::"):
            open_archive = True
            path = path[5:]

        if isinstance(parent, type(self)):
            self._fs = parent._fs
            self._root = parent._root
        elif isinstance(parent, fsspec.spec.AbstractFileSystem):
            self._fs = parent
        elif path.startswith("s3://"):
            self._fs = s3fs.S3FileSystem(**kwargs)
            # skip leading protocol
            path = path[5:]
        else:
            start_pos = 0
            if path.startswith("file://"):
                start_pos = 7
            elif path.startswith("file:"):
                start_pos = 5
            elif path.startswith("local://"):
                start_pos = 8
            elif path.startswith("local:"):
                start_pos = 6
            path = make_path_posix(path[start_pos:])

        # automatically detect compression
        if open_archive and path.endswith(".zip") and self._fs.isfile(path):
            # store root instance (the archive as a file)
            self._root = type(self)(path, parent=self._fs, auto_open_archives=False)

            # Open archive
            self._fs = fsspec.filesystem("zip", fo=self._root.open())
            path = ""
            if trim_archive_component:
                archive_content = self._fs.ls("", detail=False)
                if len(archive_content) != 1:
                    raise RuntimeError(
                        f"The archive ({url}) contains more than 1 folders at root level, "
                        "can't trim the first component",
                    )
                path = archive_content[0]

        self._path = path.rstrip(self._fs.sep) or self._fs.root_marker

    def __str__(self) -> str:
        """
        Extract full path
        """
        return self._path

    @property
    def path(self) -> str:
        """
        Get path
        """
        return self._path

    @property
    def root(self) -> Optional[Self]:
        """
        Get root instance (can be None)
        """
        return self._root

    @property
    def parent(self) -> str:
        """
        Return the parent
        """
        if self._path == self._fs.root_marker:
            return self._path

        if self._path.endswith(self.sep):
            index = len(self._path) - 2
        else:
            index = len(self._path) - 1

        while index > 0 and self._path[index] != self.sep:
            index -= 1

        return self._path[:index]

    def basename(self) -> str:
        """
        Return the path basename
        """
        if self._path == self._fs.root_marker:
            return self._path
        return self._path.split(self.sep)[-1]

    def _join(self, *args: str) -> str:
        """
        Join the given arguments using the filesystem separator. Takes care of trailing separators
        in the arguments.

        :return: Joined path
        """

        if len(args) == 0:
            raise RuntimeError("No arguments to join")
        output = args[0]
        sep = self.sep
        for item in args[1:]:
            if not output.endswith(sep):
                output += sep
            output += item
        return output

    @property
    def sep(self) -> str:
        """
        Get separator for this filesystem
        """
        return self._fs.sep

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

    def iscompressed(self) -> bool:
        """
        Check if this filesystem is compressed
        """
        return self._fs.protocol in fsspec.available_compressions()

    def __len__(self) -> int:
        """
        Get number of paths under me (directory entries or archive content)
        """
        if self.isdir():
            return len(self._fs.ls(self._path, detail=False))
        return 0

    def ls(self) -> list[Self]:
        """
        List any file under this path
        """
        if self.isdir():
            return [AnyPath(path, parent=self) for path in self._fs.ls(self._path, detail=False)]

        return []

    def __truediv__(self, other: Any) -> Self:
        """
        Join the current path with an other path
        """
        if isinstance(other, str):
            return type(self)(self._join(self._path, other), parent=self)
        return NotImplemented

    def mkdir(self, exist_ok: bool = False) -> Self:
        """
        Create the directory where I am pointing
        """
        self._fs.makedirs(self._path, exist_ok=exist_ok)
        return self

    def find(self, regex: str | None = None) -> list[Self]:
        """
        Find all files under me

        :param regex: Regular expression to filter results. This expression is joined after the current path
        :return: List of paths under me
        """
        all_files = self._fs.find(self._path)
        if isinstance(regex, str):
            path_regex = re.compile(self._join(self._path, regex))
            return [AnyPath(item, parent=self) for item in all_files if path_regex.fullmatch(item)]

        return [AnyPath(item, parent=self) for item in all_files]

    def glob(self, pattern: str) -> list[Self]:
        """
        Find all files under me with a given pattern

        :param pattern: Globbing pattern to find files
        :return: List of matching paths
        """
        return [AnyPath(item, parent=self) for item in self._fs.glob(self._join(self._path, pattern))]

    def open(self, mode: str = "rb") -> Any:
        """
        Open the given path

        :param mode: Opening mode, like 'rb', 'w', ...
        :return: file-like object, suitable for 'with' block
        """
        return self._fs.open(self._path, mode=mode)

    def cat(self) -> bytes:
        """
        Read the file content to bytes
        """
        return self._fs.cat(self._path)

    def relpath(self, reference: Self) -> str:
        """
        Return the URL of the current object relative path to a reference

        :param reference: Reference path
        :return: relative path as string
        """
        return os.path.relpath(self._path, start=reference.path)
