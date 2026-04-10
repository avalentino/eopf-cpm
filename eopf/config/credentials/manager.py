from eopf.config.credentials.providers.base import CredentialsProvider
from eopf.config.credentials.providers.chained import (
    ChainedCredentialsProvider,
)

from typing import Any, Literal, Optional, Sequence
from eopf.exceptions.errors import (
    InvalidConfigurationError,
    MissingConfigurationParameterError,
)

SUB_DICT_SEPARATOR = "__"


class CredentialStore:
    _instance: Optional["CredentialStore"] = None
    _initialized: bool = False
    provider: Optional[CredentialsProvider]

    def __new__(cls, provider: Optional[CredentialsProvider] = None) -> "CredentialStore":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, provider: Optional[CredentialsProvider] = None) -> None:
        if self.__class__._initialized:
            if provider is not None:
                self.set_provider(provider)
            return

        self.provider = None
        if provider is not None:
            self.set_provider(provider)

        self.__class__._initialized = True

    def add_provider(self, provider: CredentialsProvider) -> None:
        if self.provider is None:
            self.provider = ChainedCredentialsProvider([provider])
            return

        if isinstance(self.provider, ChainedCredentialsProvider):
            self.provider.add_provider(provider)
            return

        # provider is transformed multiple provider
        self.provider = ChainedCredentialsProvider([self.provider, provider])

    def set_provider(self, provider: CredentialsProvider) -> None:
        self.provider = provider

    def secrets(self, secret_name: Optional[str] = None) -> dict[str, Any]:
        if self.provider is None:
            return {}
        secrets = self.provider.secrets(secret_name)
        if secrets:
            return secrets
        else:
            raise InvalidConfigurationError(f"Error loading secret file {secret_name}")

    def resolve_secret(self, path: str) -> Optional[str]:
        if self.provider is None:
            return None
        return self.provider.resolve_secret(path)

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

    def __delitem__(self, key: str) -> None:
        keys = CredentialStore.to_internal_naming_convention(key).split(".")
        result = self._config_internal
        for i, k in enumerate(keys):
            if i == len(keys) - 1:
                result.pop(k)
            else:
                result = result[k]

    def __setitem__(self, key: str, value: Any) -> None:
        key = CredentialStore.to_internal_naming_convention(key)
        keys = key.split(".")
        CredentialStore.__assign(keys, value, self._config_internal)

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

    @classmethod
    def reset(cls) -> None:
        cls._instance = None
        cls._initialized = False
