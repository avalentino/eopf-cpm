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
dist_secret_store.py

Secret manager from a dict


"""

from typing import Any, Optional


class DictSecretStore:
    """Store secrets from an in-memory dictionary.

    The dictionary must use the same structure as file-backed secret stores:
    top-level keys are secret names, and the optional ``secret_bindings`` key
    maps URI or path prefixes to secret names.

    Example
    -------
    .. code-block:: python

       from eopf.config.secrets_manager import SecretsManager
       from eopf.config.secret_providers.dict_secret_store import DictSecretStore

       provider = DictSecretStore({
           "secret_bindings": {"s3://common": "common"},
           "common": {"key": "KEY", "secret": "SECRET"},
       })
       SecretsManager().add_provider(provider)
    """

    def __init__(self, in_secrets: dict[Any, Any]):
        """Create a dictionary-backed secret provider."""
        self._secrets: dict[str, dict[Any, Any]] = in_secrets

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
        for k, v in self._secrets["secret_bindings"].items():
            if path.startswith(k):
                return v
        return None
