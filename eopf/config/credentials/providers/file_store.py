import json
from pathlib import Path

from eopf.config.credentials.providers.base import CredentialsProvider
from eopf.exceptions.errors import InvalidConfigurationError, MissingConfigurationParameterError
from eopf.common.functions_utils import expand_env_var_in_dict
from typing import Any, Optional, Set


class FileStore(CredentialsProvider):
    """Store and manage secrets and secret parameters

    To instantiate the store
    secret_provider = FileStore(Path(osp.join(PATH_TO_YOUR_CONFIG_FILES, "secrets.json")))
    CredentialStore(secret_provider)

    To get secret, after instantiate
    CredentialStore().secrets(secrets_path)

    To get secret alias name
    CredentialStore().resolve_secret(path)

    """

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._secrets_file_list: Set[str] = set()
        self._secrets: dict[str, dict[Any, Any]] = {}
        if self.path.exists():
            self._load(path)

    # ancien nom load_secret_file
    def _load(self, secret_file: str | Path) -> None:
        """
        Parse a secret JSON file and add these params to the SECRETS__ group or params

        """
        try:
            with open(secret_file, "r", encoding="utf-8") as fid:
                secrets = expand_env_var_in_dict(json.load(fid))
            self._secrets.update(secrets)
        except Exception as e:
            raise InvalidConfigurationError(f"Error loading secret file {secret_file} : {e}") from e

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
        if secret_name:
            if secret_name not in self._secrets:
                raise MissingConfigurationParameterError(
                    f"Missing secret {secret_name} in secret files {self._secrets_file_list}",
                )
            return self._secrets[secret_name]
        return self._secrets

    def resolve_secret(self, path: str) -> Optional[str]:
        """
        If secret file has bindings :

        {
        "secret_bindings" :
        {
            "s3://dpr-cpm-input" : "dpr-cpm-input"
        }
        ... nominal secrets containing dpr-cpm-input one
        }

        Parameters
        ----------
        path : path to match

        Returns
        -------
        alias name or None if none matched

        """
        if "secret_bindings" not in self._secrets:
            return None
        for k, v in self._secrets["secret_bindings"].items():
            if path.startswith(k):
                return v
        return None
