.. _filtering:


######################
Filtering an EOProduct
######################

.. Sphinx is not very found of directives and code blocks in the tables.
.. The "misspelled" variables are therefore listed in this section.

.. spelling:word-list::

    bbox
    eovar
    geo
    loc


The subset functionality of eopf-cpm allows you to create a new product, group or variable that corresponds to a part of the original one.
For example, if a product contains images/grid variables, a subset of this product can correspond to a selection of a specific zone
on these images (that will be defined with a bounding box), you can also create a subset product containing only certain variables
of the original product,...

To help users to retrieve a subset of :py:class:`~eopf.product.eo_product.EOProduct`, :py:class:`~eopf.product.eo_group.EOGroup`
and :py:class:`~eopf.product.eo_variable.EOVariable`, a standardized mechanism is provided using the ``subset`` function call.


**Important note :** Due to the uncertain nature of the subset product according to the potentials criteria the initial
`product_type` is not copied from the source to the subset product. Thus it will not have the short_names by default.
You are free to set the `product_type` of the subset eoproduct if you know its nature.


.. list-table::
   :widths: 20 20 20 20 20
   :header-rows: 1

   * - Dimension lookup
     - Index lookup
     - ``EOProduct`` syntax
     - ``EOGroup`` syntax
     - ``EOVariable`` syntax
   * - Positional
     - By integer
     - not available
     - not available
     - eovar[:, 0]
   * - Positional
     - By label
     - not available
     - not available
     - eovar.loc[:, "IA"]
   * - Positional
     - By Region
     - product.subset(region=(min_x, min_y, width, height))
     - product.subset(region=(min_x, min_y, width, height))
     - eovar.subset(region=(min_x, min_y, width, height))


:py:class:`~eopf.product.eo_product.EOProduct` is a hierarchy of :py:class:`~eopf.product.eo_group.EOGroup` and :py:class:`~eopf.product.eo_variable.EOVariable`.
In many cases it can be useful to extract a subpart of an EOProduct by providing a bounding box or a geographic region.
For that, you can use the :py:meth:`~eopf.product.eo_product.EOProduct.subset` method.

.. jupyter-execute::

    from eopf.product.conveniences import init_product
    from eopf.product import *
    import numpy as np
    product = init_product("product")

    for i in map(lambda x: f"{x:02d}", range(20)):
        product[f"measurements/image/{i}"] = EOVariable(i, data=np.random.sample(size=(20, 20)), dims=("rows", "columns"), attrs={"coordinates": "lat lon"})
    product.coordinates["lat"] = EOVariable(data=[range(20), range(20)], dims=("rows", "columns"))
    product.coordinates["lon"] = EOVariable(data=[range(20), range(20)], dims=("rows", "columns"))

    product.subset(region=(0, 3, 11, 5))

| :py:meth:`~eopf.product.eo_product.EOProduct.subset` can also be used to select only specific variables:

.. jupyter-execute::

    product.subset(region=(0, 3, 11, 5), variables=[f"/measurements/image/{i:02d}" for i in range(0,10, 2)])

| It is possible to give a geo region instead of a bbox region:

.. jupyter-execute::

    product.subset(geo_region=(12.2, 11.5, 0.3, 0.3))
