.. _product_validation:

Validate an EOProduct/EOContainer
-----------------------------------

Multiple levels of product/container validation are provided:

- STRUCTURE : Only validate that the structure agrees with the EOProduct requirements in terms of mandatory/optional groups, mandatory/optional variable attributes
- STAC : Validation against the mandatory core extensions and additional extensions used. This also checks that an extension used in properties is listed in the extensions element
  and that a listed extension is used in the properties.
- MODEL : Validation against a pydantic model.
- NONE : Placeholder to deactivate validation. Only when developing
- FULL : Activate STRUCTURE + STAC + MODEL


These are Python Flags meaning that that can be aggregated :

.. jupyter-execute::

    from eopf.product.eo_validation import ValidationMode
    from eopf.common.functions_utils import parse_flag_expr
    mode = parse_flag_expr("STRUCTURE | MODEL", ValidationMode)
    print("STRUCTURE | MODEL")
    print(mode)
    mode =  ValidationMode.STAC|ValidationMode.STRUCTURE
    print("STRUCTURE | STAC")
    print(mode)
    mode = ValidationMode.FULL
    print("FULL")
    print(mode)
    print(mode)                  # ValidationMode.FULL
    print(mode & ValidationMode.STAC)    # ValidationMode.STAC
    print(mode & ValidationMode.MODEL)   # ValidationMode.MODEL
    print(mode & ValidationMode.STRUCTURE) # ValidationMode.STRUCTURE

Here is an example of a valid EOProduct :

.. jupyter-execute::

    import numpy
    from eopf.product import EOProduct, EOGroup, EOVariable
    from eopf.product.eo_validation import ValidationMode
    from eopf.product import eo_product_validation
    product = EOProduct("product_name")

    for group in product.MANDATORY_FIELD:
        product[group] = EOGroup(group)
        product[group]["image/b01"] = EOVariable(
            data=numpy.random.randint(
                0,
                100,
                size=(50, 50),
            ),
        )
        product[group]["image/b01"].attrs["long_name"] = "dummy"
        product[group]["image/b01"].attrs["short_name"] = "truc"
        product[group]["image/b01"].attrs["dtype"] = "<u2"
        product.attrs["stac_discovery"] = {}
        product.attrs["other_metadata"] = {}
        product.attrs["stac_discovery"] = {
        "type": "Feature",
        "stac_version": "1.1.0",
        "stac_extensions": [
            "https://cs-si.github.io/eopf-stac-extension/v1.2.0/schema.json",
            "https://stac-extensions.github.io/sat/v1.0.0/schema.json",
            "https://stac-extensions.github.io/product/v0.1.0/schema.json",
            "https://stac-extensions.github.io/processing/v1.2.0/schema.json",
        ],
        "id": "S03SLSLST_20220614T130003_0300_A238_TCRC",
        "geometry": {
            "coordinates": [
                [[50.28376, -13.843143], [47.965759, -13.308908], [48.387905, -11.565237], [50.69191, -12.0927],[50.28376, -13.843143]]
            ],
            "type": "Polygon",
        },
        "gsd": "1000",
        "bbox": [50.69191, -13.843143, 47.965759, -11.565237],
        "properties": {
            "collection": {},
            "datetime": "2022-06-14T13:02:12.000000Z",
            "start_datetime": "2022-06-14T13:00:43.459284Z",
            "end_datetime": "2022-06-14T13:03:43.459284Z",
            "created": "2022-06-14T13:57:37Z",
            "platform": "sentinel-3a",
            "instruments": ["slstr"],
            "constellation": "sentinel-3",
            "mission": "copernicus",
            "sat:anx_datetime": "2022-06-14T12:40:20.457854",
            "sat:absolute_orbit": 32936,
            "sat:relative_orbit": 238,
            "sat:orbit_state": "ascending",
            "sat:platform_international_designator": "2016-011A",
            "eopf:instrument_mode": "earth observation",
            "eopf:datatake_id": "350542",
            "product:type": "S03SLSLST",
            "product:timeliness": "PT2H",
            "processing:version": "ESA S3MPC",
            "processing:software": {"Sentinel-3 SLSTR IPF": "002.71"},
            "processing:datetime": "2022-06-14T13:57:33Z",
            "processing:level": "L2",
            "providers": [{"name": "S3MPC", "roles": ["processor"]}, {"name": "ACRI-ST", "roles": ["producer"]}],
        },
        "links": [{"rel": "self", "href": "./.zattrs.json", "type": "application/json"}],
        "assets": {},
    }
    result = product.is_valid(validation_mode=ValidationMode.STAC|ValidationMode.STRUCTURE)
    assert result
    print(result)


Anomalies are printed to log if any. In order to retrieve them, one can instead use :


.. jupyter-execute::



    # Purposely injecting anomaly
    product.attrs["stac_discovery"]["stac_extensions"] = [
            "https://cs-si.github.io/eopf-stac-extension/v1.0.0/schema.json"]
    flag, anomalies = eo_product_validation.is_valid_product(product, validation_mode=ValidationMode.STAC|ValidationMode.STRUCTURE)

    print(flag)
    for anom in anomalies:
        print(f"category : {anom.category}, descr: {anom.description}")


.. _pydantic_models:

Pydantic models
~~~~~~~~~~~~~~~~

Pydantic model validation provides a way to validate constraints on products and containers.
These models can then be exported/imported to/from json.
The definition of models are in :py:class:`~eopf.product.eo_product_validation.EOProductModel`
and :py:class:`~eopf.product.eo_container_validation.EOContainerModel`

Three modes are available for model validation:

 - EXACT : must exactly match the model, no extra variable/products allowed
 - AT_LEAST: must contains and validate at least the model, extra elements authorized
 - ANY: Will validate the model constraints on existing elements. Can have more or less elements than the model

Official product type models used in `product.is_valid()` are located by default in ``<eopf_cpm_install_folder>/product/models``.
The default search method is ``<eopf_cpm_install_folder>/product/models/<product_type>.json``
In case you want to add an additional model folder you can set the EOConfiguration parameter ``model__alt_folder``.
In case you want to overload an existing model in the CPM installation you can overload the EOConfiguration parameter ``model__folder``
so that the CPM wont look at installed models but only yours.

These json models can be created by either using the cli command line:

.. code-block:: bash

    eopf model create <product_path>

or using the python function:

.. jupyter-execute::

    from eopf.product.eo_product_validation import product_to_model

    product_to_model(product)

Here is an example of product model :

.. code-block:: json

    {
    "product_type_regex": "S3SLSLST.*",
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
    "container_type_regex": "S3SLSLSTC",
    "sub_products": {
        "product": {
            "product_type_regex": "S3SLSLST",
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
    "product_type_regex": ".*",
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
    "container_type_regex": ".*",
    "sub_products": {
        ".*": {
            "product_type_regex": ".*",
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
