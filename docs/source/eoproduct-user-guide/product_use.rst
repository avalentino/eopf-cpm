.. _product_use:

How to use a DataTree EOProduct ?
=================================

.. spelling:word-list::

    meteo


Firstly, import the necessary libraries:

.. jupyter-execute::


    import numpy as np
    import os
    from pathlib import Path
    from eopf.config import EOConfiguration
    from eopf import open_datatree
    from eopf.common.opening import OpeningMode
    from xarray import DataTree, DataArray

    test_data_folder = (Path(os.getcwd()) / "tests" / "ut" / "data" ).absolute()
    print(test_data_folder)
    conf = EOConfiguration()
    conf.load_file(str(test_data_folder / "config" / "eopf.toml"))

.. hint::

    The user can have a first overview on how to use an DataTree DataTree with the :ref:`start-with-code` section.




Presented below are the main V3 usage patterns, starting with the
simple high-level workflow and moving to more advanced details only when
needed.


Open a product
------------------------

An external product is a product that is not yet stored as an Xarray
DataTree compatible format (zarr, netcdf etc).
For example it can be a SAFE product. Most users should start with ``open_datatree`` and let CPM resolve the reader automatically.
Force ``engine=...`` only when you need to override the default choice in the same Xarray spirit.

| **Product opening**

.. code-block::

    from eopf import open_datatree
    from eopf.store.reader_registry import EOReaderRegistry
    # List available readers:
    print(f"Available readers: {EOReaderRegistry.available()}")
    # Open a product
    input_product = "<somewhere>/S2A_MSIL1C_20220314T092031_N0400_R093_T35VPH_20220314T093837.SAFE"
    eoproduct_l1c = open_datatree(input_product)
    eoproduct_l1c


Open an existing DataTree
-------------------------

The same function is used for products already stored in a CPM-friendly
format such as Zarr:

.. code-block::

    # Set the name of the DataTree
    input_product_id = 'S1A_S3_RAW__0SDV_20230103T171935_20230103T172005_046622_059673_0753'

    # Take a SAFE product as example
    path_to_product = "/path/to/S1A_S3_RAW__0SDV_20230103T171935_20230103T172005_046622_059673_0753.SAFE"

    # Open the SAFE data as a DataTree product
    input_product = open_datatree(path_to_product)
    input_product

SAFE products are read into an in-memory ``DataTree``. The returned tree is
not backed by a Zarr group, so code processing SAFE reader results must not
assume that Zarr-backed accessors such as ``get_zarr_group()`` are available.

For Zarr products, reading defaults to ``chunks={}`` when Dask is available,
preserving the chunking stored in the product. Without Dask, the default is
``chunks=None``, which uses non-Dask backend arrays. Explicit read options
override the defaults. To use xarray's automatic chunking mode, pass
``chunks="auto"`` (requires Dask):

.. code-block:: python

    input_product = open_datatree("/path/to/product.zarr", chunks="auto")


Create an OLCI L1 EFR DataTree DataTree from scratch
------------------------------------------------------

Creating a DataTree DataTree is very simple, just instantiate the DataTree class and add the groups and
subgroups that form the structure of the product, then fill these groups with variables.

Let's create an example of an OLCI L1 product with the same top-level structure shown before.

| **DataTree instance**

.. jupyter-execute::

    # Create a DataTree
    # give a name to the DataTree to be created , the only mandatory field.
    name = "S3OLCEFR_20221005T144345_0119_073_247_LN1_O_NR"
    # Strict parameters create the requested groups such as "measurements"
    olci_l1 = DataTree(name = "some_name")
    # Change the name
    olci_l1.name = name
    olci_l1

| **Add Groups**

.. jupyter-execute::

    # Create a top-level group (this is most of the time not necessary, because when adding variables,
    # intermediate needed groups will be created if missing) only do this if a custom group is wanted
    olci_l1['quality'] = DataTree()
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
    olci_l1["measurements/image/oa01_radiance"] = DataArray(name="oa01_radiance", data = data, attrs = attrs,dims=dims)
    oa01_radiance = olci_l1["measurements/image/oa01_radiance"]
    oa01_radiance


| **DataArray chunking**

Dask uses chunks of data to split the workload among workers. The chunk size is then used to define the size of the chunks.

.. hint::
    If no chunk size has been specified while creating the variable then the Dask default one is used.

.. jupyter-execute::

    # Set the variable's chunksize to be used while storing the product
    chunks = (200,1024)
    oa01_radiance.chunk(chunks)
    oa01_radiance


| **DataArray coordinates**

DataArray coordinates are directly tied to the underlying xarray dataset. One can manually assign the coordinates using assign_coords

.. jupyter-execute::

    # add some coordinate variables to be associated to the newly created oa01_radiance variable
    nx, ny = (1024,1024)
    lon = np.linspace(0, 90, nx)
    lat = np.linspace(0, 70, ny)
    lon, lat = np.meshgrid(lon, lat)

    # create a new variable with the same shape as oa01_radiance but with different dimensions names
    olci_l1["measurements/image/oa02_radiance"] = DataArray(name="oa02_radiance", data = data, attrs = attrs)
    oa02_radiance = olci_l1["measurements/image/oa02_radiance"]
    # check it by exploring the olci_l1 product tree
    olci_l1


.. jupyter-execute::

    # assign the right dimensions names to the oa02_radiance variable
    oa02_radiance = oa02_radiance.swap_dims(dict(zip(oa02_radiance.dims, ('rows','columns'))))
    oa02_radiance




| **Add/Retrieve DataArrays using short_names**

The eopf-cpm framework has a short-name mechanism managed by the
``tree.cpm`` accessor.

In CPM V3, short names are:

- an explicit accessor-level registry
- independent from ``product_type``
- not automatically synchronized with DataTree variables
- resolved only through ``tree.cpm.get_item(...)``

This means that short names are a CPM convenience layer on top of the
DataTree, not a native xarray or DataTree feature.

.. jupyter-execute::

    # Add a variable, then define a short-name registry explicitly
    olci_l1['measurements/image/oa03_radiance'] = DataArray(name='oa03_radiance' , data = data, dims = ('rows','columns'))
    olci_l1.cpm.short_names = {
        "OA03": "measurements/image/oa03_radiance",
    }
    olci_l1.cpm.get_item("OA03")
    olci_l1

**Setting DataTree short_names**

Short names are managed independently from ``product_type`` contrary to
V2. Once ``tree.cpm.short_names`` is defined, you can use
``tree.cpm.get_item(...)`` to resolve aliases to full DataTree paths.

The important rule is that the accessor registry is explicit. If you want
to keep short names in variable metadata, or rebuild the registry from
variable metadata, you must call the dedicated helper methods yourself.

The user can provide a custom dictionary of short names.

.. jupyter-execute::

    eop = DataTree(name="ex_short_names")
    eop["group1/variable1"] = DataArray(name="var1")
    eop["group2/variable2"] = DataArray(name="var2")
    eop["group1/group3/variable3"] = DataArray(name="var3")
    eop

At this point, no short_names exist

.. jupyter-execute::

    eop.cpm.short_names

Set the short_names with custom dictionary

.. jupyter-execute::

    eop.cpm.short_names = {
        "v1": "group1/variable1",
        "v2": "group2/variable2",
        "v3": "group1/group3/variable3"
    }
    eop.cpm.short_names

Use the accessor registry to resolve a DataArray

.. jupyter-execute::

    eop.cpm.get_item("v1")

If you want the registry to be written back to variables as
``attrs["short_name"]``, do it explicitly:

.. jupyter-execute::

    eop.cpm.write_short_names_to_variables()
    eop.cpm.get_item("v1").attrs["short_name"]

If variables already contain ``short_name`` attributes, you can rebuild
the registry from the tree:

.. jupyter-execute::

    eop2 = DataTree(name="ex_short_names_from_attrs")
    eop2["group1/variable1"] = DataArray(name="var1", attrs={"short_name": "v1"})
    eop2["group2/variable2"] = DataArray(name="var2", attrs={"short_name": "v2"})
    eop2.cpm.rebuild_short_names_from_tree()
    eop2.cpm.short_names

If you already have a registry and only want to add or refresh
tree-defined short names without clearing the existing entries, use:

.. jupyter-execute::

    eop2.cpm.short_names = {"existing": "group1/variable1"}
    eop2.cpm.merge_short_names_from_tree()
    eop2.cpm.short_names

If you already have an EOPF mapping repository, you can also retrieve
short names from the selected mapping and assign them to the product:

.. jupyter-execute::

    from pathlib import Path
    from eopf.store.mapping_manager import EOPFMappingManager, get_short_names_from_mappings

    mapping_manager = EOPFMappingManager(mapping_path=Path("eopf/store/mapping"))
    mapping_short_names = get_short_names_from_mappings(
        mapping_manager=mapping_manager,
        product_type="S02MSIL2A",
        processing_version="1.0.0",
    )
    eop2.cpm.short_names = mapping_short_names
    list(eop2.cpm.short_names.items())[:2]

If you also want STAC assets aligned with the current short-name
registry, populate them explicitly:

.. jupyter-execute::

    from eopf.product.product_stac_convention import StacProductConvention

    StacProductConvention.populate_assets_with_shortnames(eop2, eop2.cpm.short_names)
    StacProductConvention.assets(eop2)

**Setting processing version and software list**

The processing version can be updated through the
active product convention. With the default STAC convention, product
processing versions use semantic versioning. Processing software
provenance is STAC-specific and should be updated through
``StacProductConvention`` when the product uses STAC discovery metadata:

.. jupyter-execute::

    eop.cpm.processing_version = "1.0.0"
    StacProductConvention.add_processing_software_entry(eop,"myprocessor","IPF_002.71")


You can also retrieve the official versions of PFSD/CPM to put in the software list:

.. jupyter-execute::

    from eopf.product import versioning

    version_entry = versioning.get_version_info("S03NATL0_","1.0.0")
    version_entry

Then add it to the product:

.. jupyter-execute::

    StacProductConvention.add_version_entry(eop,version_entry)
    StacProductConvention.processing_software(eop)

To add the current CPM version:

.. jupyter-execute::

    StacProductConvention.add_cpm_software_entry(eop)
    StacProductConvention.processing_software(eop)


**Registering a new product type and version**

The versions of the various product types are stored in
``eopf/product/versioning`` as YAML tables.
However, these are the official and CPM integrated versions.

If you are working on new format you can use `EOConfiguration["versioning__alt_folder"]` to provide an additional
folder to look for version files.

When the format is mature enought with all the needed element : Specific PSFD, Model file, maybe EOQC checklist, you can
ask to register it officialy as CPM available product definition.



| **Global Attributes**

A DataTree can have attributes exactly like a Dataset or DataArray, but
for CPM-specific metadata you should prefer the ``tree.cpm`` accessor
when a helper exists.

.. jupyter-execute::

    olci_l1.cpm.product_type = "S03OLCEFR"
    olci_l1.attrs["bbox"] = [52.455, 3.16201, 39.5462, 23.1664]
    olci_l1.attrs["id"] = olci_l1.name.split('.zarr')[0]
    olci_l1

One can also retrieve the processing history in the attributes of the SAFE product using:

.. jupyter-execute::

    path_to_safe  = os.path.join(os.getcwd(), 'docs', \
    'source', '_data', 'S3B_OL_2_LFR____20230724T155519_20230724T155538_20230725T103722_0019_082_097_1080_PS2_O_NT_002.SEN3')

    new_eoproduct = open_datatree(path_to_safe)
    print(str(new_eoproduct.attrs['processing_history'])[:128] + "...")

Writing a DataTree
--------------------
One can write a DataTree in Zarr and, depending on the available
writers, in other supported formats. However there are some limitations:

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

**DataTree writing**

eopf-cpm provides ``write_datatree`` and helper methods such as
``tree.cpm.to_zarr()``. The selected writer applies CPM defaults for
encoding and storage options on top of xarray behavior.


To have an example of how to write an DataTree, please consult section ``Write a new product on disk (zarr format)`` of the
:ref:`start-with-code` page.

.. _Common data model: https://docs.unidata.ucar.edu/netcdf-c/current/netcdf_data_model.html
.. _SDE JupyterHub environment: https://jhub.eopf.copernicus.eu/hub/user-redirect/lab/tree/shared/cpm/notebooks/eoproduct.ipynb
.. _CDM: https://docs.unidata.ucar.edu/netcdf-java/5.3/userguide/common_data_model_overview.html
