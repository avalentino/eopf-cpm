from eopf.config.credentials.providers.base import CredentialsProvider
from eopf.common.types import Singleton
from typing import Any, Literal, Optional, Sequence
from eopf.exceptions.errors import (
    InvalidConfigurationError,
    MissingConfigurationParameterError,
)

SUB_DICT_SEPARATOR = "__"


class CredentialStore(metaclass=Singleton):
    """
    Centralised credential store aggregating multiple CredentialsProvider instances.

    The CredentialStore maintains an ordered list of credential providers and
    queries them sequentially to resolve secrets or retrieve secret mappings.
    """

    providers: list[CredentialsProvider] = []

    def __init__(self, provider: Optional[CredentialsProvider] = None) -> None:
        """
        Initialise the credential store.

        Optionally registers an initial credential provider.

        Args:
            provider: Optional initial CredentialsProvider to register.
        """
        self.providers = []
        if provider:
            self.providers.append(provider)

    def add_provider(self, provider: CredentialsProvider) -> None:
        """
        Register a new credential provider.

        Providers are queried in the order they are added.

        Args:
            provider: CredentialsProvider instance to add.
        """
        if provider:
            self.providers.append(provider)

    def secrets(self, secret_name: Optional[str] = None) -> dict[str, Any]:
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
        secrets = None
        for provider in self.providers:
            secrets = provider.secrets(secret_name)
            if secrets:
                break
        if secrets:
            return secrets
        else:
            raise InvalidConfigurationError(f"Error loading secret file {secret_name}")

    def resolve_secret(self, path: str) -> Optional[str]:
        """
        Resolve a single secret value from a secret path.

        Providers are queried sequentially, and the first non-None value
        returned is used.

        Args:
            path: Secret path or key to resolve.

        Returns:
            The resolved secret value, or None if no provider can resolve it.
        """
        if self.providers is None:
            return None
        for provider in self.providers:
            return provider.resolve_secret(path)
        return None

    def __getattr__(self, item: str) -> Any:
        try:
            # Refresh from environ if updated
            self._load_environ()
            return self.__getitem__(item)
        except AttributeError as e:
            raise MissingConfigurationParameterError(
                f"Missing configuration parameter {item} in files {self._param_file_list}, "
                f"availables : {self.param_list_available}",
            ) from e

    def __getitem__(self, item: str) -> Any:
        keys = CredentialStore.to_internal_naming_convention(item).split(".")
        result = self._config_internal
        try:
            for k in keys:
                result = result[k]
        except KeyError as e:
            raise MissingConfigurationParameterError(
                f"No {item} in CredentialStore : {self.param_list_available}",
            ) from e
        return result

    @staticmethod
    def __assign(
        keys: Sequence[str],
        value: Any,
        d: dict[str, Any],
        policy: Literal["old", "new"] = "new",
    ) -> None:
        key = CredentialStore.to_internal_naming_convention(keys[0])

        if len(keys) == 1 and (policy == "new" or key not in d):
            d[key] = value
        else:
            d.setdefault(key, {})
            CredentialStore.__assign(keys[1:], value, d[key])

    @staticmethod
    def to_internal_naming_convention(name: str) -> str:
        """
        internal naming convention is with . for sub elements
        Parameters
        ----------
        name

        Returns
        -------

        """
        return name.replace("-", "_").replace(SUB_DICT_SEPARATOR, ".")
