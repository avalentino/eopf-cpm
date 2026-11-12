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
file_utils.py

file handling utilities

"""

import json
import logging
import os
import posixpath
import re
import shutil
from collections.abc import Hashable, Mapping, MutableMapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import md5
from pathlib import Path, PurePath, PurePosixPath
from typing import (
    TYPE_CHECKING,
    Any,
    NotRequired,
    Optional,
    Self,
    TypedDict,
    cast,
)
from urllib.parse import unquote, urlparse, urlunparse

import fsspec
import s3fs
import yaml
from fsspec.core import split_protocol
from fsspec.implementations.local import make_path_posix
from fsspec.implementations.reference import ReferenceFileSystem
from fsspec.utils import get_protocol

from eopf import EOConfiguration
from eopf.common.type_utils import installed_zarr_format
from eopf.common.types import ZarrFormat, ensure_zarr_format
from eopf.exceptions import JSONParsingError

if TYPE_CHECKING:
    from obstore.store import ClientConfig, S3Config, S3Credential, S3CredentialProvider

    from eopf.common.types import ZarrStoreLike

PROTOCOL_MARK = "://"

PROTOCOL_SEP = "::"

URL_PROTOCOLS = ("s3://", "file://", "http://", "https://")

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PathModel:
    """
    Protocol-aware identity of an ``AnyPath``.

    ``url`` is the user-facing location. ``fs_path`` is the location used by the active filesystem.
    The conversion methods keep those two representations aligned without owning filesystem I/O.
    """

    url: str
    fs_path: str
    protocol: str

    def replace(
        self,
        *,
        url: str | None = None,
        fs_path: str | None = None,
        protocol: str | None = None,
    ) -> "PathModel":
        return type(self)(
            url=self.url if url is None else url,
            fs_path=self.fs_path if fs_path is None else fs_path,
            protocol=self.protocol if protocol is None else protocol,
        )

    @staticmethod
    def has_url_protocol(path: str) -> bool:
        return path.startswith((PROTOCOL_MARK, *URL_PROTOCOLS))

    @property
    def url_protocol(self) -> str | None:
        protocol, _ = split_protocol(self.url)
        return protocol

    @property
    def is_local(self) -> bool:
        """
        Return whether the active protocol targets a local filesystem.
        """
        return self.protocol in {"file", "local"}

    @staticmethod
    def normalize_protocol(protocol: Any) -> str:
        """
        Return the canonical protocol name used by ``AnyPath``.
        """
        if isinstance(protocol, (list, tuple)):
            if "local" in protocol:
                return "local"
            if "file" in protocol:
                return "file"
            return str(protocol[0])
        return str(protocol)

    @classmethod
    def protocol_from_filesystem(cls, fs: Any) -> str:
        """
        Return the canonical protocol for an fsspec filesystem.
        """
        return cls.normalize_protocol(getattr(fs, "protocol", "file"))

    def fs_path_to_url(self, path: str) -> str:
        """
        Convert a path returned by the active filesystem to a user-facing URL.
        """
        if self.has_url_protocol(path):
            return path
        if self.protocol == "s3":
            return f"s3://{self.normalize_s3_fs_path(path)}"
        if self.url_protocol in {"http", "https"}:
            return self._http_fs_path_to_url(path)
        if self.is_local:
            return self._local_fs_path_to_url(path)
        return self._join(self.url, path)

    def url_to_fs_path(self, url: str) -> str:
        """
        Convert a user-facing URL to a path accepted by the active filesystem.
        """
        if self.protocol == "s3":
            return self._strip_s3_protocol(url).strip("/")
        if self.url_protocol in {"http", "https"}:
            return url
        return url

    def normalize_s3_fs_path(self, path: str) -> str:
        """
        Normalize S3 paths returned by fsspec to canonical ``bucket/key`` form.
        """
        if self.protocol != "s3":
            return path

        child = self._strip_s3_protocol(path).strip("/")
        if not child:
            return child

        base = self.s3_base_without_glob()
        bucket = PurePosixPath(base).parts[0] if base else ""
        if not bucket or child == bucket or child.startswith(f"{bucket}/"):
            return child

        if "/" in child:
            return f"{bucket}/{child}"

        return self._join(base, child)

    def s3_base_without_glob(self) -> str:
        base = self._strip_s3_protocol(self.fs_path).strip("/")
        base_parts = PurePosixPath(base).parts
        for index, part in enumerate(base_parts):
            if self._has_glob_magic(part):
                return PurePosixPath(*base_parts[:index]).as_posix()
        return base

    @staticmethod
    def _strip_s3_protocol(path: str) -> str:
        protocol, stripped = split_protocol(path)
        if protocol == "s3":
            return stripped
        if path.startswith("s3:"):
            return path[3:]
        return path

    @staticmethod
    def _has_glob_magic(path_part: str) -> bool:
        return any(char in path_part for char in "*?[")

    @staticmethod
    def _join(*parts: str) -> str:
        parts = tuple(p for p in parts if p)
        if not parts:
            raise RuntimeError("No arguments to join")
        return str(posixpath.join(*parts))

    def _http_fs_path_to_url(self, path: str) -> str:
        protocol = self.url_protocol
        if protocol is None:
            return path
        if path.startswith(f"{protocol}://"):
            return path
        stripped_path = path.lstrip("/")
        return f"{protocol}://{stripped_path}"

    def _local_fs_path_to_url(self, path: str) -> str:
        if os.path.isabs(path):
            return path
        return self._join(self.url, path)


def resolve_storage_options_from_secrets(
    filename_or_obj: str | Path | Any,
    storage_options: Mapping[str, Any] | None,
) -> dict[str, Any] | None:
    """
    Resolve S3 credentials using SecretsManager if not explicitly provided.

    Behaviour:

    - Only applies to s3:// URLs
    - If "key" already present in storage_options, nothing is modified
    - If SecretsManager.resolve_secret_name(url) returns a secret name,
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

    from eopf.config.secrets_manager import SecretsManager

    cfg = SecretsManager()

    secret_name = cfg.resolve_secret_name(filename[len("s3://") :])
    if secret_name is None:
        return opts

    # if cfg is None:
    #     return None

    # Format and validate credentials
    opts = {} if opts is None else dict(opts)
    creds = format_s3_cloud_config(cfg.secrets(secret_name), source=f"secret '{secret_name}' for S3 path '{filename}'")

    # Merge without overriding explicit user values
    for k, v in creds.items():
        opts.setdefault(k, v)

    return opts


class AnyPath:
    """
    Wrapper for local paths, remote paths, archives, and reference filesystems.

    This class relies on fsspec to do most of the job.

    Path model
    ----------
    ``url`` is the user-facing location originally requested, including a protocol when one was
    provided. ``fs_path`` is the path passed to the active fsspec filesystem, and may omit or
    normalize protocol-specific prefixes such as an S3 bucket marker or a local ``file://`` scheme.
    For nested filesystems, such as ``zip::s3://bucket/archive.zip``, the archive filesystem is the
    active filesystem and the source object is represented by a parent ``AnyPath``. Archive protocols
    therefore form a protocol stack: operations inside the archive use archive-relative ``fs_path``
    values while ``url`` remains suitable for reporting the logical user-facing location.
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
        Build an ``AnyPath`` backed by the appropriate fsspec filesystem.

        Keyword arguments are passed to the fsspec filesystem constructor.

        :param url: Input path or URL.
        :param parent: Parent ``AnyPath`` whose filesystem should be used as the backing store.
        :param trim_archive_component: When opening archives, skip a single top-level component such
            as ``folder`` in ``folder/some_file.txt`` if the archive contains exactly one root entry.
        :param auto_open_archives: Automatically expose existing ``.zip`` files as archive filesystems.
        """

        path: str = url
        self._parent: Self | None = None

        self._fs_kwargs = dict(kwargs)
        self._fs: Any | None = None
        self._auto_open_archives = auto_open_archives
        self._trim_archive_component = trim_archive_component
        self._tmp_dir: Self | None = None

        # start by detecting protocol (default is 'local')
        prefix_size, protocol, protocol_length, protocol_list = AnyPath._resolve_protocols(path)
        self._path_model = PathModel(url=url, fs_path="", protocol=protocol)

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
    def _resolve_protocols(path: str) -> tuple[int, str, int, list[str]]:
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
                from eopf.config.secrets_manager import SecretsManager

                if (new_secret := SecretsManager().resolve_secret_name(path)) is not None:
                    credentials: dict[str, Any] = format_s3_cloud_config(
                        SecretsManager().secrets(new_secret),
                        source=f"secret '{new_secret}' for S3 path '{path}'",
                    )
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
        self._set_path_model(fs_path=self._clean_path(path))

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
        Initialize a fresh ``ReferenceFileSystem`` and return the path inside it.
        """
        fs_kwargs = dict(self._fs_kwargs)

        if self._parent is None:
            source_url = make_path_posix(path)
            path = ""
            remote_protocol = "file"
            remote_options = {}
        else:
            source_url = self._parent.fs_path

            remote_protocol = self._parent.protocol
            remote_options = self._parent.fs_kwargs
            # Keep asynchronous mode aligned with the current filesystem.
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
        Normalize path suffixes that are not meaningful to the backing filesystem.

        Removes a trailing ``/.`` and strips trailing filesystem separators while preserving the
        filesystem root marker.

        Parameters
        ----------
        path : str
            Path relative to the current filesystem.

        Returns
        -------
        str
            Normalized filesystem path.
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
        Detect archive-backed child filesystems and attach their source filesystem as parent.

        The typical case is an existing ``.zip`` file on a local or remote filesystem.
        """
        if self._fs is None:
            raise ValueError("Filesystem is not Initialized")

        # automatically detect zip filename and add a zip filesystem to it if it is not a zip fs already
        if (
            self.protocol != "zip"
            and self._auto_open_archives
            and self._path_model.fs_path.endswith(".zip")
            and self._fs.isfile(self.fs_path)
        ):
            source_fs = self._fs
            source_url = self.fs_path

            next_parent = cast(Self, type(self)(""))
            next_parent._fs = self._fs
            next_parent._set_path_model(url=self.url, fs_path=self.fs_path)
            next_parent._fs_kwargs = self._fs_kwargs
            next_parent._parent = self._parent
            self._parent = next_parent

            # Open archive
            self._fs = fsspec.filesystem("zip", fo=source_fs.open(source_url))
            path = ""
            if self._trim_archive_component:
                path = self._get_archive_component()
            self._set_path_model(fs_path=self._clean_path(path))

    def _get_archive_component(self) -> str:
        """
        Return the first component of the archive content
        """
        archive_content = self.fs.ls("", detail=False)
        if len(archive_content) != 1:
            return ""
        return archive_content[0]

    def _set_path_model(
        self,
        *,
        url: str | None = None,
        fs_path: str | None = None,
        protocol: str | None = None,
    ) -> None:
        if self._fs is not None:
            protocol = PathModel.protocol_from_filesystem(self._fs) if protocol is None else protocol
        self._path_model = self._path_model.replace(
            url=url,
            fs_path=fs_path,
            protocol=protocol,
        )

    def __str__(self) -> str:
        """
        Return the path relative to the current filesystem.
        """
        return self.fs_path

    def __repr__(self) -> str:
        if self._fs is not None:
            fs_repr = f"{type(self._fs)}: {self._fs!s}"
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
        Return the user-facing URL, including protocol when available.
        """
        return self._path_model.url

    @property
    def fs_path(self) -> str:
        """
        Return the path relative to the current filesystem.
        """
        return self._path_model.fs_path

    @property
    def parent(self) -> Self | None:
        """
        Return the parent ``AnyPath`` that provides the backing filesystem, if any.
        """
        return self._parent

    @property
    def basename(self) -> str:
        """
        Return the final path component.
        """
        if self.islocal():
            return Path(self.fs_path).name
        return posixpath.basename(self.fs_path)

    @property
    def absolute(self) -> Self:
        """
        Return a copy resolved against the current working directory for local paths.
        """
        out = self.copy()
        return out.make_absolute()

    def dirname(self) -> Self:
        """
        Return the parent directory as an ``AnyPath`` instance.
        """

        out = self.copy()
        if self.islocal():
            out._set_path_model(fs_path=os.path.dirname(self.fs_path), url=os.path.dirname(self.url))
        else:
            out._set_path_model(fs_path=posixpath.dirname(self.fs_path), url=posixpath.dirname(self.url))
        return out

    @property
    def suffix(self) -> str:
        """
        Return the final file extension.
        """
        path_obj = Path(self.fs_path) if self.islocal() else PurePosixPath(self.fs_path)
        return "" if path_obj.suffix == "." else path_obj.suffix

    @property
    def suffixes(self) -> list[str]:
        """
        Return all file extensions.
        """
        path_obj = Path(self.fs_path) if self.islocal() else PurePosixPath(self.fs_path)
        suffixes = list(path_obj.suffixes)
        if suffixes and suffixes[-1] == ".":
            return suffixes[:-1]
        return suffixes

    @property
    def protocol(self) -> str:
        """
        Return the protocol used by this path.
        """
        return self._path_model.protocol

    def copy(self) -> Self:
        """
        Return a shallow copy of this path wrapper.
        """
        out = type(self)("")
        out._path_model = self._path_model
        out._fs = self._fs
        out._fs_kwargs = dict(self._fs_kwargs)
        out._parent = self._parent
        out._tmp_dir = self._tmp_dir
        out._auto_open_archives = self._auto_open_archives
        out._trim_archive_component = self._trim_archive_component
        return out

    def make_absolute(self, reference: Optional["AnyPath"] = None) -> Self:
        """
        Resolve a local relative path against a reference path.

        If ``reference`` points to a file, its parent directory should be passed by the caller.

        Warnings
        ---------
        Non-local filesystems are returned unchanged.

        Parameters
        ----------
        reference : AnyPath, optional
            Reference directory used to resolve relative local paths.

        Returns
        -------
        AnyPath
            This path object, with ``fs_path`` made absolute for local paths.
        """
        if not self.islocal():
            return self
        path_abs = Path(self.fs_path)
        if not path_abs.is_absolute():
            if reference is None:
                path_abs = make_path_posix(path_abs)
            else:
                path_abs = Path(reference.fs_path) / path_abs

        self._set_path_model(fs_path=os.path.normpath(str(path_abs)))
        return self

    def rm(self, recursive: bool = False) -> None:
        """
        Delete the referenced file or directory.
        """
        self.fs.rm(self.fs_path, recursive=recursive)

    def copy_to(
        self,
        target: "AnyPath",
        *,
        max_workers: int | None = None,
        storage_options: Mapping[str, Any] | None = None,
        use_obstore: bool = True,
        **copy_kwargs: Any,
    ) -> None:
        """
        Copy this file or directory to another path.

        Directories are copied recursively while preserving paths relative to
        this source directory.

        For directory copies, the implementation selects the fastest available
        backend:

        * same non-local protocol on both sides (typically S3 → S3): use the
          filesystem's server-side ``copy`` to avoid downloading and
          re-uploading every chunk;
        * local → remote: use ``target.fs.put(recursive=True)`` so backends like
          :mod:`s3fs` can batch and use multipart uploads;
        * local → S3 with ``max_workers > 1``: use parallel per-file fsspec
          streaming, or :mod:`obstore` uploads when ``use_obstore`` is true;
        * remote → local: use ``self.fs.get(recursive=True)`` for the symmetric
          download fast path;
        * otherwise fall back to per-file streaming, parallelized with
          ``max_workers`` when requested.

        ``max_workers`` only applies to the per-file streaming fallback; bulk
        backend transfers manage their own concurrency.

        ``storage_options`` supplies the S3 connection options for obstore
        uploads. When omitted, the target path's options are used.
        """
        if self.isdir():
            if self._can_use_server_side_copy(target):
                logger.info(
                    "Copying directory with server-side copy using %s backend",
                    self._copy_backend_label(self.fs),
                )
                self.fs.copy(self.fs_path, target.fs_path, recursive=True)
                return
            if self.islocal() and not target.islocal():
                self._copy_local_dir_to_remote(
                    target=target,
                    max_workers=max_workers,
                    storage_options=target.fs_kwargs if storage_options is None else storage_options,
                    use_obstore=use_obstore,
                    **copy_kwargs,
                )
                return
            if not self.islocal() and target.islocal():
                logger.info(
                    "Copying directory with remote-to-local transfer using %s backend",
                    self._copy_backend_label(self.fs),
                )
                self.fs.get(self.fs_path, target.fs_path, recursive=True, **copy_kwargs)
                return
            self._copy_dir_with_streaming(
                target=target,
                max_workers=max_workers,
                storage_options=target.fs_kwargs if storage_options is None else storage_options,
                use_obstore=use_obstore,
                **copy_kwargs,
            )
            return
        logger.info(
            "Copying file with streaming (source backend: %s, target backend: %s)",
            self._copy_backend_label(self.fs),
            self._copy_backend_label(target.fs),
        )
        self._copy_file_to(target, **copy_kwargs)

    def _copy_local_dir_to_remote(
        self,
        *,
        target: "AnyPath",
        max_workers: int | None,
        storage_options: Mapping[str, Any],
        use_obstore: bool = True,
        **copy_kwargs: Any,
    ) -> None:
        """Upload a local directory using parallel S3 uploads or the filesystem's recursive put."""
        if target.protocol == "s3" and max_workers is not None and max_workers > 1:
            logger.info(
                "Copying directory with parallel per-file streaming (source backend: %s, target backend: %s)",
                self._copy_backend_label(self.fs),
                self._copy_backend_label(target.fs),
            )
            self._copy_dir_to_parallel(
                target=target,
                max_workers=max_workers,
                storage_options=storage_options,
                use_obstore=use_obstore,
                **copy_kwargs,
            )
            return
        logger.info(
            "Copying directory with local-to-remote transfer using %s backend",
            self._copy_backend_label(target.fs),
        )
        # Copy directory contents even when the destination already exists.
        # Without the trailing slash, fsspec nests the source directory inside it.
        source_path = self.fs_path.rstrip("/") + "/"
        target.fs.put(source_path, target.fs_path, recursive=True, **copy_kwargs)

    def _copy_dir_with_streaming(
        self,
        *,
        target: "AnyPath",
        max_workers: int | None,
        storage_options: Mapping[str, Any],
        use_obstore: bool = True,
        **copy_kwargs: Any,
    ) -> None:
        """Copy a directory using serial or parallel per-file streaming."""
        if max_workers is not None and max_workers > 1:
            logger.info(
                "Copying directory with parallel per-file streaming (source backend: %s, target backend: %s)",
                self._copy_backend_label(self.fs),
                self._copy_backend_label(target.fs),
            )
            self._copy_dir_to_parallel(
                target=target,
                max_workers=max_workers,
                storage_options=storage_options,
                use_obstore=use_obstore,
                **copy_kwargs,
            )
            return
        logger.info(
            "Copying directory with per-file streaming (source backend: %s, target backend: %s)",
            self._copy_backend_label(self.fs),
            self._copy_backend_label(target.fs),
        )
        for source_file in self.find(include_dirs=False):
            relative_path = source_file.relpath(self)
            source_file._copy_file_to(target / relative_path, **copy_kwargs)

    @staticmethod
    def _copy_backend_label(filesystem: Any) -> str:
        """Return a safe descriptive label for the filesystem used by a copy."""
        if isinstance(filesystem, s3fs.S3FileSystem):
            return "s3fs"
        filesystem_type = type(filesystem)
        module_name = filesystem_type.__module__.lower()
        class_name = filesystem_type.__name__
        if "obstore" in module_name or "objectstore" in class_name.lower():
            return "obstore"
        return f"fsspec ({class_name})"

    def _can_use_server_side_copy(self, target: "AnyPath") -> bool:
        """Return whether ``self.fs.copy`` can perform a same-filesystem transfer."""
        if self.islocal() or target.islocal():
            return False
        if self.protocol != target.protocol:
            return False
        if self.fs is target.fs:
            return True
        return self.fs_kwargs == target.fs_kwargs

    def _copy_dir_to_parallel(
        self,
        *,
        target: "AnyPath",
        max_workers: int,
        storage_options: Mapping[str, Any],
        use_obstore: bool = True,
        **copy_kwargs: Any,
    ) -> None:
        """
        Copy this directory with parallel per-file transfers.

        Local → S3 copies use obstore uploads when ``use_obstore`` is true,
        otherwise files are streamed through fsspec.
        """
        try:
            source_files = self.find(include_dirs=False)
            if use_obstore and self.islocal() and target.protocol == "s3":
                self._copy_local_dir_to_s3_parallel_obstore(
                    target=target,
                    source_files=source_files,
                    max_workers=max_workers,
                    storage_options=storage_options,
                    **copy_kwargs,
                )
                return

            def copy_one(source_file: AnyPath) -> None:
                relative_path = source_file.relpath(self)
                source_file._copy_file_to(target / relative_path, **copy_kwargs)

            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                list(executor.map(copy_one, source_files))
        except Exception as exc:
            raise RuntimeError(
                f"Parallel directory copy failed (source={self.fs_path}, "
                f"target={target.fs_path}, max_workers={max_workers})",
            ) from exc

    def _copy_local_dir_to_s3_parallel_obstore(
        self,
        *,
        target: "AnyPath",
        source_files: list["AnyPath"],
        max_workers: int,
        storage_options: Mapping[str, Any],
        **copy_kwargs: Any,
    ) -> None:
        """Upload a local directory to S3 with concurrent obstore uploads."""
        try:
            import obstore
            from obstore.store import S3Store

            # obstore manages multipart chunking and per-object concurrency itself.
            copy_kwargs.pop("block_size", None)
            if copy_kwargs:
                unexpected = ", ".join(sorted(copy_kwargs))
                raise TypeError(f"Unsupported obstore S3 upload option(s): {unexpected}")
            bucket, prefix = self._split_s3_target(target)

            store = S3Store(bucket, **_storage_options_to_obstore_kwargs(dict(storage_options)))
            logger.info(
                "Copying directory with parallel obstore S3 uploads (files=%d, max_workers=%d)",
                len(source_files),
                max_workers,
            )

            def upload_one(source_file: AnyPath) -> None:
                relative_path = source_file.relpath(self)
                key = posixpath.join(prefix.rstrip("/"), str(relative_path).replace(os.sep, "/"))
                obstore.put(store, key, Path(source_file.fs_path))

            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                list(executor.map(upload_one, source_files))
        except Exception as exc:
            raise RuntimeError(
                f"Parallel obstore S3 upload failed (source={self.fs_path}, "
                f"target={target.fs_path}, files={len(source_files)}, max_workers={max_workers})",
            ) from exc

    @staticmethod
    def _split_s3_target(target: "AnyPath") -> tuple[str, str]:
        """Return the bucket and key prefix of an S3 target."""
        bucket, separator, prefix = target.fs_path.partition("/")
        if not bucket:
            raise ValueError(f"Invalid S3 target path: {target.url}")
        return bucket, prefix if separator else ""

    def _copy_file_to(self, target: "AnyPath", **copy_kwargs: Any) -> None:
        """
        Copy this file to a target path.
        """
        if target.islocal():
            target.dirname().mkdir(exist_ok=True)
        with self.open("rb") as source_file, target.open("wb", **copy_kwargs) as target_file:
            shutil.copyfileobj(source_file, target_file)

    def _join(self, *parts: str) -> str:
        """
        Join non-empty path components using POSIX separators.

        Behaviour
        ---------
        fsspec paths are represented with POSIX separators, including remote filesystems.

        Parameters
        -----------
        *parts : str
            Components to join. Empty values are ignored.

        Returns
        ---------
        str
            Joined path.

        Raises
        ------
        RuntimeError
            If no non-empty components are provided.
        """

        parts = tuple(p for p in parts if p)
        if not parts:
            raise RuntimeError("No arguments to join")

        return str(posixpath.join(*parts))

    def _fs_path_to_url(self, path: str) -> str:
        """
        Convert a path returned by the current filesystem to a user-facing URL.
        """
        return self._path_model.fs_path_to_url(path)

    def _url_to_fs_path(self, url: str) -> str:
        """
        Convert a user-facing URL to a path accepted by the current filesystem.
        """
        return self._path_model.url_to_fs_path(url)

    @property
    def sep(self) -> str:
        """
        Return the separator used by the current filesystem.
        """
        return self.fs.sep

    def exists(self) -> bool:
        """
        Check whether the path exists.

        :return: True if the path exists.
        """
        return self.fs.exists(self.fs_path)

    def isfile(self) -> bool:
        """
        Check whether the path is an existing file.

        :return: True if the path is an existing file.
        """
        return self.fs.isfile(self.fs_path)

    def isdir(self) -> bool:
        """
        Check whether the path is an existing directory.

        :return: True if the path is an existing directory.
        """
        return self.fs.isdir(self.fs_path)

    def is_archive_candidate(self) -> bool:
        return self.protocol == "zip"

    def islocal(self) -> bool:
        """
        Check whether the current filesystem is local.
        """
        return self._path_model.is_local

    def __len__(self) -> int:
        """
        Return the number of direct children for directory-like paths.
        """
        if self.isdir():
            return len(self.fs.ls(self.fs_path, detail=False))
        return 0

    def ls(self) -> list[Self]:
        """
        List direct children under this path.
        """

        output: list[Self] = []
        if self.isdir():
            for path in self.fs.ls(self.fs_path, detail=False):
                item = self.copy()
                fs_path = self._path_model.normalize_s3_fs_path(path)
                item._set_path_model(fs_path=fs_path, url=self._fs_path_to_url(fs_path))
                item._detect_sub_filesystems()
                output.append(item)

        return output

    def __truediv__(self, other: Any) -> Self:
        """
        Join the current path with a child path.
        """
        if isinstance(other, str):
            out = self.copy()
            out._set_path_model(
                fs_path=self._join(self.fs_path, other),
                url=self._join(self.url, other),
            )
            return out
        return NotImplemented

    def __add__(self, other: Any) -> Self:
        """
        Append a string to the current path (e.g., add a suffix or extension)
        """
        if isinstance(other, str):
            out = self.copy()

            # Append to the last part of the path
            out._set_path_model(fs_path=self.fs_path + other, url=self.url + other)

            return out

        return NotImplemented

    def mkdir(self, exist_ok: bool = False) -> Self:
        """
        Create the directory referenced by this path.
        """
        if self.islocal():
            self.fs.makedirs(self.fs_path, exist_ok=exist_ok)
        else:
            # Create a marker file to ensure the "folder" exists
            keep_file = self / ".keep"
            keep_file.touch()
        return self

    def touch(self) -> Self:
        """
        Create the file referenced by this path if it does not exist.
        """
        if not self.exists():
            with self.fs.open(self.fs_path, mode="wb"):
                pass
        return self

    def _normalize_path(self, path: str) -> str:
        if isinstance(self.fs, fsspec.implementations.local.LocalFileSystem):
            return str(Path(path).resolve())

        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", path):
            return path.replace("\\", "/")

        return path.replace("\\", "/")

    def _find_regex_base(self) -> PurePath:
        """
        Return the filesystem path used as the base for ``find`` regex matching.
        """
        if self.islocal() and not self.is_archive_candidate():
            return Path(self.fs_path).resolve()
        return Path(self.fs_path)

    def _find_regex_patterns(self, regex: str | None) -> list[re.Pattern[str]]:
        """
        Compile the optional user regex into patterns matched against normalized filesystem paths.
        """
        if not isinstance(regex, str):
            return []

        regexes = [regex]
        if regex.startswith(".*/"):
            regexes.append(f"(?:.*/)?{regex[3:]}")
        return [self._compile_find_regex(path_regex) for path_regex in regexes]

    def _compile_find_regex(self, path_regex: str) -> re.Pattern[str]:
        """
        Compile a regex relative to the current path, with a Windows path fallback.
        """
        p = (PurePosixPath(self._find_regex_base()) / path_regex).as_posix()
        try:
            return re.compile(p)
        except re.error:
            # Windows regex path might fail to make the distinction between the OS separator and
            # regex escape sequences.
            p = (Path(self.fs_path) / path_regex).as_posix()
            return re.compile(p)

    @staticmethod
    def _matches_any_regex(path: str, path_regexes: list[re.Pattern[str]]) -> bool:
        """
        Return whether ``path`` matches the compiled regex filter, or no filter was provided.
        """
        return not path_regexes or any(path_regex.fullmatch(path) for path_regex in path_regexes)

    def _normalize_found_path(self, path: str) -> str:
        """
        Normalize a path returned by ``find`` into the active filesystem path model.
        """
        return self._path_model.normalize_s3_fs_path(self._normalize_path(path))

    def _child_from_fs_path(self, fs_path: str) -> Self:
        """
        Build a child ``AnyPath`` from a normalized filesystem path.
        """
        item = self.copy()
        item._set_path_model(fs_path=fs_path, url=self._fs_path_to_url(fs_path))
        item._detect_sub_filesystems()
        return item

    def find(self, regex: str | None = None, *, include_dirs: bool = False) -> list[Self]:
        """
        Find files under this path.

        :param regex: Regular expression to filter results. This expression is joined after the current path.
            A leading ``.*/`` is treated as zero or more child directories, so it also matches files directly
            under the current path.
        :param include_dirs: Include directories in the returned paths.
        :return: List of matching paths.
        """
        path_regexes = self._find_regex_patterns(regex)
        found_paths = (
            self._normalize_found_path(path)
            for path in self.fs.find(
                self.fs_path,
                withdirs=include_dirs,
            )
        )
        return [self._child_from_fs_path(path) for path in found_paths if self._matches_any_regex(path, path_regexes)]

    def glob(self, pattern: str) -> list[Self]:
        """
        Find files under this path with a glob pattern.

        :param pattern: Glob pattern relative to the current path.
        :return: List of matching paths.
        """
        output = []
        for path in self.fs.glob(self._join(self.fs_path, pattern)):
            item = self.copy()
            fs_path = self._path_model.normalize_s3_fs_path(path)
            item._set_path_model(fs_path=fs_path, url=self._fs_path_to_url(fs_path))
            item._detect_sub_filesystems()
            output.append(item)
        return output
        # ~ return [AnyPath(item, parent=self) for item in self.fs.glob(self._join(self._path, pattern))]

    def open(self, mode: str = "rb", **kwargs: Any) -> Any:
        """
        Open the referenced path.

        :param mode: Opening mode, such as ``"rb"`` or ``"w"``.
        :return: File-like object suitable for a context manager.
        """
        return self.fs.open(self.fs_path, mode=mode, **kwargs)

    def cat(self) -> bytes:
        """
        Read the file content as bytes.
        """
        return self.fs.cat(self.fs_path)

    def relpath(self, reference: Self) -> str:
        """
        Return this filesystem path relative to a reference path.

        When both paths are local and not archive-backed, resolve symlinks
        in both paths before computing the relative path. Other filesystem
        paths retain their existing lexical relative-path behavior.

        :param reference: Reference path.
        :return: Relative path as string.
        """
        if (
            self.islocal()
            and reference.islocal()
            and not self.is_archive_candidate()
            and not reference.is_archive_candidate()
        ):
            return os.path.relpath(Path(self.fs_path).resolve(), start=Path(reference.fs_path).resolve())
        return os.path.relpath(self.fs_path, start=reference.fs_path)

    def get(self, recursive: bool = False) -> Self:
        """
        Copy remote content to local temporary storage when needed.

        Archive-backed paths are returned as the extracted temporary directory.

        :param recursive: Recursively copy directory content.
        :return: Local path to the copied content.
        """

        if self.islocal():
            return self

        if not self.exists():
            raise FileNotFoundError(f"Can't get the file  {self.fs_path} as it doesn't exists")

        if self._tmp_dir is None:
            from eopf.common.temp_utils import EOLocalTemporaryFolder

            self._tmp_dir = cast(Self, EOLocalTemporaryFolder().get_uuid_subfolder())
            self.fs.get(self.fs_path, self._tmp_dir.fs_path, recursive=recursive)
        if not self._tmp_dir.exists():
            raise RuntimeError(f"Temporary dir : {self._tmp_dir} no longer exists. Something has messed with it")

        if self.is_archive_candidate():
            # If the file is compressed the get will uncompress it in this folder
            return self._tmp_dir
        return self._tmp_dir / self.basename

    def to_zarr_store(self, *, use_obstore: bool = True) -> "ZarrStoreLike":
        """
        Convert this path object to a Zarr store.

        Returns a store suitable for Zarr v2 and v3.
        Local paths -> LocalStore
        S3 paths -> ObjectStore when requested and available
        fsspec mappers / other remote FS -> FsspecStore
        Kerchunk references -> mapping-compatible
        """
        from eopf.common.type_utils import zarr_v3

        protocol = self.protocol
        is_local = self.islocal() or isinstance(
            self.fs,
            fsspec.implementations.local.LocalFileSystem,
        )

        if is_local:
            if not zarr_v3():
                from zarr.storage import FSStore  # type: ignore[attr-defined,unused-ignore]

                return FSStore(self.fs_path)
            else:
                from zarr.storage import LocalStore  # type: ignore[attr-defined,unused-ignore]

                return LocalStore(self.fs_path)

        fs_kwargs = dict(self._fs_kwargs)

        if protocol == "s3" and zarr_v3() and use_obstore:
            from obstore.store import S3Store
            from zarr.storage import ObjectStore  # type: ignore[attr-defined,unused-ignore]

            return ObjectStore(
                S3Store.from_url(
                    self.url,
                    **_storage_options_to_obstore_kwargs(fs_kwargs),
                ),
            )

        if protocol in {"s3", "http", "https"}:
            if not zarr_v3():
                from zarr.storage import FSStore  # type: ignore[attr-defined,unused-ignore]

                return FSStore(self.url, **fs_kwargs)

            from zarr.storage import FsspecStore  # type: ignore[attr-defined,unused-ignore]

            return FsspecStore.from_url(self.url, storage_options=fs_kwargs)

        new_fs = fsspec.filesystem(protocol, **fs_kwargs)

        if not zarr_v3():
            from zarr.storage import FSStore  # type: ignore[attr-defined,unused-ignore]

            return FSStore(self.fs_path, fs=new_fs)

        from zarr.storage import FsspecStore  # type: ignore[attr-defined,unused-ignore]

        return FsspecStore(path=self.fs_path, fs=new_fs)

    def get_url_and_params(self) -> tuple[str, dict[str, Any]]:
        """
        Return an xarray-compatible URL and keyword arguments.

        Filesystem options are returned under ``storage_options``.
        """
        kwargs: dict[str, Any] = {}

        if len(self._fs_kwargs) > 0:
            kwargs["storage_options"] = dict(self._fs_kwargs)

        return self.url, kwargs

    @classmethod
    def cast(cls, url: Any, **kwargs: Any) -> Self:
        """
        Convert a supported path-like object to ``AnyPath``.

        :param url: Input path as a string, pathlib.PurePath, or AnyPath
        :param kwargs: Keyword arguments are passed to AnyPath constructor when url is a string,
            pathlib.PurePath is treated as local.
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
            self.url,
            self.fs_path,
            tuple(self.protocol_list()),
        )

    def __eq__(self, other: object) -> bool:
        """
        Return whether another object represents the same logical path.
        """

        try:
            obj = self.cast(other)
        except Exception:
            return False
        return self._identity_tuple() == obj._identity_tuple()

    def __hash__(self) -> int:
        """
        Return a hash based on the logical path identity.
        """
        return hash(self._identity_tuple())

    def __lt__(self, other: Any) -> bool:
        """
        Compare paths for deterministic sorting.
        """
        obj = self.cast(other)
        if not self._fs == obj._fs:
            # Comparing filesystems using fsid would be better, but some implementations don't
            # implemented this property (ex. ZipFileSystem). Alternative could be to compare the hash.
            return self.protocol < obj.protocol
        return self.fs_path < obj.fs_path

    def info(self) -> dict[str, Any]:
        """
        Return filesystem metadata for an existing path.
        """

        return self.fs.info(self.fs_path)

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
                f"Can only count number of files in a directory-like structure. {self.absolute} is a file.",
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


def _is_remote_uri(path: str) -> bool:
    parsed = urlparse(path)
    return bool(parsed.scheme and parsed.scheme != "file")


def make_absolute_path(path: Path | str, reference: Path | None = None) -> Path:
    """Resolve a path against an optional reference path.

    Avoid converting remote URIs (e.g. s3://...) through pathlib which would
    collapse the '//' and break the scheme.
    """
    # Keep remote URIs as-is
    if isinstance(path, str) and _is_remote_uri(path):
        return path  # type: ignore[return-value]

    path = Path(path)
    if path.is_absolute():
        return path

    if reference is None:
        return (Path.cwd() / path).absolute()

    base = reference if reference.is_dir() else reference.parent
    return (base / path).absolute()


def load_json_file(json_path: str | AnyPath | Path) -> Any:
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


def replace_text_in_json(json_obj: list[Any] | dict[Any, Any], text: str, replacement: str) -> Any:
    """Replace text in a JSON-compatible object and return the decoded result."""
    obj_str = json.dumps(json_obj).replace(text, replacement)
    return json.loads(obj_str)


def compute_json_size(adict: MutableMapping[Hashable, Any]) -> int:
    """
    Compute the byte size of a mapping serialized as JSON.

    Parameters
    ----------
    adict : MutableMapping
        Mapping to serialize.

    Returns
    -------
    int
        Number of bytes in the UTF-8 encoded JSON representation.
    """

    json_bytes = json.dumps(adict).encode("utf-8")

    # Get the size in octets
    size_in_octets = len(json_bytes)

    return size_in_octets


def load_yaml_file(yaml_path: str | AnyPath | Path) -> Any:
    """
    Load a YAML file.
    """
    yaml_path = Path(yaml_path) if isinstance(yaml_path, str) else yaml_path
    with yaml_path.open() as yaml_file:
        yaml_data = yaml.safe_load(yaml_file)
        return yaml_data


def file_md5(file_path: AnyPath | str) -> str:
    """
    Compute the MD5 hash of a file.

    Parameters
    ----------
    file_path : AnyPath | str
        File to hash.

    Returns
    -------
    str
        Hexadecimal MD5 digest.
    """
    path = AnyPath.cast(file_path)
    md5_hash = md5(usedforsecurity=False)
    with path.open("rb") as f:
        # chunk of 64KB to allow large file computation
        for byte_block in iter(lambda: f.read(65536), b""):
            md5_hash.update(byte_block)

    return md5_hash.hexdigest()


def format_s3_cloud_config(s3_cloud: dict[str, Any], source: str | None = None) -> dict[str, Any]:
    """
    Validate S3 filesystem configuration.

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

    source :
        Optional secret name or S3 path context included in validation errors.

    Returns
    -------
    dict[str, Any]
        Formatted S3 cloud configuration.
    """
    retval = s3_cloud.copy()

    required_top_level = ["key", "secret"]
    required_client_kwargs = ["endpoint_url", "region_name"]

    missing = []
    for key in required_top_level:
        if key not in s3_cloud:
            missing.append(f"s3_cloud.{key}")

    client_kwargs = s3_cloud.get("client_kwargs")
    if client_kwargs is not None:
        for key in required_client_kwargs:
            if key not in client_kwargs:
                missing.append(f"s3_cloud.client_kwargs.{key}")
    else:
        missing.extend(f"s3_cloud.client_kwargs.{key}" for key in required_client_kwargs)

    if missing:
        context = f" for {source}" if source else ""
        logger.warning(
            "Missing S3 configuration parameter(s)%s: %s. Falling back to filesystem or environment defaults.",
            context,
            ", ".join(missing),
        )
    return retval


def storage_options_to_obstore_config(
    storage_options: dict[str, Any],
) -> "S3Config":
    """
    Convert fsspec S3 storage options to an obstore S3 configuration.

    Parameters
    ----------
    storage_options : dict[str, Any]
        fsspec-style S3 options. Explicit credentials take precedence over
        credentials in ``client_kwargs``, as in s3fs.

    Returns
    -------
    S3Config
        obstore-compatible S3 configuration.
    """
    client_kwargs = storage_options.get("client_kwargs") or {}
    config_kwargs = storage_options.get("config_kwargs") or {}

    config = _obstore_credentials_config(storage_options, client_kwargs)
    endpoint = storage_options.get("endpoint_url") or client_kwargs.get("endpoint_url")
    region = client_kwargs.get("region_name") or config_kwargs.get("region_name")
    if endpoint is not None:
        config["endpoint"] = endpoint
    if region is not None:
        config["region"] = region
    if storage_options.get("anon"):
        config["skip_signature"] = True
    if "requester_pays" in storage_options:
        config["request_payer"] = storage_options["requester_pays"]
    _apply_obstore_addressing_style(config, config_kwargs)
    return config


def _apply_obstore_addressing_style(config: "S3Config", config_kwargs: dict[str, Any]) -> None:
    """Translate the S3 bucket addressing mode without overriding automatic selection."""
    addressing_style = (config_kwargs.get("s3") or {}).get("addressing_style", "auto")
    if addressing_style in {"path", "virtual"}:
        config["virtual_hosted_style_request"] = addressing_style == "virtual"
    elif addressing_style != "auto":
        raise ValueError(f"Unsupported S3 addressing_style: {addressing_style}")


def _obstore_credentials_config(
    storage_options: dict[str, Any],
    client_kwargs: dict[str, Any],
) -> "S3Config":
    """Resolve explicit S3 credentials with s3fs-compatible precedence."""
    config: S3Config = {}
    key = storage_options.get("key") or client_kwargs.get("aws_access_key_id")
    secret = storage_options.get("secret") or client_kwargs.get("aws_secret_access_key")
    token = storage_options.get("token") or client_kwargs.get("aws_session_token")
    if key is not None:
        config["access_key_id"] = key
    if secret is not None:
        config["secret_access_key"] = secret
    if token is not None:
        config["session_token"] = token
    return config


class _ObstoreS3Options(TypedDict):
    config: "S3Config"
    client_options: NotRequired["ClientConfig"]
    credential_provider: NotRequired["S3CredentialProvider"]


def _storage_options_to_obstore_kwargs(storage_options: dict[str, Any]) -> _ObstoreS3Options:
    """Translate connection options shared by Zarr stores and staged uploads."""
    config = storage_options_to_obstore_config(storage_options)
    options: _ObstoreS3Options = {"config": config}
    client_options = _obstore_client_options(storage_options, config)
    if client_options:
        options["client_options"] = client_options
    profile = storage_options.get("profile")
    if profile is not None:
        _apply_obstore_profile(options, profile)

    client_kwargs = storage_options.get("client_kwargs") or {}
    use_ssl = client_kwargs.get("use_ssl", storage_options.get("use_ssl", True))
    if not use_ssl and not config.get("endpoint"):
        region = config.get("region", "us-east-1")
        config["endpoint"] = f"http://s3.{region}.amazonaws.com"
    return options


def _obstore_client_options(
    storage_options: dict[str, Any],
    config: "S3Config",
) -> "ClientConfig":
    """Translate HTTP, TLS and timeout options for the Obstore client."""
    client_kwargs = storage_options.get("client_kwargs") or {}
    config_kwargs = storage_options.get("config_kwargs") or {}
    client_options: ClientConfig = {}

    endpoint = config.get("endpoint", "")
    use_ssl = client_kwargs.get("use_ssl", storage_options.get("use_ssl", True))
    if endpoint.startswith("http://") or not use_ssl:
        client_options["allow_http"] = True
    verify = client_kwargs.get("verify")
    if verify is not None:
        client_options["allow_invalid_certificates"] = verify is False
        if isinstance(verify, (str, Path)):
            client_options["root_certificate"] = Path(verify).read_text(encoding="ascii")
    if "connect_timeout" in config_kwargs:
        client_options["connect_timeout"] = f"{config_kwargs['connect_timeout']}s"
    if "read_timeout" in config_kwargs:
        client_options["read_timeout"] = f"{config_kwargs['read_timeout']}s"
    return client_options


def _apply_obstore_profile(options: _ObstoreS3Options, profile: str) -> None:
    """Apply profile defaults without overriding explicit region or credentials."""
    from botocore.session import Session

    config = options["config"]
    session = Session(profile=profile)
    if "region" not in config:
        profile_region = session.get_config_variable("region")
        if profile_region is not None:
            config["region"] = profile_region
    if not config.get("skip_signature") and "access_key_id" not in config:

        def credential_provider() -> "S3Credential":
            from botocore.credentials import RefreshableCredentials
            from botocore.session import Session

            # Resolve lazily so the provider can also be serialized to Dask workers.
            credentials = Session(profile=profile).get_credentials()
            if credentials is None:
                raise ValueError("No AWS credentials found for the configured S3 profile")
            frozen = credentials.get_frozen_credentials()
            return {
                "access_key_id": frozen.access_key,
                "secret_access_key": frozen.secret_key,
                "token": frozen.token,
                # Botocore exposes refresh expiry only through this attribute.
                "expires_at": credentials._expiry_time if isinstance(credentials, RefreshableCredentials) else None,
            }

        options["credential_provider"] = credential_provider


def s3_zarr_to_obstore(
    filename_or_obj: str | Path | Any,
    *,
    storage_options: dict[str, Any] | None = None,
    read_only: bool = True,
    use_obstore: bool = True,
) -> str | Path | Any:
    """Convert an S3 Zarr v3 path to an Obstore-backed Zarr store."""
    if not use_obstore:
        return filename_or_obj

    if not isinstance(filename_or_obj, (str, Path)):
        return filename_or_obj

    path_str = str(filename_or_obj)
    parsed = urlparse(path_str)

    if parsed.scheme != "s3" or not path_str.endswith(".zarr"):
        return filename_or_obj

    # Local import avoids import cycles with type_utils.
    from eopf.common.type_utils import zarr_v3

    if not zarr_v3():
        return filename_or_obj

    from obstore.store import S3Store
    from zarr.storage import ObjectStore

    if storage_options is None:
        store = S3Store.from_url(path_str, config=None)
    else:
        store = S3Store.from_url(path_str, **_storage_options_to_obstore_kwargs(storage_options))
    return ObjectStore(store, read_only=read_only)


def resolve_zarr_format(zarr_format: ZarrFormat | None) -> ZarrFormat:
    """Return the configured Zarr format."""
    if zarr_format is not None:
        return zarr_format
    if EOConfiguration().has_value("zarr__format"):
        return ensure_zarr_format(int(EOConfiguration().zarr__format))
    return ensure_zarr_format(installed_zarr_format())


def s3_staging_enable() -> bool:
    """Return true if s3 staging writing mode is enable"""
    return bool(EOConfiguration().get("triggering__stage_s3_outputs", False))
