from eopf.config.credentials.providers.base import CredentialsProvider
from eopf.common.types import Singleton
from typing import Any, Literal, Optional, Sequence
from eopf.exceptions.errors import (
    InvalidConfigurationError,
    MissingConfigurationParameterError,
)

SUB_DICT_SEPARATOR = "__"


class CredentialStore(metaclass=Singleton):
    provider: Optional[CredentialsProvider]

    def __init__(self, provider: Optional[CredentialsProvider] = None) -> None:
        if self.__class__.is_instantiated():
            if provider is not None:
                self.add_provider(provider)
            return

        self.provider = None
        if provider is not None:
            self.add_provider(provider)

    def add_provider(self, provider: CredentialsProvider) -> None:
        if self.provider is None:
            self.provider = provider
        else:
            self.provider = self.provider.with_provider(provider)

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
