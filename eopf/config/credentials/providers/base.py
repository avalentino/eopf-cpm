from abc import ABC, abstractmethod
from typing import Any, Optional


class CredentialsProvider(ABC):
    @abstractmethod
    def secrets(self, secret_name: Optional[str] = None) -> Optional[dict[str, Any]]:
        pass

    @abstractmethod
    def resolve_secret(self, path: str) -> Optional[str]:
        pass
