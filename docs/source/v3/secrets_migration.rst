Secrets migration guide
============================================================================

Overview
--------

CPM V3 moves secrets out of ``EOConfiguration``. Secrets are now handled by
dedicated ``SecretsManager`` providers, while ``EOConfiguration`` remains
responsible for non-secret configuration parameters.

What changed
------------

- Secrets are no longer loaded into or retrieved from ``EOConfiguration``.
- ``SecretsManager`` is the singleton entry point for registering providers and
  retrieving secrets.
- ``FileSecretStore`` loads secrets from files.
- ``DictSecretStore`` is available for in-memory secrets.
- ``resolve_secret_name`` returns the name of the matching secret for a path or
  URI binding.
- ``FileSecretStore`` now supports ``.json``, ``.yaml``, ``.yml``, and
  ``.toml`` files.

Before
------

Secrets were part of the configuration setup and lived alongside regular
``EOConfiguration`` parameters. This mixed sensitive values with normal runtime
configuration.

After
-----

.. code-block:: python

   from eopf.config.secrets_manager import SecretsManager
   from eopf.config.secret_providers.file_secret_store import FileSecretStore

   secret_provider = FileSecretStore("secrets.yaml")
   SecretsManager().add_provider(secret_provider)

   credentials = SecretsManager().secrets("common")
   secret_name = SecretsManager().resolve_secret_name("s3://common/product.zarr")

Regular configuration files should still be loaded with ``EOConfiguration``.
Secret files should be loaded with a ``SecretsManager`` provider.

Secret file structure
---------------------

Secret files keep the same top-level structure. Secret names are top-level keys,
and the optional ``secret_bindings`` section maps path or URI prefixes to secret
names:

.. code-block:: yaml

   secret_bindings:
     s3://common: common

   common:
     key: YOUR_S3_BUCKET_ACCESS_KEY
     secret: ${YOUR_S3_BUCKET_SECRET_KEY}
     endpoint_url: URL
     region_name: REGION

See :ref:`secrets` for the full setup guide.
