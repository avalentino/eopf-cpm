.. _temporary_folder:

Temporary folder handling
===============================

In some cases you need a temporary folder in your processing unit to store intermediate results.
The class :py:class:`~eopf.common.temp_utils.EOTemporaryFolder` provides a temporary folder that will subsist along all
the execution. It can also be checked if this folder is reachable from the dask workers to share data between dask jobs.

  .. jupyter-execute::

    from eopf import EOConfiguration
    from eopf.common.temp_utils import EOTemporaryFolder
    from eopf.dask_utils import dask_helpers

    # Setup the parameters
    EOConfiguration()["temporary__folder"] = "/tmp"
    # Set the s3 secret name to use from secrets in case of
    # s3 path for example f"s3://cpm-output/test_s3_temp_dir"
    # Not used in this example
    # EOConfiguration()["temporary__folder_s3_secret"] = "common"
    # Get a temporary folder to work in
    # It will be automatically deleted at the end of execution
    temp_dir = EOTemporaryFolder().get()
    # Test if the folder is reachable from worker,
    # in case no distributed client is set just test if exist locally
    if not dask_helpers.is_worker_reachable(temp_dir):
      raise KeyError(f"Folder {temp_dir} is not reachable from the workers")
    # Do some stuff on the temp_dir
    new_file = temp_dir / "testfile.txt"
    new_file.touch()
    new_dir = temp_dir / "testfolder"
    new_dir.mkdir()
    # Request a sub uuid4 folder
    new_uuid_temp = EOTemporaryFolder().get_uuid_subfolder()
    # Manually clear the Temporary folder if needed, a garbage call might be needed
    # Else it will be automatically done
    EOTemporaryFolder.clear()
