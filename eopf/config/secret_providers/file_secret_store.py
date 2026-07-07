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
file_store.py

Secret manager from a JSON, YAML, or TOML file


"""

import json
from pathlib import Path
from typing import Any, Optional

import toml
import yaml

from eopf.common.env_utils import resolve_env_vars
from eopf.common.file_utils import AnyPath
from eopf.exceptions.errors import InvalidConfigurationError


class FileSecretStore:
    """Load secrets from a JSON, YAML, or TOML file.

    The file must contain a mapping whose top-level keys are secret names.
    A reserved top-level ``secret_bindings`` mapping can bind URI or path
    prefixes to secret names. Values may contain environment variable
    references, which are resolved while loading the file.

    Supported file suffixes are ``.json``, ``.yaml``, ``.yml``, and
    ``.toml``.

    Example
    -------
    .. code-block:: python

       from eopf.config.secrets_manager import SecretsManager
       from eopf.config.secret_providers.file_secret_store import FileSecretStore

       provider = FileSecretStore("secrets.yaml")
       SecretsManager().add_provider(provider)
       credentials = SecretsManager().secrets("common")
       secret_name = SecretsManager().resolve_secret_name("s3://common/data")
    """

    def __init__(self, path: str | Path | AnyPath, **kwargs: Any):
        """Create a file-backed secret provider.

        Parameters
        ----------
        path : Secret file path.
        kwargs : Additional keyword arguments passed to ``AnyPath.cast``.
        """
        self._secret_path = AnyPath.cast(path, **kwargs)
        self._secrets: dict[str, dict[Any, Any]] = {}
        if self._secret_path.exists():
            self._load(self._secret_path)
        else:
            raise InvalidConfigurationError(f"Secret file {self._secret_path} does not exist")

    @property
    def secret_path(self) -> AnyPath:
        """Get the original secret path."""
        return self._secret_path

    def _load(self, secret_file: AnyPath) -> None:
        """Parse a secret file and merge its content into this provider."""
        try:
            secrets = resolve_env_vars(self._load_secret_file(secret_file))
            self._secrets.update(secrets)
        except Exception as e:
            raise InvalidConfigurationError(f"Error loading secret file {secret_file} : {e}") from e

    @staticmethod
    def _load_secret_file(secret_file: AnyPath) -> dict[str, Any]:
        suffix = secret_file.suffix.lower()
        with secret_file.open("r", encoding="utf-8") as fid:
            if suffix == ".json":
                return json.load(fid)
            if suffix in {".yaml", ".yml"}:
                return yaml.safe_load(fid)
            if suffix == ".toml":
                return toml.load(fid)
        raise InvalidConfigurationError(
            f"Unsupported secret file format '{suffix}'. Supported formats are: .json, .yaml, .yml, .toml",
        )

    def secrets(self, secret_name: Optional[str] = None) -> Optional[dict[str, Any]]:
        """Return one named secret, all secrets, or None if the name is not present."""
        if secret_name:
            if secret_name not in self._secrets:
                return None
            return self._secrets[secret_name]
        return self._secrets

    def resolve_secret_name(self, path: str) -> Optional[str]:
        """Return the first secret name whose binding prefix matches ``path``."""
        if "secret_bindings" not in self._secrets:
            return None

        candidates = {path}
        if path.startswith("s3://"):
            candidates.add(path[len("s3://") :])
        else:
            candidates.add(f"s3://{path}")

        matches = [
            (binding, secret_name)
            for binding, secret_name in self._secrets["secret_bindings"].items()
            if any(candidate.startswith(binding) for candidate in candidates)
        ]
        if not matches:
            return None
        return max(matches, key=lambda item: len(item[0]))[1]
