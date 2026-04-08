from eopf.config.credentials.providers.base import CredentialsProvider
from typing import Any, Optional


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
                self.provider = provider
            return

        self.provider = provider
        self.__class__._initialized = True

    def secrets(self, secret_name: Optional[str] = None) -> dict[str, Any]:
        if self.provider is None:
            return {}
        return self.provider.secrets(secret_name)

    def resolve_secret(self, path: str) -> Optional[str]:
        if self.provider is None:
            return None
        return self.provider.resolve_secret(path)

    def set_provider(self, provider: CredentialsProvider) -> None:
        self.provider = provider

    @classmethod
    def reset(cls) -> None:
        cls._instance = None
        cls._initialized = False
