.. _product_validation:

Validate a DataTree EOProduct/EOContainer
------------------------------------------

Multiple levels of product/container datatree validation are provided:

- STRUCTURE : Only validate that the structure agrees with the EOProduct requirements in terms of mandatory/optional groups, mandatory/optional variable attributes
- METADATA : Validation against the ProductConvention. This includes
  validation of STAC metadata, mandatory core extensions, additional
  extensions used, and CPM-specific metadata rules. It also checks that an
  extension used in properties is listed in the extensions element and that
  a listed extension is used in the properties.
- MODEL : Validation against a pydantic model.
- NONE : Placeholder to deactivate validation. Only when developing
- FULL : Activate STRUCTURE + METADATA + MODEL


These are Python Flags meaning that that can be aggregated :

.. jupyter-execute::

    from eopf.product.datatree_validation import ValidationMode
    from eopf.common.functions_utils import parse_flag_expr
    mode = parse_flag_expr("STRUCTURE | MODEL", ValidationMode)
    print("STRUCTURE | MODEL")
    print(mode)
    mode =  ValidationMode.METADATA | ValidationMode.STRUCTURE
    print("STRUCTURE | METADATA")
    print(mode)
    mode = ValidationMode.FULL
    print("FULL")
    print(mode)
    print(mode)                  # ValidationMode.FULL
    print(mode & ValidationMode.METADATA)    # ValidationMode.METADATA
    print(mode & ValidationMode.MODEL)   # ValidationMode.MODEL
    print(mode & ValidationMode.STRUCTURE) # ValidationMode.STRUCTURE

Here is an example of a valid EOProduct :

.. jupyter-execute::

    import numpy
    from eopf.product.datatree_validation import ValidationMode
    from xarray import DataTree
    import xarray as xr
    import dask.array as da
    # Import the cpm xarray datatree extension
    import eopf.product.datatree_cpm_accessor
    product = DataTree(name="product_name")
    product.cpm.product_type = "FAKEONE"
    # Create groups
    product["measurements"] = DataTree(name="measurements")
    product["measurements/radiance"] = DataTree(name="radiance")
    product["measurements/empty_group"] = DataTree(name="empty_group")

    # --- OA01 ---
    oa01 = xr.DataArray(
        da.ones((1000, 1000), chunks=(250, 250)) * 2048,
        name="oa01_radiance",
    )
    oa01.attrs.update(
        {
            "long_name": "truc",
            "short_name": "oa01_radiance",
            "dtype": "truc",
        },
    )

    # --- OA02 ---
    oa02 = xr.DataArray(
        da.ones((1000, 1000), chunks=(250, 250)) * 2048,
        name="oa02_radiance",
    )
    oa02.attrs.update(
        {
            "long_name": "truc",
            "short_name": "oa02_radiance",
            "dtype": "truc",
        },
    )

    # --- Empty group variable ---
    empty = xr.DataArray(
        da.ones((10, 10), chunks=(10, 10)) * 2048,
        name="empty",
    )
    empty.attrs.update(
        {
            "long_name": "truc",
            "short_name": "truc",
            "dtype": "truc",
        },
    )

    product["measurements/radiance/oa01_radiance"] = oa01
    product["measurements/radiance/oa02_radiance"] = oa02
    product["measurements/empty_group/empty"] = empty

    product.attrs["other_metadata"] = {
        "radiance_coeff": 2.03,
        "absolute_orbit_number": 12,
        "datatake_type": "INS-NOBS",
        "eopf_category": "eoproduct",
    }
    product.attrs["stac_discovery"] = {
        "type": "Feature",
        "stac_version": "1.1.0",
        "stac_extensions": [
            "https://cs-si.github.io/eopf-stac-extension/v1.2.0/schema.json",
            "https://stac-extensions.github.io/sat/v1.0.0/schema.json",
            "https://stac-extensions.github.io/product/v0.1.0/schema.json",
            "https://stac-extensions.github.io/processing/v1.2.0/schema.json",
        ],
        "id": "S3A_SL_2_LST____20220614T130003_20220614T130503_20220614T135543_0299_086_238",
        "geometry": {
            "coordinates": [
                [
                    [50.28376, -13.843143],
                    [47.965759, -13.308908],
                    [48.387905, -11.565237],
                    [50.69191, -12.0927],
                    [50.28376, -13.843143],
                ],
            ],
            "type": "Polygon",
        },
        "gsd": "1000",
        "bbox": [50.69191, -13.843143, 47.965759, -11.565237],
        "properties": {
            "collection": "004.06.00",
            "datetime": None,
            "start_datetime": "2022-06-14T13:00:43.45Z",
            "end_datetime": "2022-06-14T13:12:40.45Z",
            "created": "2022-06-14T13:57:37Z",
            "instruments": ["slstr"],
            "constellation": "sentinel-3",
            "product:timeliness_category": "NR",
            "mission": "copernicus",
            "platform": "sentinel-3A",
            "sat:anx_datetime": "2022-06-14T12:40:20.457854",
            "sat:absolute_orbit": 32936,
            "sat:relative_orbit": 238,
            "sat:orbit_state": "ascending",
            "sat:platform_international_designator": "2016-011A",
            "eopf:instrument_mode": "INS-NOBS",
            "eopf:datatake_id": "350542",
            "product:type": "FAKEONE",
            "product:timeliness": "PT1H30M",
            "processing:version": "1.1.0",
            "processing:datetime": "2022-06-14T13:57:37Z",
            "processing:facility": "ESA S3MPC",
            "processing:software": {"Sentinel-1 IPF": "002.71"},
            "processing:level": "L2",
            "providers": [
                {"name": "S3MPC", "roles": ["processor"]},
                {"name": "ACRI-ST", "roles": ["producer"]},
            ],
        },
        "links": [
            {"rel": "self", "href": "./.zattrs.json", "type": "application/json"},
        ],
        "assets": {},
    }

    product.attrs["other_metadata"]["integration_time"] = {}
    for b in (
            "b01",
            "b02",
            "b03",
            "b04",
            "b05",
            "b06",
            "b07",
            "b08",
            "B8a",
            "b09",
            "b10",
            "b11",
            "b12",
    ):
        product.attrs["other_metadata"]["integration_time"][b] = 1.30

    product.attrs["processing_history"] = {
        "Level-1 Product": [
            {
                "processor": "L1.1 processor",
                "version": "2.2",
                "facility": "ESA-ESRIN",
                "time": "2022-06-14T13:15:43.459284Z",
                "inputs": ["SXX_L0.SAFE"],
                "outputs": ["SXX_L1-1.SAFE"],
                "adfs": ["ADF_L1.SAFE"],
            },
            {
                "processor": "L1.2 processor",
                "version": "2.2",
                "facility": "ESA-ESRIN",
                "time": "2022-06-14T13:10:43.459284Z",
                "inputs": ["SXX_L1-1.SAFE"],
                "outputs": ["SXX_L1-2.SAFE"],
                "adfs": ["ADF_L1.SAFE"],
            },
        ],
        "Level-0 Product": [
            {
                "processor": "L0 processor",
                "version": "2.1",
                "facility": "ESA-ESRIN",
                "time": "2022-06-14T13:03:43.459284Z",
                "inputs": ["sat_data.SAFE"],
                "outputs": ["SXX_L0.SAFE"],
                "adfs": ["ADF_L0.SAFE"],
            },
        ],
    }
    product.cpm.rebuild_short_names_from_tree()
    product.cpm.sort_processing_history()


    result, anoms = product.cpm.is_valid(validation_mode=ValidationMode.METADATA | ValidationMode.STRUCTURE)
    assert result
    print(result)


Anomalies are printed to log if any. In order to retrieve them, one can instead use :


.. jupyter-execute::



    # Purposely injecting anomaly
    product.attrs["stac_discovery"]["stac_extensions"] = [
            "https://cs-si.github.io/eopf-stac-extension/v1.0.0/schema.json"]
    product["falseone/radiance/oa01_radiance"] = oa01
    flag, anomalies = product.cpm.is_valid(validation_mode=ValidationMode.STRUCTURE)
    print(flag)
    for anom in anomalies:
        print(f"category : {anom.category}, descr: {anom.description}")


.. _pydantic_models:

Pydantic models
~~~~~~~~~~~~~~~~

Pydantic model validation provides a way to validate constraints on products and containers.
These models can then be exported/imported to/from json.
The definition of models are in :py:class:`~eopf.product.datatree_product_model.EOProductModel`
and :py:class:`~eopf.product.datatree_container_model.EOContainerModel`

Three modes are available for model validation:

 - EXACT : must exactly match the model, no extra variable/products allowed
 - AT_LEAST: must contains and validate at least the model, extra elements authorized
 - ANY: Will validate the model constraints on existing elements. Can have more or less elements than the model

.. important::

   **Prefer JSON Schema (``attrs_schema``) for new attribute constraints** in
   product, container and variable models. It provides more control than
   ``attrs``: types, enumerations, numeric bounds, string patterns, nested
   objects and lists, required fields and extra-field policies.

   See the `JSON Schema specification (Draft 2020-12)
   <https://json-schema.org/draft/2020-12>`__ and
   `Understanding JSON Schema
   <https://json-schema.org/understanding-json-schema/>`__ for examples.

   JSON Schema does not use ``EXACT``, ``AT_LEAST`` or ``ANY``. Its rules,
   including ``required``, ``additionalProperties`` and ``minItems``, apply
   unchanged. In particular, ``ANY`` does not make schema-required attributes
   optional, and ``EXACT`` does not automatically forbid extra attributes
   in the schema. Define attribute strictness explicitly in the schema.

   ``attrs`` remains supported. If both ``attrs`` and ``attrs_schema`` are
   supplied, both are validated; neither overrides the other. JSON Schema
   does not replace variable dtype/dimension or product-structure constraints.

For example, this product specification requires an integer quality level
between 0 and 3, rejects extra fields inside ``other_metadata``, and allows
other root attributes:

.. code-block:: json

    {
        "attrs_schema": {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "type": "object",
            "required": ["other_metadata"],
            "properties": {
                "other_metadata": {
                    "type": "object",
                    "required": ["quality_level"],
                    "properties": {
                        "quality_level": {
                            "type": "integer",
                            "minimum": 0,
                            "maximum": 3
                        }
                    },
                    "additionalProperties": false
                }
            },
            "additionalProperties": true
        }
    }

The same ``attrs_schema`` field is available on container and variable
specifications. See :ref:`processing_model` for attribute schemas inside
processor contracts, including nested-list validation.

Official product type models used in ``product.cpm.is_valid(ValidationMode.MODEL)`` are now versioned.

By default, CPM looks for models in the configured model folder, which points
to the installed model repository under ``eopf/product/models`` unless
overridden by configuration.

Model lookup is now based on:

- ``product_type``
- ``processing_version``

inside the JSON file and selects the latest compatible model version for that pair.
The accepted ``processing_version`` format and latest-version ordering are
provided by the active ``ProductConvention``. With the default
``StacProductConvention`` this is semantic versioning. ``model_version``
continues to use semantic versioning because it versions the validation
model itself.

The recommended filename format is (even if it is not used in any cases):

.. code-block:: text

    <product_type>_pv<processing_version>_mv<model_version>.json

For example:

.. code-block:: text

    S02MSIL1C_pv1.0.0_mv1.0.0.json

Automatic validation does not allow choosing a specific model version.
It will select the latest available model version compatible with the
requested ``product_type`` and ``processing_version``.

If you want to provide an additional model repository, you can set the
EOConfiguration parameter ``model__alt_folder``. This folder is searched as
an additional location.

If you want to fully override the installed CPM models, you can set the
EOConfiguration parameter ``model__folder`` to your own folder. In that
case CPM will search your model repository instead of the installed one.

Model files themselves now also contain explicit metadata such as
``product_type``, ``processing_version`` and ``model_version``, so the file
content and the filename-based discovery remain aligned.
Models generated by ``eopf model create`` include ``model_version`` with the
default value ``1.0.0``.

These json models can be created by either using the cli command line:

.. code-block:: text

    eopf model create <product_path>
    eopf model create <product_path> --target-path <model_path.json>

The inverse operation is also available. It creates a dummy
``DataTree`` from a product or container model and writes it as Zarr by
default:

.. code-block:: text

    eopf model generate <product_type> --target-path <dummy_product.zarr>

When ``--processing-version`` or ``--model-version`` are omitted, the same
installed-model selection mechanism as validation is used. The latest
compatible model version is selected for the requested product type and
processing version.

.. code-block:: text

    eopf model generate S02MSIL1C --processing-version 1.0.0 --target-path S02MSIL1C_dummy.zarr
    eopf model generate S02MSIL1C --processing-version 1.0.0 --model-version 1.2.0 --target-path S02MSIL1C_dummy.zarr

You can also generate the dummy product directly from a model file:

.. code-block:: text

    eopf model generate --model-path <model_path.json> --target-path <dummy_product.zarr>

The command writes with ``engine="cpm_zarr"``. Existing output is protected
by default; pass ``--overwrite`` to replace an existing Zarr store.

or using the python function:

.. jupyter-execute::

    from eopf.product.datatree_product_model import model_to_product, product_to_model

    model = product_to_model(product)
    dummy_product = model_to_product(model)

Generation currently produces ``attrs`` constraints, not ``attrs_schema``.
The following product and container examples illustrate that supported
format. For new attribute value constraints, prefer ``attrs_schema`` as
shown above. Dummy-product generation currently uses ``attrs`` and does not
synthesize attribute values satisfying an ``attrs_schema``.

Here is an example of a product model using ``attrs``:

.. code-block:: json

    {
    "product_type": "S3SLSLST.*",
    "processing_version": "1.0.0",
    "model_version": "1.0.0",
    "variables": {
        "/measurements/image/b01": {
            "dtype": "int64",
            "dims": [
                "dim_0",
                "dim_1"
            ]
        }
    },
    "attrs": {
        "other_metadata/truc": {},
        "stac_discovery/type": {},
        "stac_discovery/stac_version": {},
        "stac_discovery/stac_extensions": {},
        "stac_discovery/id": {},
        "stac_discovery/geometry/coordinates": {},
        "stac_discovery/geometry/type": {},
        "stac_discovery/gsd": {},
        "stac_discovery/bbox": {},
        "stac_discovery/properties/datetime": {},
        "stac_discovery/properties/start_datetime": {},
        "stac_discovery/properties/end_datetime": {},
        "stac_discovery/properties/created": {},
        "stac_discovery/properties/platform": {},
        "stac_discovery/properties/instruments": {},
        "stac_discovery/properties/constellation": {},
        "stac_discovery/properties/mission": {},
        "stac_discovery/properties/sat:anx_datetime": {},
        "stac_discovery/properties/sat:absolute_orbit": {},
        "stac_discovery/properties/sat:relative_orbit": {},
        "stac_discovery/properties/sat:orbit_state": {},
        "stac_discovery/properties/sat:platform_international_designator": {},
        "stac_discovery/properties/eopf:instrument_mode": {},
        "stac_discovery/properties/eopf:datatake_id": {},
        "stac_discovery/properties/product:type": {},
        "stac_discovery/properties/product:timeliness": {},
        "stac_discovery/properties/processing:version": {},
        "stac_discovery/properties/processing:datetime": {},
        "stac_discovery/properties/processing:facility": {},
        "stac_discovery/properties/processing:software/Sentinel-1 IPF": {},
        "stac_discovery/properties/processing:level": {},
        "stac_discovery/properties/providers": {},
        "stac_discovery/links": {}
    }
    }

And container model:


.. code-block:: json

    {
    "product_type": "S3SLSLSTC",
    "processing_version": "1.0.0",
    "model_version": "1.0.0",
    "sub_products": {
        "product": {
            "product_type": "S3SLSLST",
            "processing_version": "1.0.0",
            "model_version": "1.0.0",
            "variables": {
                "/measurements/image/b01": {
                    "dtype": "int64",
                    "dims": [
                        "dim_0",
                        "dim_1"
                    ]
                }
            },
            "attrs": {
                "other_metadata/truc": {},
                "stac_discovery/type": {},
                "stac_discovery/stac_version": {},
                "stac_discovery/stac_extensions": {},
                "stac_discovery/id": {},
                "stac_discovery/geometry/coordinates": {},
                "stac_discovery/geometry/type": {},
                "stac_discovery/gsd": {},
                "stac_discovery/bbox": {},
                "stac_discovery/properties/datetime": {},
                "stac_discovery/properties/start_datetime": {},
                "stac_discovery/properties/end_datetime": {},
                "stac_discovery/properties/created": {},
                "stac_discovery/properties/platform": {},
                "stac_discovery/properties/instruments": {},
                "stac_discovery/properties/constellation": {},
                "stac_discovery/properties/mission": {},
                "stac_discovery/properties/sat:anx_datetime": {},
                "stac_discovery/properties/sat:absolute_orbit": {},
                "stac_discovery/properties/sat:relative_orbit": {},
                "stac_discovery/properties/sat:orbit_state": {},
                "stac_discovery/properties/sat:platform_international_designator": {},
                "stac_discovery/properties/eopf:instrument_mode": {},
                "stac_discovery/properties/eopf:datatake_id": {},
                "stac_discovery/properties/product:type": {},
                "stac_discovery/properties/product:timeliness": {},
                "stac_discovery/properties/processing:version": {},
                "stac_discovery/properties/processing:datetime": {},
                "stac_discovery/properties/processing:facility": {},
                "stac_discovery/properties/processing:software/Sentinel-1 IPF": {},
                "stac_discovery/properties/processing:level": {},
                "stac_discovery/properties/providers": {},
                "stac_discovery/links": {}
            }
        }
    },
    "sub_containers": {},
    "attrs": {
        "other_metadata/truc": {},
        "other_metadata/eopf_category": {},
        "stac_discovery/type": {},
        "stac_discovery/stac_version": {},
        "stac_discovery/stac_extensions": {},
        "stac_discovery/id": {},
        "stac_discovery/geometry/coordinates": {},
        "stac_discovery/geometry/type": {},
        "stac_discovery/gsd": {},
        "stac_discovery/bbox": {},
        "stac_discovery/properties/datetime": {},
        "stac_discovery/properties/start_datetime": {},
        "stac_discovery/properties/end_datetime": {},
        "stac_discovery/properties/created": {},
        "stac_discovery/properties/platform": {},
        "stac_discovery/properties/instruments": {},
        "stac_discovery/properties/constellation": {},
        "stac_discovery/properties/mission": {},
        "stac_discovery/properties/sat:anx_datetime": {},
        "stac_discovery/properties/sat:absolute_orbit": {},
        "stac_discovery/properties/sat:relative_orbit": {},
        "stac_discovery/properties/sat:orbit_state": {},
        "stac_discovery/properties/sat:platform_international_designator": {},
        "stac_discovery/properties/eopf:instrument_mode": {},
        "stac_discovery/properties/eopf:datatake_id": {},
        "stac_discovery/properties/product:type": {},
        "stac_discovery/properties/product:timeliness": {},
        "stac_discovery/properties/processing:version": {},
        "stac_discovery/properties/processing:datetime": {},
        "stac_discovery/properties/processing:facility": {},
        "stac_discovery/properties/processing:software/Sentinel-1 IPF": {},
        "stac_discovery/properties/processing:level": {},
        "stac_discovery/properties/providers": {},
        "stac_discovery/links": {}
    }
    }


For processor input/output validation lighter models can be provided, the json can also be simply empty `{}`:

.. code-block:: json

    {
    "product_type": ".*",
    "processing_version": "1.0.0",
    "model_version": "1.0.0",
    "variables": {
        "/measurements/image/b01": {
            "dtype": "int64",
            "dims": [
                "dim_0",
                "dim_1"
            ]
        }
    },
    "attrs": {}
    }

And light container model:


.. code-block:: json

    {
    "product_type": ".*",
    "processing_version": "1.0.0",
    "model_version": "1.0.0",
    "sub_products": {
        ".*": {
            "product_type": ".*",
            "processing_version": "1.0.0",
            "model_version": "1.0.0",
            "variables": {
                "/measurements/image/b01": {
                    "dtype": "int64",
                    "dims": [
                        "dim_0",
                        "dim_1"
                    ]
                }
            },
            "attrs": {}
        }
    },
    "sub_containers": {},
    "attrs": {}
    }
