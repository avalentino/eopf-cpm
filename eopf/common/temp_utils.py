#
# Copyright (C) 2026 CS Group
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
temp_utils

Temporary files utilities

"""

import asyncio
import logging
import tempfile
import uuid
import warnings
import weakref
from tempfile import TemporaryDirectory
from typing import Any, Optional

from eopf import EOConfiguration
from eopf.common.file_utils import AnyPath, format_s3_cloud_config
from eopf.common.singleton import Singleton
from eopf.config.secrets_manager import SecretsManager

logger = logging.getLogger(__name__)

EOConfiguration().register_requested_parameter(
    "temporary__folder",
    param_is_optional=True,
    default_value=tempfile.gettempdir(),
    description="Folder create the temporary folder in",
)

EOConfiguration().register_requested_parameter(
    "temporary__folder_local",
    param_is_optional=True,
    default_value=tempfile.gettempdir(),
    description="Local folder to create the local temporary folder",
)

EOConfiguration().register_requested_parameter(
    "temporary__folder_s3_secret",
    param_is_optional=True,
    description="S3 secret to use to create temp folder",
)

EOConfiguration().register_requested_parameter(
    "temporary__folder_create_folder",
    param_is_optional=True,
    default_value=True,
    description="Create the folder if no exist if True, else raise exception",
)


class S3TemporaryDirectory:
    """Mimics tempfile.TemporaryDirectory but for S3 using fsspec, with automatic cleanup."""

    def __init__(self, directory: AnyPath, prefix: Optional[str] = None) -> None:
        """
        constructor
        Parameters
        ----------
        directory : base directory to build temp path from
        prefix : prefix for the temp folder
        """
        self._base_dir = directory
        if not self._base_dir.isdir():
            raise ValueError(f"S3 Temporary base folder {self._base_dir} doesn't point to a folder")
        folder_prefix = prefix or ""
        self._temp_dir = self._base_dir / f"{folder_prefix}{uuid.uuid4()}"
        # Create a marker file to ensure the "folder" exists on S3 filesystem
        self._keep_file = self._temp_dir / ".keep"
        self._keep_file.touch()
        # Register finalizer to ensure cleanup
        # Use of a weak ref allows to garbage collect
        self._finalizer = weakref.finalize(
            self,
            self._cleanup,
            self._temp_dir,
            warn_message=f"Implicitly cleaning up {self._temp_dir}",
        )
        # provide it to user
        self.name = self._temp_dir

    @classmethod
    def _cleanup(
        cls,
        temp_dir: AnyPath,
        warn_message: str,
    ) -> None:
        """
        Cleanup function to automatically cleanup at garbage collect

        Parameters
        ----------
        temp_dir
        warn_message

        Returns
        -------

        """
        try:
            cls._rm(temp_dir)
            warnings.warn(warn_message, ResourceWarning)
        except Exception:
            warnings.warn(f"Failed to cleanup {temp_dir}", ResourceWarning)

    @staticmethod
    def _rm(temp_dir: AnyPath) -> None:
        """
        Try to remove it
        Parameters
        ----------
        temp_dir : dir to remove

        Returns
        -------

        """
        try:
            temp_dir.rm(recursive=True)
        except RuntimeError as e:
            # In this case the async loop might have been killed
            if "shutdown" in str(e).lower():
                try:
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    loop.run_until_complete(temp_dir.fs.rm(temp_dir.fs_path, recursive=True))
                    loop.close()
                except Exception:
                    warnings.warn(f"Secondary cleanup try failed for {temp_dir}")
            else:
                raise

    def __enter__(self) -> AnyPath:
        """
        Context manager enter

        Returns
        -------
        self.name
        """
        return self.name  # Return S3 path of the temp directory

    def __exit__(self, exc_type: Any, exc_value: Any, traceback: Any) -> None:
        """
        Context manager exit
        Parameters
        ----------
        exc_type
        exc_value
        traceback

        Returns
        -------

        """
        self.cleanup()

    def cleanup(self) -> None:
        """
        Manually trigger cleanup and unregister the finalizer.
        Returns
        -------

        """
        if self._finalizer.detach() or self._temp_dir.exists():
            self._rm(self._temp_dir)


class EOTemporaryFolder(metaclass=Singleton):
    """
    This singleton will retain a temporary folder during all the execution if not cleared

    """

    def __init__(self, prefix: str = "eoptmp-", dont_clean: bool = False) -> None:
        self._s3_secret = self._resolve_s3_secret_name()
        self._temporary_folder = EOConfiguration().temporary__folder
        self._s3_storage = self._resolve_storage_options()
        self._base_anypath = AnyPath.cast(self._temporary_folder, **self._s3_storage)
        self._ensure_base_folder_exists()
        self._tmp_dir, self._user_anypath = self._create_temp_target(prefix=prefix, dont_clean=dont_clean)
        logger.debug(f"Temporary folder is {self._user_anypath}")
        self._dont_clean = dont_clean
        if not self._dont_clean and not isinstance(self._tmp_dir, AnyPath):
            self._finalizer: Optional[Any] = weakref.finalize(
                self,
                self._cleanup,
                self._tmp_dir,
                warn_message=f"Implicitly cleaning up {self}",
            )
        else:
            self._finalizer = None

    @staticmethod
    def _resolve_s3_secret_name() -> Optional[str]:
        """Return the configured S3 secret name for the temporary folder, if any."""
        if EOConfiguration().has_value("temporary__folder_s3_secret"):
            return EOConfiguration().temporary__folder_s3_secret
        return None

    def _resolve_storage_options(self) -> dict[str, Any]:
        """Resolve storage options associated with the configured temporary folder."""
        if self._s3_secret is None:
            return {}
        storage_options = SecretsManager().secrets(self._s3_secret)
        if isinstance(self._temporary_folder, str) and self._temporary_folder.startswith("s3://"):
            return format_s3_cloud_config(
                storage_options,
                source=f"secret '{self._s3_secret}' for S3 path '{self._temporary_folder}'",
            )
        return storage_options

    def _ensure_base_folder_exists(self) -> None:
        """Ensure the configured temporary base folder exists."""
        if self._base_anypath.isdir():
            return
        if not bool(EOConfiguration().temporary__folder_create_folder):
            raise ValueError(
                "Temporary base folder EOConfiguration().temporary__folder : {EOConfiguration().temporary__folder}"
                " doesn't point to an existing folder, use EOConfiguration().temporary__folder_create_folder"
                " if you want to create it automatically ",
            )
        self._base_anypath.mkdir()

    def _create_temp_target(
        self,
        *,
        prefix: str,
        dont_clean: bool,
    ) -> tuple[TemporaryDirectory[str] | S3TemporaryDirectory | AnyPath, Optional[AnyPath]]:
        """Create the backing temp directory and its user-facing AnyPath."""
        if self._base_anypath.islocal():
            return self._create_local_temp_target(prefix=prefix, dont_clean=dont_clean)
        logger.debug(f"Creating S3 temporary folder in {self._base_anypath}")
        tmp_dir = S3TemporaryDirectory(directory=self._base_anypath, prefix=prefix)
        return tmp_dir, AnyPath.cast(tmp_dir.name)

    def _create_local_temp_target(
        self,
        *,
        prefix: str,
        dont_clean: bool,
    ) -> tuple[TemporaryDirectory[str] | AnyPath, AnyPath]:
        """Create a local temporary directory."""
        logger.debug(f"Creating local temporary folder in {self._base_anypath}")
        if not dont_clean:
            temporary_directory = TemporaryDirectory(
                dir=self._base_anypath.fs_path,
                prefix=prefix,
            )
            return temporary_directory, AnyPath.cast(temporary_directory.name)
        folder_prefix = prefix or ""
        temp_path = self._base_anypath / f"{folder_prefix}{uuid.uuid4()}"
        temp_path.mkdir()
        return temp_path, temp_path

    def get(self) -> AnyPath:
        if self._user_anypath is None:
            raise ValueError("EOTemporaryFolder has been cleaned up, clear the instance to create new one")
        return self._user_anypath

    def get_uuid_subfolder(self) -> AnyPath:
        if self._user_anypath is None:
            raise ValueError("EOTemporaryFolder has been cleaned up, clear the instance to create new one")
        return (self._user_anypath / str(uuid.uuid4())).mkdir()

    @classmethod
    def _cleanup(cls, tmp_dir: TemporaryDirectory[str] | S3TemporaryDirectory, warn_message: str) -> None:
        tmp_dir.cleanup()
        warnings.warn(warn_message, ResourceWarning)

    def cleanup(self) -> None:
        """Clean the managed temporary folder unless cleanup was disabled."""
        if self._dont_clean or isinstance(self._tmp_dir, AnyPath):
            # It has been explicitly created with dontclean
            return
        if (self._finalizer is not None and self._finalizer.detach()) or (
            self._user_anypath is not None and self._user_anypath.exists()
        ):
            self._tmp_dir.cleanup()
            self._user_anypath = None


class EOLocalTemporaryFolder(metaclass=Singleton):
    """
    This singleton will retain a local temporary folder during all the execution if not cleared

    """

    def __init__(self, prefix: str = "eoptmp-") -> None:
        self._base_anypath = AnyPath.cast(EOConfiguration().temporary__folder_local)
        if not self._base_anypath.isdir():
            if not bool(EOConfiguration().temporary__folder_create_folder):
                raise ValueError(
                    "Temporary base folder EOConfiguration().temporary__folder : {EOConfiguration().temporary__folder}"
                    " doesn't point to an existing folder, use EOConfiguration().temporary__folder_create_folder"
                    " if you want to create it automatically ",
                )
            self._base_anypath.mkdir()
        if self._base_anypath.islocal():
            logger.debug(f"Creating local temporary folder in {self._base_anypath}")
            self._tmp_dir: TemporaryDirectory[str] = TemporaryDirectory(
                dir=self._base_anypath.fs_path,
                prefix=prefix,
            )
            self._user_anypath: Optional[AnyPath] = AnyPath.cast(self._tmp_dir.name)
        else:
            raise ValueError("Only local folder accepted")
        logger.debug(f"Temporary local folder is {self._user_anypath}")
        self._finalizer = weakref.finalize(
            self,
            self._cleanup,
            self._tmp_dir,
            warn_message=f"Implicitly cleaning up {self}",
        )

    def get(self) -> AnyPath:
        """Return the managed local temporary folder."""
        if self._user_anypath is None:
            raise ValueError("EOTemporaryFolder has been cleaned up, clear the instance to create new one")
        if not self._user_anypath.exists():
            raise ValueError(f"Temporary dir : {self._user_anypath} no longer exists. Something has messed with it")
        return self._user_anypath

    def get_uuid_subfolder(self) -> AnyPath:
        """Create and return a UUID-named subfolder in the temporary folder."""
        if self._user_anypath is None:
            raise ValueError("EOTemporaryFolder has been cleaned up, clear the instance to create new one")
        if not self._user_anypath.exists():
            raise ValueError(f"Temporary dir : {self._user_anypath} no longer exists. Something has messed with it")
        return (self._user_anypath / str(uuid.uuid4())).mkdir()

    @classmethod
    def _cleanup(cls, tmp_dir: TemporaryDirectory[str], warn_message: str) -> None:
        tmp_dir.cleanup()
        warnings.warn(warn_message, ResourceWarning)

    def cleanup(self) -> None:
        if self._finalizer.detach() or (self._user_anypath is not None and self._user_anypath.exists()):
            self._tmp_dir.cleanup()
            self._user_anypath = None
