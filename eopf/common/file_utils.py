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
file_utils.py

file handling utilities

"""

import json
import os
import posixpath
import re
import warnings
from collections.abc import Hashable
from hashlib import md5
from pathlib import Path, PurePath, PurePosixPath
from typing import (
    TYPE_CHECKING,
    Any,
    Mapping,
    MutableMapping,
    Optional,
    Self,
    Tuple,
    Union,
    cast,
)
from urllib.parse import unquote, urlparse, urlunparse

import fsspec
import s3fs
import yaml
from fsspec.implementations.local import make_path_posix
from fsspec.implementations.reference import ReferenceFileSystem
from fsspec.utils import get_protocol

from eopf.exceptions import JSONParsingError, MissingConfigurationParameterError

if TYPE_CHECKING:
    from obstore.store import S3Config

    from eopf.common.types import ZarrStoreLike

PROTOCOL_MARK = "://"

PROTOCOL_SEP = "::"


def resolve_storage_options_from_eoconfiguration(
    filename_or_obj: str | Path | Any,
    storage_options: Mapping[str, Any] | None,
) -> dict[str, Any] | None:
    """
    Resolve S3 credentials using EOConfiguration if not explicitly provided.

    Behaviour:

    - Only applies to s3:// URLs
    - If "key" already present in storage_options, nothing is modified
    - If EOConfiguration.resolve_secret(url) returns a secret name,
      its credentials are merged (without overriding user-provided keys)

    Returns
    -------
    dict[str, Any]
        A new storage_options dict suitable for xarray/fsspec.
    """
    opts: dict[str, Any] | None = None if storage_options is None else dict(storage_options)

    if isinstance(filename_or_obj, Path):
        filename = str(filename_or_obj)
    elif isinstance(filename_or_obj, str):
        filename = filename_or_obj
    else:
        return opts

    if not filename.startswith("s3://"):
        return opts

    # If user explicitly passed credentials, do nothing
    if opts is not None and "key" in opts:
        return opts

    from eopf import EOConfiguration

    cfg = EOConfiguration()

    secret_name = cfg.resolve_secret(filename[len("s3://") :])
    if secret_name is None:
        return opts

    # Format and validate credentials
    opts = {}
    creds = format_s3_cloud_config(cfg.secrets(secret_name))

    # Merge without overriding explicit user values
    for k, v in creds.items():
        opts.setdefault(k, v)

    return opts


class AnyPath:
    """
    Wrapper of different types of path (local, remote, archives, ...)

    This class relies on fsspec to do most of the job.
    """

    def __init__(
        self,
        url: str,
        *,
        parent: Self | None = None,
        trim_archive_component: bool = True,
        auto_open_archives: bool = True,
        **kwargs: Any,
    ):
        """
        Constructor, build the adequate fsspec filesystem. The keyword arguments are passed directly
        to fsspec.

        :param url: Input URL
        :param parent: Parent object, we may depend on its filesystem (None by default)
        :param trim_archive_component: Flag to skip the first component when opening archives. A lot
            of archives are just a "folder" compressed to an archive "folder.zip". When listing, the
            content of the archive, this flag allows to directly skip the first component in a path
            like "folder/some_file.txt".
        """

        path: str = url
        self._fs_path: str = ""
        self._url = url
        self._parent: Self | None = None

        self._fs_kwargs = dict(kwargs)
        self._fs: Any | None = None
        self._auto_open_archives = auto_open_archives
        self._trim_archive_component = trim_archive_component
        self._tmp_dir: Self | None = None

        # start by detecting protocol (default is 'local')
        prefix_size, protocol, protocol_length, protocol_list = AnyPath._resolve_protocols(path)

        # resolve parent protocols first
        if len(protocol_list) > 1:
            self._parent = type(self)(
                path[prefix_size:],
                parent=None,
                trim_archive_component=self._trim_archive_component,
                auto_open_archives=False,
                **kwargs,
            )
        elif isinstance(parent, type(self)):
            self._parent = parent

        # clean path from protocol marks
        if protocol not in ("https", "http"):
            path = path[protocol_length:]

        # resolve current protocol
        self._init_fs_and_path(path, protocol)

        # detect if any sub filesystem has to be done, for example zips
        self._detect_sub_filesystems()

    @staticmethod
    def _resolve_protocols(path: str) -> Tuple[int, str, int, list[str]]:
        # start by detecting protocol (default is 'local')
        protocol = "local"
        prefix_size = 0
        protocol_length = 0
        protocol_list = []
        protocol_sep = path.find(PROTOCOL_MARK)
        if protocol_sep > 0:
            protocol_list = path[:protocol_sep].split(PROTOCOL_SEP)
            protocol_length = protocol_sep + len(PROTOCOL_MARK)
        if len(protocol_list) > 0:
            protocol = protocol_list[0]
            if len(protocol_list) == 1:
                prefix_size = len(protocol + PROTOCOL_MARK)
            else:
                prefix_size = len(protocol + PROTOCOL_SEP)
        elif path.startswith("file:"):
            protocol_length = 5
        elif path.startswith("local:"):
            protocol_length = 6
        elif path.startswith("s3:"):
            protocol_length = 3
            protocol = "s3"
        elif path.startswith("zip::"):
            protocol_length = 5
            protocol = "zip"
        return prefix_size, protocol, protocol_length, protocol_list

    def _init_fs_and_path(
        self,
        path: str,
        protocol: str,
    ) -> None:
        if protocol == "s3":
            if "key" not in self._fs_kwargs:
                # Try to get credentials from bindings
                from eopf import EOConfiguration

                if (new_secret := EOConfiguration().resolve_secret(path)) is not None:
                    credentials: dict[str, Any] = format_s3_cloud_config(EOConfiguration().secrets(new_secret))
                else:
                    credentials = {}
                # Merge credentials into kwargs
                self._fs_kwargs.update(credentials)
            # s3fs.S3FileSystem.clear_instance_cache()

            self._fs = s3fs.S3FileSystem(**self._fs_kwargs, skip_instance_cache=True)

        elif protocol == "reference":
            path = self._init_reference_fs(path)

        elif protocol == "zip":
            path = self._init_zip_fs(path)

        elif protocol in ("local", "file"):
            # remove redundant // or /./
            path = os.path.normpath(path)
            self._fs = fsspec.filesystem("file", **self._fs_kwargs)

        elif protocol == "https":
            self._fs = fsspec.filesystem("https", **self._fs_kwargs)

        elif protocol == "http":
            self._fs = fsspec.filesystem("http", **self._fs_kwargs)

        # remove trailing / etc
        self._fs_path = self._clean_path(path)

    def _init_zip_fs(self, path: str) -> str:
        if self._parent is None:
            source_fs = fsspec.filesystem("file", **self._fs_kwargs)
            source_url = make_path_posix(path)
        else:
            source_fs = self._parent.fs
            source_url = self._parent.fs_path
        if source_fs.isfile(source_url):
            # Open archive
            self._fs = fsspec.filesystem("zip", fo=source_fs.open(source_url), **self._fs_kwargs)
            path = ""
            if self._trim_archive_component:
                path = self._get_archive_component()
        else:
            # missing file coming from source filesystem: we expose source filesystem
            path = source_url
            self._fs = source_fs
            if self._parent is not None:
                # collapse one level
                next_parent = self._parent.parent
                self._parent = next_parent
        return path

    def _init_reference_fs(self, path: str) -> str:
        """
        Create a fresh reference filesystem
        Parameters
        ----------
        path

        Returns
        -------

        """
        fs_kwargs = dict(self._fs_kwargs)

        if self._parent is None:
            source_url = make_path_posix(path)
            path = ""
            remote_protocol = "file"
            remote_options = {}
        else:
            source_url = self._parent.fs_path

            protocol = getattr(self._parent.fs, "protocol", "file")
            if isinstance(protocol, (tuple, list)):
                remote_protocol = protocol[0]
            else:
                remote_protocol = protocol
            remote_options = self._parent.fs_kwargs
            # Have to set to the same as the curent FS build
            remote_options["asynchronous"] = fs_kwargs.get("asynchronous", False)

        fo = fs_kwargs.pop("fo", source_url)
        self._fs = ReferenceFileSystem(
            fo=fo,
            remote_protocol=remote_protocol,
            remote_options=remote_options,
            asynchronous=fs_kwargs.get("asynchronous", False),
        )
        self._fs_kwargs = {
            "fo": fo,
            "remote_protocol": remote_protocol,
            "remote_options": remote_options,
            "asynchronous": fs_kwargs.get("asynchronous", False),
        }
        return path

    def _clean_path(self, path: str) -> str:
        """
        Clean the path from any unwanted stuff
        Parameters
        ----------
        path

        Returns
        -------

        """

        # remove trailing dot
        if path.endswith("/."):
            path = path[:-1]
        # remove trailing separator
        if self._fs is not None:
            path = path.rstrip(self._fs.sep) or self._fs.root_marker
        return path

    def _detect_sub_filesystems(self) -> None:
        """
        Will detect sub filesystems and add a new parent to the current AnyPath

        typical example is a zip file found inside an other filesystem

        Parameters
        ----------
        path

        Returns
        -------

        """
        if self._fs is None:
            raise ValueError("Filesystem is not Initialized")

        # automatically detect zip filename and add a zip filesystem to it if it is not a zip fs already
        if (
            self.protocol != "zip"
            and self._auto_open_archives
            and self._fs_path.endswith(".zip")
            and self._fs.isfile(self._fs_path)
        ):
            source_fs = self._fs
            source_url = self._fs_path

            next_parent = cast(Self, type(self)(""))
            next_parent._fs_path = self._fs_path
            next_parent._fs = self._fs
            next_parent._fs_kwargs = self._fs_kwargs
            next_parent._parent = self._parent
            self._parent = next_parent

            # Open archive
            self._fs = fsspec.filesystem("zip", fo=source_fs.open(source_url))
            path = ""
            if self._trim_archive_component:
                path = self._get_archive_component()
            self._fs_path = self._clean_path(path)

    def _get_archive_component(self) -> str:
        """
        Return the first component of the archive content
        """
        archive_content = self.fs.ls("", detail=False)
        if len(archive_content) != 1:
            return ""
        return archive_content[0]

    def __str__(self) -> str:
        """
        Extract full path
        """
        return self._fs_path

    def __repr__(self) -> str:
        if self._fs is not None:
            fs_repr = f"{type(self._fs)}: {str(self._fs)}"
        else:
            fs_repr = "None: NotInitialized"
        return f"AnyPath({self.url}):(fs={fs_repr}, protocols={self.protocol_list()},fs_path={self.fs_path})"

    @property
    def fs(self) -> Any:
        if self._fs is None:
            raise ValueError("Filesystem is not Initialized")
        return self._fs

    @property
    def fs_kwargs(self) -> dict[str, Any]:
        return self._fs_kwargs

    @property
    def url(self) -> str:
        """
        Get the url of this anypath including the protocol section
        """
        return self._url

    @property
    def fs_path(self) -> str:
        """
        Get the fs path relative to the filesystem
        """
        return self._fs_path

    @property
    def parent(self) -> Self | None:
        """
        Get parent filesystem
        """
        return self._parent

    @property
    def basename(self) -> str:
        """
        Return the path basename
        """
        if self.islocal():
            return Path(self.fs_path).name
        return posixpath.basename(self.fs_path)

    @property
    def absolute(self) -> Self:
        """
        Return the path resolved using current working dir
        """
        out = self.copy()
        return out.make_absolute()

    def dirname(self) -> Self:
        """
        Returns the parent directory as a AnyPath instance
        """

        out = self.copy()
        if self.islocal():
            out._fs_path = os.path.dirname(self._fs_path)
            out._url = os.path.dirname(self._url)
        else:
            out._fs_path = posixpath.dirname(self._fs_path)
            out._url = posixpath.dirname(self._url)
        return out

    @property
    def suffix(self) -> str:
        """
        Return the path suffix (shortest  extension)
        """
        path_obj = Path(self._fs_path) if self.islocal() else PurePosixPath(self._fs_path)
        return path_obj.suffix

    @property
    def suffixes(self) -> list[str]:
        """
        Return the path suffixes (shortest  extension)
        """
        path_obj = Path(self._fs_path) if self.islocal() else PurePosixPath(self._fs_path)
        return list(path_obj.suffixes)

    def _normalized_protocol(self) -> str:
        protocol = getattr(self.fs, "protocol", "file")
        if isinstance(protocol, (list, tuple)):
            if "local" in protocol:
                return "local"
            if "file" in protocol:
                return "file"
            return str(protocol[0])
        return str(protocol)

    @property
    def protocol(self) -> str:
        """
        Return the protocol used by this path
        """
        return self._normalized_protocol()

    def copy(self) -> Self:
        """
        Return a copy of this object
        """
        out = type(self)("")
        out._url = self._url
        out._fs_path = self._fs_path
        out._fs = self._fs
        out._fs_kwargs = dict(self._fs_kwargs)
        out._parent = self._parent
        out._tmp_dir = self._tmp_dir
        out._auto_open_archives = self._auto_open_archives
        out._trim_archive_component = self._trim_archive_component
        return out

    def make_absolute(self, reference: Optional["AnyPath"] = None) -> Self:
        """
        Make the path absolute to the given reference
        If reference is file takes the dirname of it

        Warnings
        ---------
        For other filesystems than local file the behaviour can be hazardous


        Parameters
        ----------
        reference : reference folder/file to resolve relative files

        Returns
        -------
        Absolute anypath using reference if input is relative
        """
        if not self.islocal():
            return self
        path_abs = Path(self._fs_path)
        if not path_abs.is_absolute():
            if reference is None:
                path_abs = make_path_posix(path_abs)
            else:
                path_abs = Path(reference.fs_path) / path_abs

        self._fs_path = os.path.normpath(str(path_abs))
        return self

    def rm(self, recursive: bool = False) -> None:
        """
        Delete the file/folders underneath

        """
        self.fs.rm(self._fs_path, recursive=recursive)

    def _join(self, *parts: str) -> str:
        """
        Join the given arguments using the filesystem separator depending on whether the filesystem is local or remote.

        Behaviour
        ---------
        As Fsspec is uniform in path handling and always using posix like we are using posixpath module


        Parameters
        -----------
        *parts : str
            Components to join. Empty are ignored

        Returns
        ---------
        str : Joined path posix style

        Raises
        ------
        RuntimeError if no parts are provided
        """

        parts = tuple(p for p in parts if p)
        if not parts:
            raise RuntimeError("No arguments to join")

        return str(posixpath.join(*parts))

    def _normalize_s3_fs_path(self, path: str) -> str:
        """
        Normalize S3 paths returned by fsspec to the canonical ``bucket/key`` form.
        """
        base_parts = self._s3_base_parts_without_glob()
        base = PurePosixPath(*base_parts).as_posix() if base_parts else ""
        child = self.fs._strip_protocol(path).strip("/")
        if not base or child == base or child.startswith(f"{base}/"):
            return child

        child_parts = self._posix_parts(child)
        overlap = self._common_edge_overlap(base_parts, child_parts)
        return PurePosixPath(*base_parts, *child_parts[overlap:]).as_posix()

    def _s3_base_parts_without_glob(self) -> tuple[str, ...]:
        base = self.fs._strip_protocol(self._fs_path).strip("/")
        base_parts = self._posix_parts(base)
        for index, part in enumerate(base_parts):
            if self._has_glob_magic(part):
                return base_parts[:index]
        return base_parts

    @staticmethod
    def _posix_parts(path: str) -> tuple[str, ...]:
        return PurePosixPath(path).parts if path else ()

    @staticmethod
    def _has_glob_magic(path_part: str) -> bool:
        return any(char in path_part for char in "*?[")

    @staticmethod
    def _common_edge_overlap(base_parts: tuple[str, ...], child_parts: tuple[str, ...]) -> int:
        for size in range(min(len(base_parts), len(child_parts)), 0, -1):
            if base_parts[-size:] == child_parts[:size]:
                return size
        return 0

    def _normalize_child_fs_path(self, path: str) -> str:
        if self.protocol == "s3":
            return self._normalize_s3_fs_path(path)
        return path

    def _fs_path_to_url(self, path: str) -> str:
        """
        Convert a path returned by the current fsspec filesystem to a user-facing URL.
        """
        if path.startswith((PROTOCOL_MARK, "s3://", "file://", "http://", "https://")):
            return path
        if self.protocol == "s3":
            return self.fs.unstrip_protocol(self._normalize_s3_fs_path(path))
        if self.protocol in {"http", "https"}:
            return path if path.startswith(f"{self.protocol}://") else f"{self.protocol}://{path.lstrip('/')}"
        if self.islocal() and os.path.isabs(path):
            return path
        return self._join(self._url, path)

    def _url_to_fs_path(self, url: str) -> str:
        """
        Convert a user-facing URL back to a path accepted by the current fsspec filesystem.
        """
        if self.protocol == "s3":
            return self.fs._strip_protocol(url).strip("/")
        if self.protocol in {"http", "https"}:
            return url
        return url

    @property
    def sep(self) -> str:
        """
        Get separator for this filesystem
        """
        return self.fs.sep

    def exists(self) -> bool:
        """
        Check if path exists

        :return: True if path exists
        """
        return self.fs.exists(self._fs_path)

    def isfile(self) -> bool:
        """
        Check if path is an existing file

        :return: True if path is an existing file
        """
        return self.fs.isfile(self._fs_path)

    def isdir(self) -> bool:
        """
        Check if path is an existing directory

        :return: True if path is an existing directory
        """
        return self.fs.isdir(self._fs_path)

    def is_archive_candidate(self) -> bool:
        return self.protocol == "zip"

    def islocal(self) -> bool:
        """
        Check if the filesystem is local
        """
        return self.protocol in {"file", "local"}

    def __len__(self) -> int:
        """
        Get number of paths under me (directory entries or archive content)
        """
        if self.isdir():
            return len(self.fs.ls(self._fs_path, detail=False))
        return 0

    def ls(self) -> list[Self]:
        """
        List any file under this path
        """

        output: list[Self] = []
        if self.isdir():
            for path in self.fs.ls(self._fs_path, detail=False):
                item = self.copy()
                item._fs_path = self._normalize_child_fs_path(path)
                item._url = self._fs_path_to_url(item._fs_path)
                item._detect_sub_filesystems()
                output.append(item)

        return output

    def __truediv__(self, other: Any) -> Self:
        """
        Join the current path with an other path
        """
        if isinstance(other, str):
            out = self.copy()
            out._fs_path = self._join(self._fs_path, other)
            out._url = self._join(self._url, other)
            return out
        return NotImplemented

    def __add__(self, other: Any) -> Self:
        """
        Append a string to the current path (e.g., add a suffix or extension)
        """
        if isinstance(other, str):
            out = self.copy()

            # Append to the last part of the path
            out._fs_path = self._fs_path + other
            out._url = self._url + other

            return out

        return NotImplemented

    def mkdir(self, exist_ok: bool = False) -> Self:
        """
        Create the directory where I am pointing
        """
        if self.islocal():
            self.fs.makedirs(self._fs_path, exist_ok=exist_ok)
        else:
            # Create a marker file to ensure the "folder" exists
            keep_file = self / ".keep"
            keep_file.touch()
        return self

    def touch(self) -> Self:
        """
        Create the directory where I am pointing
        """
        if not self.exists():
            with self.fs.open(self._fs_path, mode="wb"):
                pass
        return self

    def _normalize_path(self, path: str) -> str:
        # Only resolve if local filesystem
        if isinstance(self.fs, fsspec.implementations.local.LocalFileSystem):
            return str(Path(path).resolve())
        else:
            # Keep as-is for zip, s3, etc.
            return path.replace("\\", "/")  # normalize slashes for cross-platform

    def find(self, regex: str | None = None) -> list[Self]:
        """
        Find all files under me

        :param regex: Regular expression to filter results. This expression is joined after the current path
        :return: List of paths under me
        """
        output = []
        all_files = self.fs.find(self._fs_path)
        all_files = [self._normalize_path(f) for f in all_files]
        path_regex = None
        if isinstance(regex, str):
            if self.islocal() and not self.is_archive_candidate():
                abs_path = Path(self._fs_path).resolve()
            else:
                abs_path = Path(self._fs_path)
            p = (PurePosixPath(abs_path) / regex).as_posix()
            try:
                path_regex = re.compile(p)
            except re.error:
                # Windows regex path might fail to make the distinction
                # between the OS separator and regex escape sequences
                p = (Path(self._fs_path) / regex).as_posix()
                path_regex = re.compile(p)

        for path in all_files:
            if path_regex and not path_regex.fullmatch(path):
                continue
            item = self.copy()
            item._fs_path = self._normalize_child_fs_path(path)
            item._url = self._fs_path_to_url(item._fs_path)
            item._detect_sub_filesystems()
            output.append(item)
            # ~ return [AnyPath(item, parent=self) for item in all_files if path_regex.fullmatch(item)]

        # ~ return [AnyPath(item, parent=self) for item in all_files]
        return output

    def glob(self, pattern: str) -> list[Self]:
        """
        Find all files under me with a given pattern

        :param pattern: Globbing pattern to find files
        :return: List of matching paths
        """
        output = []
        for path in self.fs.glob(self._join(self._fs_path, pattern)):
            item = self.copy()
            item._fs_path = self._normalize_child_fs_path(path)
            item._url = self._fs_path_to_url(item._fs_path)
            item._detect_sub_filesystems()
            output.append(item)
        return output
        # ~ return [AnyPath(item, parent=self) for item in self.fs.glob(self._join(self._path, pattern))]

    def open(self, mode: str = "rb", **kwargs: Any) -> Any:
        """
        Open the given path

        :param mode: Opening mode, like 'rb', 'w', ...
        :return: file-like object, suitable for 'with' block
        """
        return self.fs.open(self._fs_path, mode=mode, **kwargs)

    def cat(self) -> bytes:
        """
        Read the file content to bytes
        """
        return self.fs.cat(self._fs_path)

    def relpath(self, reference: Self) -> str:
        """
        Return the URL of the current object relative path to a reference

        :param reference: Reference path
        :return: relative path as string
        """
        return os.path.relpath(self._fs_path, start=reference.fs_path)

    def get(self, recursive: bool = False) -> Self:
        """
        Copy files to local storage (if needed) and return a Local AnyPath Posix path
        Will unzip files also
        :param recursive: Recursively copy directory content
        :return: Path to local files
        """

        if self.islocal():
            return self

        if not self.exists():
            raise FileNotFoundError(f"Can't get the file  {self._fs_path} as it doesn't exists")

        if self._tmp_dir is None:
            from eopf.common.temp_utils import EOLocalTemporaryFolder

            self._tmp_dir = cast(Self, EOLocalTemporaryFolder().get_uuid_subfolder())
            self.fs.get(self._fs_path, self._tmp_dir.fs_path, recursive=recursive)
        if not self._tmp_dir.exists():
            raise RuntimeError(f"Temporary dir : {self._tmp_dir} no longer exists. Something has messed with it")

        if self.is_archive_candidate():
            # If the file is compressed the get will uncompress it in this folder
            return self._tmp_dir
        return self._tmp_dir / self.basename

    def to_zarr_store(self) -> "ZarrStoreLike":
        """
        Convert this path object to a Zarr store.

        Returns a store suitable for Zarr v2 and v3.
        Local paths -> LocalStore
        fsspec mappers / remote FS -> FsspecStore
        Kerchunk references -> mapping-compatible
        """
        from eopf.common.type_utils import zarr_v3

        protocol = getattr(self.fs, "protocol", "file")
        if isinstance(protocol, (tuple, list)):
            protocol = protocol[0]

        is_local = protocol in ("file", "local") or isinstance(
            self.fs,
            fsspec.implementations.local.LocalFileSystem,
        )

        if is_local:
            if not zarr_v3():
                from zarr.storage import FSStore  # type: ignore[attr-defined,unused-ignore]

                return FSStore(self._fs_path)
            else:
                from zarr.storage import LocalStore  # type: ignore[attr-defined,unused-ignore]

                return LocalStore(self._fs_path)

        fs_kwargs = dict(self._fs_kwargs)

        if protocol in {"s3", "http", "https"}:
            if not zarr_v3():
                from zarr.storage import FSStore  # type: ignore[attr-defined,unused-ignore]

                return FSStore(self._url, **fs_kwargs)

            from zarr.storage import FsspecStore  # type: ignore[attr-defined,unused-ignore]

            return FsspecStore.from_url(self._url, storage_options=fs_kwargs)

        new_fs = fsspec.filesystem(protocol, **fs_kwargs)

        if not zarr_v3():
            from zarr.storage import FSStore  # type: ignore[attr-defined,unused-ignore]

            return FSStore(self._fs_path, fs=new_fs)

        from zarr.storage import FsspecStore  # type: ignore[attr-defined,unused-ignore]

        return FsspecStore(path=self._fs_path, fs=new_fs)

    def get_url_and_params(self) -> tuple[str, dict[str, Any]]:
        """
        get the xarray compatible open kwargs, put fs options in storage options
        Returns
        -------

        """
        kwargs: dict[str, Any] = {}

        if len(self._fs_kwargs) > 0:
            kwargs["storage_options"] = dict(self._fs_kwargs)

        return self._url, kwargs

    @classmethod
    def cast(cls, url: Any, **kwargs: Any) -> Self:
        """
        Cast method to convert any form of path to AnyPath

        :param url: Input path as a string, pathlib.PurePath, or AnyPath
        :param kwargs: Keyword arguments are passed to AnyPath constructor when url is a string,
            pathlib.PurePath is supposed to be local.
        """

        if isinstance(url, cls):
            return url
        if isinstance(url, (PurePath, Path)):
            return cls(
                str(url),
                parent=None,
                trim_archive_component=True,
                auto_open_archives=True,
                **kwargs,
            )
        if isinstance(url, str):
            return cls(
                url,
                parent=None,
                trim_archive_component=True,
                auto_open_archives=True,
                **kwargs,
            )
        raise NotImplementedError(f"AnyPath.cast not implemented for {type(url)}")

    def _identity_tuple(self) -> tuple[Any, ...]:
        return (
            self._url,
            self._fs_path,
            tuple(self.protocol_list()),
        )

    def __eq__(self, other: Any) -> bool:
        """
        Equality operator, represent the same path
        """

        try:
            obj = self.cast(other)
        except Exception:
            return False
        return self._identity_tuple() == obj._identity_tuple()

    def __hash__(self) -> int:
        """
        equality by “same logical location”
        """
        return hash(self._identity_tuple())

    def __lt__(self, other: Any) -> bool:
        """
        Comparison operator
        """
        obj = self.cast(other)
        if not self._fs == obj._fs:
            # Comparing filesystems using fsid would be better, but some implementations don't
            # implemented this property (ex. ZipFileSystem). Alternative could be to compare the hash.
            return self.protocol < obj.protocol
        return self._fs_path < obj._fs_path

    def info(self) -> dict[str, Any]:
        """
        Returns information on this file/folder (has to exist)
        """

        return self.fs.info(self._fs_path)

    def protocol_list(self) -> list[str]:
        """
        Return the list of protocols used to access this path. It will recursively fetch the protocol
        from parent filesystems.
        """
        output = [self.protocol]
        if self._parent is not None:
            output += self._parent.protocol_list()
        return output

    def get_size(self) -> float:
        if self.isfile():
            return self.info()["size"]
        return sum([Path(f.__str__()).stat().st_size for f in self.find()])

    def get_number_of_files(self) -> int:
        """Return the number of files contained in this directory-like path."""
        if self.isfile():
            raise NotADirectoryError(
                f"Can only count number of files in a directory-like structure. {self.absolute} isa file.",
            )
        return len(self.find())


def is_local_path(url: str | Path) -> bool:
    """Return whether a URL or path points to a local filesystem resource."""
    if isinstance(url, Path):
        # Path is always local by construction
        return True

    protocol = get_protocol(url)
    return protocol in ("file", None)


def local_url_to_path(url: str) -> Path:
    """Convert a local URL or plain local path string to a pathlib path."""
    if not url.startswith("file://"):
        return Path(url)

    parsed = urlparse(url)
    return Path(unquote(parsed.path))


def join_uri(base: str, child: str) -> str:
    """Join a child path segment to a local path or URI base."""
    protocol = get_protocol(base)

    if protocol is None:
        return str(Path(base) / child)

    if protocol == "file":
        parsed = urlparse(base)
        new_path = posixpath.join(parsed.path.rstrip("/"), child)
        return urlunparse(parsed._replace(path=new_path))

    return posixpath.join(base.rstrip("/"), child)


def make_absolute_path(path: Path | str, reference: Path | None = None) -> Path:
    """Resolve a path against an optional reference path."""
    path = Path(path)
    if path.is_absolute():
        return path

    if reference is None:
        return (Path.cwd() / path).absolute()

    base = reference if reference.is_dir() else reference.parent
    return (base / path).absolute()


def load_json_file(json_path: Union[str, AnyPath, Path]) -> Any:
    """
    Load a json file and raise exception if not correctly read
    """
    json_path = Path(json_path) if isinstance(json_path, str) else json_path
    with json_path.open(encoding="utf8") as json_file:
        try:
            json_data = json.load(json_file)
            return json_data
        except json.JSONDecodeError as e:
            raise JSONParsingError(f"Error parsing json file {json_path} : {e}") from e


def any_matching_file_contains_pattern(
    product_path: str | AnyPath,
    file_pattern: str,
    content_pattern: str,
) -> bool:
    """
    Return whether any matching product file contains the requested pattern.

    Files located under ``product_path`` are searched using ``file_pattern``.
    The contents of each matching file are then scanned using the regular
    expression provided in ``content_pattern``.

    Parameters
    ----------
    product_path : str | AnyPath
        Root path of the product to inspect.
    file_pattern : str
        Glob pattern used to select files relative to ``product_path``.
    content_pattern : str
        Regular expression searched within the contents of matching files.

    Returns
    -------
    bool
        ``True`` if at least one matching file contains the pattern,
        otherwise ``False``.
    """
    base = AnyPath.cast(product_path)
    regex = re.compile(content_pattern)

    for path in base.glob(file_pattern):
        with path.open("r", encoding="utf8") as f:
            for line in f:
                if regex.search(line):
                    return True

    return False


def pattern_missing_in_matching_files(
    product_path: str | AnyPath,
    file_pattern: str,
    content_pattern: str,
) -> bool:
    """
    Return whether a pattern is absent from all matching product files.

    This is the logical inverse of
    ``any_matching_file_contains_pattern``.

    Parameters
    ----------
    product_path : str | AnyPath
        Root path of the product to inspect.
    file_pattern : str
        Glob pattern used to select files relative to ``product_path``.
    content_pattern : str
        Regular expression searched within the contents of matching files.

    Returns
    -------
    bool
        ``True`` if no matching file contains the pattern,
        otherwise ``False``.
    """
    return not any_matching_file_contains_pattern(
        product_path,
        file_pattern,
        content_pattern,
    )


def replace_text_in_json(json_obj: Union[list[Any], dict[Any, Any]], text: str, replacement: str) -> Any:
    """Replace string in json object"""
    obj_str = json.dumps(json_obj).replace(text, replacement)
    return json.loads(obj_str)


def compute_json_size(adict: MutableMapping[Hashable, Any]) -> int:
    """
    Compute the octet size of an exported dict to json

    Parameters
    ----------
    adict : dict to compute size of

    Returns
    -------
    Number of Bytes of the dict in json format
    """

    json_bytes = json.dumps(adict).encode("utf-8")

    # Get the size in octets
    size_in_octets = len(json_bytes)

    return size_in_octets


def load_yaml_file(yaml_path: Union[str, AnyPath, Path]) -> Any:
    """
    Load a json file and raise exception if not correctly read
    """
    yaml_path = Path(yaml_path) if isinstance(yaml_path, str) else yaml_path
    with yaml_path.open() as yaml_file:
        yaml_data = yaml.safe_load(yaml_file)
        return yaml_data


def file_md5(file_path: AnyPath | str) -> str:
    """
    Compute MD5 hash of a file

    Parameters
    ----------
    file_path : AnyPath

    Returns
    -------
    str
    """
    path = AnyPath.cast(file_path)
    md5_hash = md5(usedforsecurity=False)
    with path.open("rb") as f:
        # chunk of 64KB to allow large file computation
        for byte_block in iter(lambda: f.read(65536), b""):
            md5_hash.update(byte_block)

    return md5_hash.hexdigest()


def format_s3_cloud_config(s3_cloud: dict[str, Any]) -> dict[str, Any]:
    """
    Validate and format the S3 cloud configuration

    Parameters
    ----------
    s3_cloud :
        Cloud configuration mapping. Expected format::

            {
                "key": "<key>",
                "secret": "<secret>",
                "client_kwargs": {
                    "endpoint_url": "<url>",
                    "region_name": "<region>",
                },
            }

        Deprecated format::

            {
                "key": "<key>",
                "secret": "<secret>",
                "endpoint_url": "<url>",
                "region_name": "<region>",
            }

    Returns
    -------
    Formatted S3 cloud configuration

    Raises
    ------
    MissingConfigurationParameterError if missing a requested param for S3 filesystem creation
    """
    retval = s3_cloud.copy()

    required_top_level = ["key", "secret"]
    required_client_kwargs = ["endpoint_url", "region_name"]

    missing = []

    for key in required_top_level:
        if key not in s3_cloud:
            missing.append(f"s3_cloud.{key}")

    client_kwargs = s3_cloud.get("client_kwargs")
    if client_kwargs is None:
        warnings.warn(
            "endpoint_url and region_name should be provided in client_kwargs",
            DeprecationWarning,
        )
        retval["client_kwargs"] = {}
        for key in required_client_kwargs:
            if key not in s3_cloud:
                missing.append(f"s3_cloud.{key}")
            else:
                retval["client_kwargs"][key] = s3_cloud[key]
                retval.pop(key)
    else:
        for key in required_client_kwargs:
            if key not in client_kwargs:
                missing.append(f"s3_cloud.client_kwargs.{key}")

    if missing:
        raise MissingConfigurationParameterError(
            "Missing required S3 configuration parameter(s): " + ", ".join(missing),
        )
    return retval


def storage_options_to_obstore_config(
    storage_options: dict[str, Any],
) -> "S3Config":
    """
    Convert an fsspec storage option to an obstore S3 config

    Parameters
    ----------
    storage_options

    Returns
    -------

    """
    client_kwargs = storage_options.get("client_kwargs", {})

    config: S3Config = {}

    if "key" in storage_options:
        config["access_key_id"] = storage_options["key"]
    if "secret" in storage_options:
        config["secret_access_key"] = storage_options["secret"]
    if "token" in storage_options:
        config["session_token"] = storage_options["token"]
    if "endpoint_url" in client_kwargs:
        config["endpoint"] = client_kwargs["endpoint_url"]
    if "region_name" in client_kwargs:
        config["region"] = client_kwargs["region_name"]
    if storage_options.get("anon"):
        config["skip_signature"] = True

    return config
