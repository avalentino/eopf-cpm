from typing import Any, Optional, Iterable
from eopf.config.credentials.providers.base import CredentialsProvider
from eopf.exceptions.errors import MissingConfigurationParameterError


def merge_secrets(
    base: dict[str, Any],
    incoming: dict[str, Any],
) -> dict[str, Any]:
    """
    Merge two secret dictionaries.

    - secret_bindings are merged
    - other keys are overridden by incoming
    """
    result = dict(base)

    for key, value in incoming.items():
        if key == "secret_bindings":
            result.setdefault("secret_bindings", {})
            result["secret_bindings"].update(value)
        else:
            result[key] = value

    return result


class ChainedCredentialsProvider(CredentialsProvider):
    """
    A credentials provider that chains multiple providers.

    Later providers override earlier ones.
    """

    def __init__(self, providers: Iterable[CredentialsProvider]):
        self._providers = list(providers)

    def add_provider(self, provider: CredentialsProvider) -> None:
        self._providers.append(provider)

    def with_provider(self, provider: CredentialsProvider) -> CredentialsProvider:
        self.add_provider(provider)
        return self

    def secrets(self, secret_name: Optional[str] = None) -> dict[str, Any]:
        """
        Return the secret dict for the secret name where keys are the first level groups:
        For example if you loaded a json file containing ::

            {
            "common" : {
                            "key" : "key",
                            "secret" : "<SECRET>",
                            "client_kwargs": {
                                "endpoint_url" : "<URL>",
                                "region_name" : "<REGION>"
                            }
                        },
            "cpm-input" : {
                            "key" : "key",
                            "secret" : "<SECRET>",
                            "client_kwargs": {
                                "endpoint_url" : "<URL>",
                                "region_name" : "<REGION>"
                            }
                        }
            }

        If not found for the name will throw an exception


        """
        secrets: Optional[dict[str, Any]] = None
        secrets_file_list: dict[str, Any] = {}
        for provider in self._providers:
            secrets_tmp = provider.secrets()
            if secrets_tmp:
                secrets_file_list = merge_secrets(secrets_file_list, secrets_tmp)
        if not secret_name:
            if secrets_file_list:
                return secrets_file_list
            else:
                raise MissingConfigurationParameterError("Secrets is empty. Please, load secrets before.")

        for provider in self._providers:
            secrets = provider.secrets(secret_name)
            if secrets:
                break
        if secrets:
            return secrets
        else:
            raise MissingConfigurationParameterError(
                f"Missing secret {secret_name} in secret files {secrets_file_list}",
            )

    def resolve_secret(self, secret_name: str) -> Any | None:
        # priorité au dernier provider ajouté
        for provider in reversed(self._providers):
            value = provider.resolve_secret(secret_name)
            if value is not None:
                return value
        return None
