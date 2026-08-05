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
secret_manager.py

Secret manager


"""

import logging
from typing import Any, Protocol, runtime_checkable

from eopf.common.singleton import Singleton
from eopf.config.config import EOConfiguration
from eopf.exceptions.errors import InvalidConfigurationError

logger = logging.getLogger(__name__)

EOConfiguration().register_requested_parameter(
    "secrets__file",
    param_is_optional=True,
    default_value=None,
    description=(
        "Path to a secret file (JSON, YAML, or TOML) that is automatically registered "
        "as a FileSecretStore provider the first time a secret is requested."
    ),
)


@runtime_checkable
class SecretsProvider(Protocol):
    """Protocol implemented by objects that expose named secrets."""

    def secrets(
        self,
        secret_name: str | None = None,
    ) -> dict[str, Any] | None:
        """
        Return the requested secret mapping.

        Parameters
        ----------
        secret_name : Optional name of the secret to retrieve. If omitted,
            providers may return all available secrets.

        Returns
        -------
        Secret mapping, all available provider secrets, or None when the named
        secret is not provided by this provider.
        """
        raise NotImplementedError

    def resolve_secret_name(self, path: str) -> str | None:
        """
        Return the secret name bound to a path.

        Parameters
        ----------
        path : Path or URI to match against provider bindings.

        Returns
        -------
        Secret name to use for the path, or None when no binding matches.
        """
        raise NotImplementedError


class SecretsManager(metaclass=Singleton):
    """
    Centralised secret store aggregating multiple SecretsProvider instances.

    The SecretsManager maintains an ordered list of secret providers and
    queries them sequentially to resolve secrets or retrieve secret mappings.
    """

    providers: list[SecretsProvider] = []
    _default_secret_file_loaded: bool = False

    def __init__(self) -> None:
        """
        Initialise the credential store singleton.


        """
        self.providers = []
        self._default_secret_file_loaded = False

    def _load_default_secret_file(self) -> None:
        """Register the FileSecretStore from ``secrets__file`` config if set and not yet loaded."""
        if self._default_secret_file_loaded:
            return
        self._default_secret_file_loaded = True
        try:
            from eopf.config.secret_providers.file_secret_store import (
                FileSecretStore,  # pylint: disable=import-outside-toplevel
            )

            secret_file = EOConfiguration().get("secrets__file", None)
            if not secret_file:
                return
            logger.info("Auto-registering default secret file from configuration: %s", secret_file)
            self.add_provider(FileSecretStore(secret_file))
        except Exception as exc:
            logger.warning("Could not auto-load default secret file: %s", exc)

    def add_provider(self, provider: SecretsProvider) -> None:
        """
        Register a new credential provider.

        Providers are queried in the order they are added.

        Args:
            provider: SecretsProvider instance to add.
        """
        if provider is not None and isinstance(provider, SecretsProvider):
            self.providers.append(provider)

    def secrets(self, secret_name: str | None = None) -> dict[str, Any]:
        """
        Retrieve secrets from the first provider able to resolve them.

        Iterates over registered providers and returns the first non-empty
        secrets mapping returned.

        Args:
            secret_name: Optional name of the secret to load. If None,
                provider-defined default behaviour is used.

        Returns:
            A dictionary containing resolved secrets.

        Raises:
            InvalidConfigurationError: If no provider is able to resolve
            the requested secret.
        """

        if self.providers is None:
            return {}
        self._load_default_secret_file()
        secrets: dict[str, Any] | None = None
        first_provider = None
        for provider in self.providers:
            provider_secrets = provider.secrets(secret_name)
            if provider_secrets is None:
                continue
            if secrets is None:
                secrets = provider_secrets
                first_provider = provider
                continue
            if secrets is not None:
                logger.warning(
                    f"Duplicate secret provider : {secret_name} was provided by {first_provider} "
                    f"but also by {provider}",
                )

        if secrets is not None:
            return secrets
        raise InvalidConfigurationError(f"Error loading secret file {secret_name}")

    def resolve_secret_name(self, path: str) -> str | None:
        """
        Resolve a secret name from a path.

        Providers are queried sequentially, and the first non-None value
        returned is used.

        Args:
            path: Secret path or key to resolve.

        Returns:
            The resolved secret name, or None if no provider can resolve it.
        """
        # No provider registered
        if not self.providers:
            self._load_default_secret_file()
        if not self.providers:
            return None
        first_provider = None
        secret_name = None
        for provider in self.providers:
            resolved_secret_name = provider.resolve_secret_name(path)
            if resolved_secret_name is None:
                continue
            if secret_name is None:
                secret_name = resolved_secret_name
                first_provider = provider
                continue
            if secret_name is not None:
                logger.warning(
                    f"Duplicate secret provider : {secret_name} was provided by {first_provider} "
                    f"but also by {provider}",
                )
        if secret_name is not None:
            return secret_name
        return None

    @classmethod
    def reset(cls) -> None:
        """
        Will completely reset the manager provider singleton instance, all declared providers will be deleted and all
        Returns
        -------

        """
        cls.clear()
        instance = cls.__dict__.get("_instance")
        if instance is not None:
            instance._default_secret_file_loaded = False
