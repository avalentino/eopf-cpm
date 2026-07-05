.. _secrets:

###################################
How to configure eopf-cpm secrets
###################################

Secrets are credentials or other sensitive parameters that should not be stored
in the regular :ref:`configuration` files. eopf-cpm exposes them through
``SecretsManager`` providers.

The two built-in providers are:

- ``FileSecretStore`` for JSON, YAML, YML, or TOML files.
- ``DictSecretStore`` for in-memory dictionaries.

Secret structure
----------------

A secret store is a mapping whose top-level keys are secret names. A reserved
``secret_bindings`` section can bind a URI or path prefix to a secret name.
``AnyPath`` uses these bindings when creating S3 connections.

For example, a JSON secret file can define S3 credentials and bind an S3 prefix
to the ``common`` secret:

.. code-block:: json

   {
     "secret_bindings": {
       "s3://common": "common"
     },
     "common": {
       "key": "YOUR_S3_BUCKET_ACCESS_KEY",
       "secret": "${YOUR_S3_BUCKET_SECRET_KEY}",
       "client_kwargs": {
         "endpoint_url": "URL",
         "region_name": "REGION"
       }
     }
   }

Environment variables are resolved when the secret provider is loaded.

Loading a secret file
---------------------

``FileSecretStore`` loads ``.json``, ``.yaml``, ``.yml``, and ``.toml`` files.

.. code-block:: python

   from eopf.config.secrets_manager import SecretsManager
   from eopf.config.secret_providers.file_secret_store import FileSecretStore

   secret_provider = FileSecretStore("secrets.json")
   SecretsManager().add_provider(secret_provider)

   credentials = SecretsManager().secrets("common")
   secret_name = SecretsManager().resolve_secret_name("s3://common/product.zarr")

The manager queries providers in registration order. If multiple providers
provide the same secret or binding, the first matching provider wins and a
warning is logged.

Using an in-memory secret store
-------------------------------

``DictSecretStore`` uses the same structure without reading a file:

.. code-block:: python

   from eopf.config.secrets_manager import SecretsManager
   from eopf.config.secret_providers.dict_secret_store import DictSecretStore

   secret_provider = DictSecretStore({
       "secret_bindings": {
           "s3://common": "common"
       },
       "common": {
           "key": "YOUR_S3_BUCKET_ACCESS_KEY",
           "secret": "YOUR_S3_BUCKET_SECRET_KEY",
           "endpoint_url": "URL",
           "region_name": "REGION",
       },
   })

   SecretsManager().add_provider(secret_provider)

Triggering
----------

Triggering payloads can still list secret files in the ``secret`` section.
These files are loaded with ``FileSecretStore`` before the workflow runs.
Payload ``*_params`` sections use ``secret_alias`` to resolve a secret and
forward it as ``storage_options``. S3-specific validation is only applied for
``s3://`` targets.
