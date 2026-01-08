.. _datatree_compatibility:


EOProduct <-> Datatree compatibility
=========================================

Even thought EOProducts are backed up by xarray DataArray inside EOVariable they have some differences regarding Xarray
ecosystem including xarray Datatrees `Xarray datatree`_


EOProduct -> Datatree
~~~~~~~~~~~~~~~~~~~~~~

When converting an EOProduct to a datatree you loose the additional capabilities of EOProduct such as scaling and masking
:ref:`scale_mask` or shortnames :ref:`product_use`.


The conversion is done :

1 - TopLevel EOProduct becomes a DataTree with (name=EOProduct.name, attrs=EOProduct.attrs)

2 - Each sub EOGroup will be a DataTree attached to its parent, recursively going through the hierarchy.
    - No attributes is allowed on EOProduct groups so they will not be attached to the DataTree

3 - For each EOVariable : internal xarray DataArray pointers `eovariable.data` will be assigned to the corresponding group DataTree
    - Output xarray DataArray attributes will be :
      .. code-block::

        out_xarray_attrs = eovariable.data.attrs.update(eovariable.attrs)

.. jupyter-execute::

   from eopf.product import EOGroup, EOProduct, EOVariable
   import dask

   product = EOProduct.init_product("test")
   product.attrs.setdefault("stac_discovery", {}).setdefault("properties", {})["product:type"] = "FAKEONE"
   product["measurements/radiance/oa01_radiance"] = EOVariable(data=dask.array.ones((1000, 1000), (250, 250)) * 2048, dims=("x","y"))
   product["measurements/radiance/oa01_radiance"].assign_coords( x=("x", range(1000)),y=("y", range(1000)))
   product["measurements/radiance/oa01_radiance"].attrs["long_name"] = "example1"
   product["measurements/radiance/oa01_radiance"].attrs["short_name"] = "oa01_radiance"
   product["measurements/radiance/oa01_radiance"].attrs["dtype"] = "example1"
   product["measurements/radiance/oa02_radiance"] = EOVariable(data=dask.array.ones((1000, 1000), (250, 250)) * 2048, dims=("lat","lon"))
   product["measurements/radiance/oa02_radiance"].assign_coords( lat=("lat", range(1000)),lon=("lon", range(1000)))
   product["measurements/radiance/oa02_radiance"].attrs["long_name"] = "example1"
   product["measurements/radiance/oa02_radiance"].attrs["short_name"] = "oa02_radiance"
   product["measurements/radiance/oa02_radiance"].attrs["dtype"] = "example1"
   product["measurements/empty_group/empty"] = EOVariable(data=dask.array.ones((10, 10), (10, 10)) * 2048, dims=("x","y"))
   product["measurements/empty_group/empty"].assign_coords( x=("x", range(10)),y=("y", range(10)))
   product["measurements/empty_group/empty"].attrs["long_name"] = "example1"
   product["measurements/empty_group/empty"].attrs["short_name"] = "example1"
   product["measurements/empty_group/empty"].attrs["dtype"] = "example1"

   product.short_names = {
        "oa01_radiance": "measurements/radiance/oa01_radiance",
        "oa02_radiance": "measurements/radiance/oa02_radiance",
   }
   product.attrs["other_metadata"].update(
       {
           "radiance_coeff": 2.03,
           "absolute_orbit_number": 12,
           "datatake_type": "INS-NOBS",
       },
   )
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
            "processing:version": "1.1",
            "processing:datetime": "2022-06-14T13:57:37Z",
            "processing:facility": "ESA S3MPC",
            "processing:software": {"Sentinel-1 IPF": "002.71"},
            "processing:level": "L2",
            "providers": [{"name": "S3MPC", "roles": ["processor"]}, {"name": "ACRI-ST", "roles": ["producer"]}],
        },
        "links": [{"rel": "self", "href": "./.zattrs.json", "type": "application/json"}],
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
                "time": "2022-06-14T13:10:43.459284Z",
                "inputs": ["SXX_L0.SAFE"],
                "outputs": ["SXX_L1-1.SAFE"],
                "adfs": ["ADF_L1.SAFE"],
            },
            {
                "processor": "L1.2 processor",
                "version": "2.2",
                "facility": "ESA-ESRIN",
                "time": "2022-06-14T13:15:43.459284Z",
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
   product

Convert to datatree:

.. jupyter-execute::

   dtree = product.to_datatree()
   dtree

Additionally, EOProduct support things that are not allowed in DataTree. Such as different dimensions for data variables that share a common path.


.. jupyter-execute::

   product["measurements/emptytwo"] = EOVariable(data=dask.array.ones((10, 10), (10, 10)) * 2048, dims=("x","y"))
   product["measurements/emptytwo"].assign_coords( x=("x", range(10)),y=("y", range(10)))
   product["measurements/emptytwo"].attrs["long_name"] = "example1"
   product["measurements/emptytwo"].attrs["short_name"] = "example1"
   product["measurements/emptytwo"].attrs["dtype"] = "example1"
   try:
       dtree = product.to_datatree()
   except ValueError as e:
       print(e)
   del product["measurements/emptytwo"]



Datatree -> EOProduct
~~~~~~~~~~~~~~~~~~~~~~

You can promote a DataTree to an EOProduct to enable EOProduct features.


The conversion is done :

1 - The top level DataTree becomes the EOProduct:
    - EOProduct attrs will be directly the top level DataTree attrs
2 - Sub DataTrees will becomes EOGroup, recursively:
    - EOGroup attributes will be the sub DataTree attribute
3 - Datatree variables will become EOVariables:
    - EOVariable attributes will be the DataTree DataArray attributes
    - Coordinates Variables of the DataTree will be dropped as in EOProduct we assign directly the coordinates to the EOVariable


.. jupyter-execute::

    from xarray import DataTree, DataArray

    product_dtree = DataTree(name="test")
    product_dtree.product_type = "FAKEONE"
    product_dtree["measurements"] = DataTree(name="measurements")
    product_dtree["measurements/radiance"] = DataTree(name="radiance")
    product_dtree["measurements/radiance/oa01_radiance"] = DataArray(dask.array.ones((1000, 1000), (250, 250)) * 2048, dims=("x","y"))
    product_dtree["measurements/radiance/oa01_radiance"] = (
    product_dtree["measurements/radiance/oa01_radiance"]
        .assign_coords(x=("x", range(1000)),
                       y=("y", range(1000)))
    )
    product_dtree["measurements/radiance/oa01_radiance"].attrs["long_name"] = "example1"
    product_dtree["measurements/radiance/oa01_radiance"].attrs["short_name"] = "oa01_radiance"
    product_dtree["measurements/radiance/oa01_radiance"].attrs["dtype"] = "example1"
    product_dtree["measurements/radiance/oa02_radiance"] = DataArray(dask.array.ones((1000, 1000), (250, 250)) * 2048, dims=("x","y"))
    product_dtree["measurements/radiance/oa02_radiance"] = (
    product_dtree["measurements/radiance/oa02_radiance"]
        .assign_coords(x=("x", range(1000)),
                       y=("y", range(1000)))
    )
    product_dtree["measurements/radiance/oa02_radiance"].attrs["long_name"] = "example1"
    product_dtree["measurements/radiance/oa02_radiance"].attrs["short_name"] = "oa02_radiance"
    product_dtree["measurements/radiance/oa02_radiance"].attrs["dtype"] = "example1"
    product_dtree["measurements/empty_group/empty"] = DataArray(dask.array.ones((10, 10), (10, 10)) * 2048, dims=("x","y"))
    product_dtree["measurements/empty_group/empty"] = (
        product_dtree["measurements/empty_group/empty"]
            .assign_coords(x=("x", range(10)),
                           y=("y", range(10)))
        )
    product_dtree["measurements/empty_group/empty"].attrs["long_name"] = "example1"
    product_dtree["measurements/empty_group/empty"].attrs["short_name"] = "example1"
    product_dtree["measurements/empty_group/empty"].attrs["dtype"] = "example1"

    product_dtree.attrs["other_metadata"] = {
        "radiance_coeff": 2.03,
        "absolute_orbit_number": 12,
        "datatake_type": "INS-NOBS",
        "eopf_category": "eoproduct",
    }
    product_dtree.attrs["stac_discovery"] = {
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
            "processing:version": "1.1",
            "processing:datetime": "2022-06-14T13:57:37Z",
            "processing:facility": "ESA S3MPC",
            "processing:software": {"Sentinel-1 IPF": "002.71"},
            "processing:level": "L2",
            "providers": [{"name": "S3MPC", "roles": ["processor"]}, {"name": "ACRI-ST", "roles": ["producer"]}],
        },
        "links": [{"rel": "self", "href": "./.zattrs.json", "type": "application/json"}],
        "assets": {},
    }

    product_dtree.attrs["other_metadata"]["integration_time"] = {}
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
        product_dtree.attrs["other_metadata"]["integration_time"][b] = 1.30

    product_dtree.attrs["processing_history"] = {
        "Level-1 Product": [
            {
                "processor": "L1.1 processor",
                "version": "2.2",
                "facility": "ESA-ESRIN",
                "time": "2022-06-14T13:10:43.459284Z",
                "inputs": ["SXX_L0.SAFE"],
                "outputs": ["SXX_L1-1.SAFE"],
                "adfs": ["ADF_L1.SAFE"],
            },
            {
                "processor": "L1.2 processor",
                "version": "2.2",
                "facility": "ESA-ESRIN",
                "time": "2022-06-14T13:15:43.459284Z",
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
    product_dtree


Convert to EOProduct:

.. jupyter-execute::

    product_converted = EOProduct.from_datatree(product_dtree)
    product_converted


After conversion shortnames will be extracted from the `shortname` attributes on variables:

.. jupyter-execute::

   product_converted.short_names



Loading a Zarr EOProduct as DataTree
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

It is possible to load a Zarr EOProduct as DataTree. For sure you will not have the EOProduct capabilities such
as shortnames and specific scale and mask mechanism. It will still do the standard xarray scaling and masking.

.. jupyter-execute::

    from eopf.store.zarr import EOZarrStore
    import os

    url = os.path.join(os.getcwd(),"docs/source/_data/S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.zarr")
    zs = EOZarrStore(url, mask_and_scale=True)

    product = zs.load()
    # Remove the history as it is really really long ...
    product.attrs["other_metadata"].pop("history",None)
    product


And the datatree counterpart:


.. jupyter-execute::

   from eopf.common.dtree_utils import open_datatree
   from eopf import AnyPath

   url = os.path.join(os.getcwd(),"docs/source/_data/S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.zarr")
   product_load_dtree = open_datatree(product_anypath=AnyPath(url), product_id="test")
   # Remove the history as it is really really long ...
   product_load_dtree.attrs["other_metadata"].pop("history",None)
   product_load_dtree


Datatree -> EOProduct Validity
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~


If the datatree follows the EOProduct rules the converted EOProduct will be valid according to the PSDS rules :ref:`psdf`

.. jupyter-execute::

   from eopf.product.eo_validation import ValidationMode
   from eopf.product.eo_product_validation import is_valid_product

   assert product_converted.is_valid(ValidationMode.STRUCTURE)





.. _Xarray datatree: https://docs.xarray.dev/en/latest/generated/xarray.DataTree.html
