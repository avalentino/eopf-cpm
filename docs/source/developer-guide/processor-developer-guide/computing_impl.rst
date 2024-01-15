.. _computing_impl:


How to develop new processor based on CPM
=========================================

EOPF-CPM provide abstract classes to help users to write algorithm with EO Object
(:py:class:`~eopf.product.eo_product.EOProduct`, :py:class:`~eopf.product.eo_group.EOGroup`, :py:class:`~eopf.product.eo_variable.EOVariable`).


Concepts
--------

We introduce distinct concept, step and unit, that are used in different processing level.

* :py:class:`~eopf.computing.abstract.EOProcessingStep`: provide a simple interface to write low level algorithm to work with :py:class:`~numpy.ndarray`
* :py:class:`~eopf.computing.abstract.EOProcessingUnit`: are related to product level to create partial and/or complete product
by using one or multiple :py:class:`~eopf.computing.abstract.EOProcessingStep`. Output product validity can also be performed at the same time.



Generic Abstract EOProcessingStep
---------------------------------

This interfaces is meant to be used to implement algorithms working on one or any numpy arrays in input and provide one output.
These algorithm should not be tied to dask and should be able to be executed in standalone without any additional context.

The apply signature is meant to be compatible with the map_block and map_overlap functions of dask for easier integration if needed
but some algorithms might not be dask compatible by essence.

If an overlap is needed it is the caller that is in charge of defining it and to provides the informations of the overlap in the arguments (kwargs)

Generic Abstract EOProcessingUnit
---------------------------------

This interfaces is in charge of taking one/multiple EOProduct in input and generate an updated version in output.

To do so it can use one or many EOProcessingStep implementing specific algorithms.

The EOProcessingUnit can make use of Dask to orchestrate the computation but it is not mandatory, it is up to the
developer choices and aims.
But please note that the input EOProduct will contains Dask Arrays as variables and a compute call is needed to get it
in numpy array.


Examples
--------

Examples of processors are available in those projects:

* `S3 OLCI L2 processor example`_
* `S2 MSI L1 processor example`_

.. _S3 OLCI L2 processor example: https://proc-examples.pages.eopf.copernicus.eu/s3-olci-l2-example/
.. _S2 MSI L1 processor example: https://gitlab.eopf.copernicus.eu/proc-examples/s2-msi-l1-example
