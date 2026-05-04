from abc import ABC, abstractmethod
from typing import Any, Optional


class CredentialsProvider(ABC):
    def with_provider(self, provider: "CredentialsProvider") -> "CredentialsProvider":
        from eopf.config.credentials.providers.chained import ChainedCredentialsProvider

        return ChainedCredentialsProvider([self, provider])

    @abstractmethod
    def secrets(self, secret_name: Optional[str] = None) -> Optional[dict[str, Any]]:
        pass

    @abstractmethod
    def resolve_secret(self, path: str) -> Optional[str]:
        pass
