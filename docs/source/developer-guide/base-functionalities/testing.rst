Testing
========

For testing purposes we mainly rely on the `Pytest <https://docs.pytest.org/en/7.4.x/>`_ library to develop and run. All tests can be found on the *EOPF-CPM/tests* folder.
The tests are logically divided into unit and integration tests.

Prerequisites
-------------

Some of the tests require some input data to be provided. 


To run the tests, you first need to download test data from the 'cpm-input' s3 bucket. Apply the following steps:

* To download data, we use the toom 'rclone' that needs to be configured. If not already installed, install rclone in your
  virtual environment using the command::
    
    pip install rclone

  Then, open the rclone configuration file *~/.config/rclone/rclone.conf*. Then paste the following paragraph at the end of the file:

    [common] 
    type = s3 
    provide = Other 
    env_auth = false 
    access_key_id =  YOUR_ACCESS_KEY_ID
    secret_access_key = YOUR_SECRET_ACCESS_KEY
    endpoint = https://s3.sbg.perf.cloud.ovh.net 
    acl = private 
    region = sbg 
    location_constraint = sbg 
  
  You have to provide a 'the access_key_id' and 'secret_access_key'. If you don't have these keys, ask them to the eopf-cpm 
  developement team. Once your *rclone.conf* file is configured, download the test data with the following command:
    
    rclone sync common:common/???????? /path/to/your/local/data/folder

* In order to properly discover these input data, one needs to specify its location via the $TEST_DATA_FOLDER environment variable.
  Otherwise, the tests requiring input data will generate an error indicating that the input data is not supplied and therefore cannot 
  be launched. To export this environment variable, run the following command:
  
    export TEST_DATA_FOLDER=/tmp/wrk/eopf-cpm/data/


Unit tests
----------

Unit tests have the role of testing individual functionalities of the EOPF-CPM.
For each module of the EOPF-CPM you will find a file `test_<module_name>.py`` or a folder `<module_name>` under the *tests* folder.
For example, the tests for the module logging are located in the test_log.py file.

To run tests for an entire module one has to run, via bash, the following command: `python -m pytest test_<module_name>.py`; e.g.

.. code:: bash

    python -m pytest test_log.py

To run an entire test one has to run the following command, via bash: python -m pytest `test_<module_name>.py::<test_name>`; e.g.

.. code:: bash

    python -m pytest test_log.py::test_correct_init

To run a test by filtering on its parameters the following command can be used, via bash: `python -m pytest test_<module_name>.py::<test_name> -k "<filters>"`; e.g.

.. code:: bash

    python -m pytest test_product_store.py::test_guess_read_format -k "EOZarrStore"

Note that unit tests are automatically run by the CI upon events such as: merge request, develop/main integration.

Integration tests
-----------------
Integration tests have the role of testing multiple functionalities of the EOPF-CPM during one test.

Currently all integration tests refer to format conversions from legacy formats (SAFE/SEN3) to new EO formats (EOCog, EOZarr, EONetCDF, EOProduct).
and can be found under test_safe_store_mappings.py file. Hence, all tests could be run via pytest.
Although the integration tests can be run via pytest, we recommend using the **run_integration_tests.sh**, from the tests folder, as it simplifies testing procedures.

We strove to make testing as simple as possible the following issues have introduced some complexity:

1. pytest and Dask library do not get along to well, i.e. some tests required and enormous amount of RAM to be used while converting products within a pytest test,
i.e., 500 GB RAM for an input product of ~2GB. Hence, for some EO products, e.g. S1 L1 GRDH, we have to make the conversion before the actual test can be run.

2. some converted products do not contain the exact same information as the initial product.
This is the case of Sentinel 2 L1C and L2A product conversions from EOZarr format to legacy SAFE, as the EOZarr format does not capture every information from the initial legacy SAFE product.
Thus, we test that the output product of the EOPF-CPM is a valid subset of the initial input product.

3. upon converting from EOZarr to SAFE we need as input an EOZarr, which can only be obtained by first running a conversion from initial SAFE to EOZarr.
Hence, prior to running the test we have to make such conversions.

By running *run_integration_tests.sh*, via bash, all of the above are taken care by the script. Do run the scripts while being located in the tests folder.
The script will run all integration tests and make sure that all prerequisites are met and the correct testing functions are used.
The script will output to STDOUT brief tests' results; while verbose output for each will be written in individual files under test_results folder.
