.. _product_use:

How to use an EOProduct ?
=========================

.. spelling:word-list::

    meteo


Firstly, import the necessary libraries:

.. jupyter-execute::


    import numpy as np
    import os
    from pathlib import Path
    from eopf.config import EOConfiguration
    from eopf.product import EOGroup, EOProduct, EOVariable
    from eopf.store.safe import EOSafeStore
    from eopf.common.constants import OpeningMode

    test_data_folder = (Path(os.getcwd()) / "tests" / "data" ).absolute()
    print(test_data_folder)
    conf = EOConfiguration()
    conf.load_file(str(test_data_folder / "config" / "eopf.toml"))
    conf.register_requested_parameter("logging_folder", str(test_data_folder / "logging"))

.. hint::

    The user can have a first overview on how to use an EOProduct with the :ref:`start-with-code` section.

    The user can also learn how to use an EOProduct by executing the notebook
    `EOProduct creation example  <https://gitlab.eopf.copernicus.eu/cpm/cpm-notebooks/-/blob/main/eoproduct_creation.ipynb?ref_type=heads>`_


Presented below are the main uses of an EOProduct:


Open an external product
------------------------

An external product is a product that is not in EOProduct format. For example it can be a SAFE product
(e.g. S2 MSI L1C SAFE product). To open an external product, one needs to use a store object that is used to extract data from
the product and create an EOProduct with these data. For now, the store has to be manually selected and only
:py:class:`~eopf.store.safe.EOSafeStore` is available for external SAFE products.

| **External product opening**

.. code-block:: python

    # Open a product
    input_product = "<somewhere>/S2A_MSIL1C_20220314T092031_N0400_R093_T35VPH_20220314T093837.SAFE"
    eoproduct_l1c = EOSafeStore( url=input_product).open().load("S2A_MSIL1C_20220314T092031_N0400_R093_T35VPH_20220314T093837")
    eoproduct_l1c


Open an EOProduct
------------------
The use of the :py:meth:`~eopf.store.EOProductStore.open` function from EOProductStore enables to load EOProducts.

.. code-block:: python

    # Set the name of the EOProduct
    input_product_id = 'S1A_S3_RAW__0SDV_20230103T171935_20230103T172005_046622_059673_0753'

    # Take a SAFE product as example
    path_to_product = "/path/to/S1A_S3_RAW__0SDV_20230103T171935_20230103T172005_046622_059673_0753.SAFE"

    # Open the SAFE product
    input_product = EOSafeStore(url=path_to_product).open(mode=OpeningMode.OPEN).load(input_product_id)
    input_product


Create an OLCI L1 EFR EOProduct from scratch
--------------------------------------------

Creating an EOProduct is very simple, just instantiate the :py:class:`~eopf.product.eo_product.EOProduct` class and add the groups and
subgroups that form the structure of the product, then fill these groups with variables.

Let's create an example of an OLCI L1 product with the same top-level structure shown before.

| **EOProduct instance**

.. jupyter-execute::

    # Create an EOProduct
    # give a name to the EOProduct to be created , the only mondatory field.
    name = "S3OLCEFR_20221005T144345_0119_073_247_LN1_O_NR"
    # Strict parameters create the requested groups such as "measurements"
    olci_l1 = EOProduct(name = "some_name", strict = True)
    # Change the name
    olci_l1.name = name
    olci_l1

| **Add Groups**

.. jupyter-execute::

    # Create a top-level group (this is most of the time not necessary, because when adding variables,
    # intermediate needed groups will be created if missing) only do this if a custom group is wanted
    olci_l1['quality'] = EOGroup()
    olci_l1

| **Fill groups with variables**

.. jupyter-execute::

    # Prepare the variable's attributes
    attrs = { 'fill_value': 65535,
            'add_offset': 0.0,
            'scale_factor': 0.013946459628641605,
            'valid_max': 65534,
            'valid_min': 0,
            'long_name': 'TOA radiance for OLCI acquisition band oa01',
            'standard_name': 'toa_upwelling_spectral_radiance',
            'units': 'mW.m-2.sr-1.nm-1'
            }
    # Prepare the variable's data
    data = np.random.randint(0,65535,(1024,1024))
    # and the variable's dimensions names
    dims = ("rows","columns")

    # Add the variable to the measurements/image subgroup
    olci_l1["measurements/image/oa01_radiance"] = EOVariable("oa01_radiance", data = data, attrs = attrs,dims=dims)
    oa01_radiance = olci_l1["measurements/image/oa01_radiance"]
    oa01_radiance


| **EOVariable chunking**

Dask uses chunks of data to split the workload among workers. The chunk size is then used to define the size of the chunks.

.. hint::
    If no chunk size has been specified while creating the variable then the Dask default one is used.

.. jupyter-execute::

    # Set the variable's chunksize to be used while storing the product
    chunks = (200,1024)
    oa01_radiance.chunk(chunks)
    oa01_radiance


| **EOVariable coordinates**

EOVariable coordinates are directly tied to the underlying xarray dataset. One can manually assign the coordinates using assign_coords

.. jupyter-execute::

    # add some coordinate variables to be associated to the newly created oa01_radiance variable
    nx, ny = (1024,1024)
    lon = np.linspace(0, 90, nx)
    lat = np.linspace(0, 70, ny)
    lon, lat = np.meshgrid(lon, lat)

    # create a new variable with the same shape as oa01_radiance but with different dimensions names
    olci_l1["measurements/image/oa02_radiance"] = EOVariable("oa02_radiance", data = data, attrs = attrs)
    oa02_radiance = olci_l1["measurements/image/oa02_radiance"]
    # check it by exploring the olci_l1 product tree
    olci_l1


.. jupyter-execute::

    # assign the right dimensions names to the oa02_radiance variable
    oa02_radiance.assign_dims(('rows','columns'))



| **Add/Retrieve EOVariables using short_names**

The eopf-cpm framework has a mechanism based on short names that allows to easily retrieve and write EOProduct variables.
Each EOProduct tagged with its STAC attribute "product:type" has its own structure with groups, subgroups and the variables definitions,
so the short names are introduced like keywords to facilitate referencing paths towards these variables.

.. jupyter-execute::

    # The OLCI L1 product is supported by eopf-cpm,
    # so one can provide a product type and start using the short name facility.
    olci_l1.attrs["product:type"] = "S03OLCEFR"
    # adding a new variable using short_names
    olci_l1['measurements/image/oa03_radiance'] = EOVariable('oa03_radiance' , data = data, dims = ('rows','columns'))
    olci_l1

| **Setting EOProduct short_names**

EOProduct short_names can be set either by setting the product_type or by providing a custom dictionary.
Once the EOP.short_names are computed, this also updates the "short_name" attribute of each EOVariable.

The product_type can be set at the creation of the EOProduct.

.. jupyter-execute::

    from eopf.product import EOProduct
    eop = EOProduct("ex_short_names", product_type="S03NATL0_")
    eop.short_names

The product_type can be set anytime after the creation of the EOProduct.

.. jupyter-execute::

    eop = EOProduct("ex_short_names")
    eop.short_names
    eop.product_type = "S03NATL0_"
    eop.short_names

The user can provide a custom dictionary of short_names.

.. jupyter-execute::

    eop = EOProduct("ex_short_names")
    eop["group1/variable1"] = EOVariable("var1")
    eop["group2/variable2"] = EOVariable("var2")
    eop["group1/group3/variable3"] = EOVariable("var3")
    eop.tree()

At this point, no short_names exist

.. jupyter-execute::

    eop.short_names

Set the short_names with custom dictionary

.. jupyter-execute::

    eop.short_names = {
        "v1": "group1/variable1",
        "v2": "group2/variable2",
        "v3": "group1/group3/variable3"
    }
    eop.short_names

Use changed short_names to access an EOVariable

.. jupyter-execute::

    eop.v1

The short_name attribute of each EOVariable is automatically updated/created when setting EOProduct short_names

.. jupyter-execute::

    eop.v1.attrs["short_name"]



| **Global Attributes**

An EOProduct can have attributes, exactly as for EOVariable and EOGroup, and they can easily be
defined in a similar way as the "product:type" attribute defined before via the attributes dictionary.

.. jupyter-execute::

    # The OLCI L1 EFR product is supported by eopf-cpm,
    olci_l1.attrs["product:type"] = "S03OLCEFR"
    olci_l1.attrs["bbox"] = [52.455, 3.16201, 39.5462, 23.1664]
    olci_l1.attrs["id"] = olci_l1.name.split('.zarr')[0]
    olci_l1

One can also retrieve the processing history in the attributes of the SAFE product using:

.. jupyter-execute::

    path_to_safe  = os.path.join(os.getcwd(), 'docs', \
    'source', '_data', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3')

    with EOSafeStore(url=path_to_safe).open(
        mode=OpeningMode.OPEN
    ) as st:
        new_eoproduct = st.load('S3B_OL_2_LFR_product')
        print(new_eoproduct.attrs['processing_history'])

Writing an EOProduct
--------------------
One can write an EOProduct in Zarr, NetCDF, CoG or in the SAFE legacy format. However there are some limitations :

+----------------------+------------------------------------------------------------------------------------------------------+
| Storage Format       | Known limitations                                                                                    |
+----------------------+------------------------------------------------------------------------------------------------------+
| Zarr                 | Output format is not 100% compatible with zarr libraries due to multiple folders hierarchy           |
+----------------------+------------------------------------------------------------------------------------------------------+
| NetCDF               | TBD                                                                                                  |
+----------------------+------------------------------------------------------------------------------------------------------+
| COG                  | TBD                                                                                                  |
+----------------------+------------------------------------------------------------------------------------------------------+
| SAFE original        | Best-effort back-conversion, some formats are not possible, might have missing information           |
+----------------------+------------------------------------------------------------------------------------------------------+

|br| **EOProduct writing**

eopf-cpm provides the writing of an EOProduct on disk storage to a specific format (``netcdf``, ``cog``,...) by using the associated store
(``EONetCDFStore``, ``EOCoGStore``,...). When an EOProduct is written on disk storage, it is compressed in a certain way in order to
limit the amount of memory consumed (the compression can be different according to the chosen format for writing the data).

Then, when one wants to open/load again the written product, the latter is decompressed, and a ``scaling and masking`` process
is applied to recover the original uncompressed data. Please consult the :ref:`scale_mask` section to have more details on how this process works.


To have an example of how to write an EOProduct, please consult section ``Write a new product on disk (zarr format)`` of the
:ref:`start-with-code` page.

.. _Common data model: https://docs.unidata.ucar.edu/netcdf-c/current/netcdf_data_model.html
.. _SDE JupyterHub environment: https://jhub.eopf.copernicus.eu/hub/user-redirect/lab/tree/shared/cpm/notebooks/eoproduct.ipynb
.. _CDM: https://docs.unidata.ucar.edu/netcdf-java/5.3/userguide/common_data_model_overview.html

.. |br| raw:: html

      <br>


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

Here is an exemple of a valid EOProduct :

.. jupyter-execute::

    import dask
    from eopf.product.eo_validation import ValidationMode
    from eopf.product import eo_product_validation
    product = EOProduct("product_name")

    for group in product.MANDATORY_FIELD:
        product[group] = EOGroup(group)
        product[group]["image/b01"] = EOVariable(
            data=dask.array.random.randint(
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
    print(product.is_valid(validation_mode=ValidationMode.STAC|ValidationMode.STRUCTURE))
    assert product.is_valid(validation_mode=ValidationMode.STAC|ValidationMode.STRUCTURE)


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
This model folder can be overloaded using the EOConfiguration parameter ``model__folder``.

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
