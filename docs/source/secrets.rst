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

A secret store exposes named secrets through the :class:`~eopf.config.secrets_manager.SecretsProvider`
protocol: a ``secrets(name)`` method and a ``resolve_secret_name(path)`` method.
The built-in ``FileSecretStore`` and ``DictSecretStore`` both use a mapping whose
top-level keys are secret names.  They also support an optional ``secret_bindings``
section that maps URI prefixes to secret names, which their ``resolve_secret_name``
implementation uses to return the right secret for a given S3 path.  Custom
providers are free to implement ``resolve_secret_name`` in any other way.

For example, a JSON secret file using the ``FileSecretStore`` convention can define
S3 credentials and bind an S3 prefix to the ``common`` secret:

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
           "client_kwargs": {
               "endpoint_url": "URL",
               "region_name": "REGION",
           },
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

Auto-loading a default secret file
-----------------------------------

You can configure a default secret file that is automatically loaded the first
time any secret is requested, without writing any Python code.  Set the
``secrets__file`` parameter in any EOPF configuration file:

.. code-block:: toml

   [secrets]
   file = "/etc/eopf/secrets.yaml"

or in YAML configuration:

.. code-block:: yaml

   secrets:
     file: /etc/eopf/secrets.yaml

Or set it at runtime:

.. code-block:: python

   from eopf.config import EOConfiguration

   EOConfiguration()["secrets__file"] = "/path/to/secrets.yaml"

Or via environment variable — any ``EOPF_`` prefixed variable is applied to
``EOConfiguration`` automatically (the prefix is stripped and the remainder is
lowercased):

.. code-block:: bash

   export EOPF_SECRETS__FILE=/path/to/secrets.yaml

The file is loaded lazily on the first call to ``SecretsManager().secrets()``
or ``SecretsManager().resolve_secret_name()``.  All formats supported by
``FileSecretStore`` (``.json``, ``.yaml``, ``.yml``, ``.toml``) are accepted.

This is equivalent to manually registering the provider:

.. code-block:: python

   from eopf.config.secrets_manager import SecretsManager
   from eopf.config.secret_providers.file_secret_store import FileSecretStore

   SecretsManager().add_provider(FileSecretStore("/path/to/secrets.yaml"))

If you register providers explicitly **before** the first secret request, they
take precedence and the auto-load still happens (appending the file provider
after your explicit ones).  The file is never loaded more than once.

Secret bindings and automatic credential resolution
----------------------------------------------------

``FileSecretStore`` and ``DictSecretStore`` support an optional ``secret_bindings``
section that maps URI prefixes to secret names.  Their ``resolve_secret_name``
implementation matches the prefix against a given path to return the appropriate
secret name automatically.  CPM uses this via
:func:`~eopf.common.file_utils.resolve_storage_options_from_secrets`, which calls
:meth:`~eopf.config.secrets_manager.SecretsManager.resolve_secret_name` with the
S3 URL and resolves credentials without requiring an explicit alias.

This means that once the secret file is loaded (via ``secrets__file``,
``EOPF_SECRETS__FILE``, or explicit provider registration), commands like
``eopf convert`` work transparently with S3 paths:

.. code-block:: bash

   export EOPF_SECRETS__FILE=/etc/eopf/secrets.yaml
   eopf convert s3://input-bucket/product.SEN3 s3://output-bucket/products/ \
       --target-engine cpm_zarr

See :ref:`convert` for the full convert CLI reference and S3 staging options.
