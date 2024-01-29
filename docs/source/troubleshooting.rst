.. _troubleshooting:

#############################
EOPF CPM troubleshooting page
#############################

Common errors:

If the configuration file has missing configuration parameters

ERROR tests/s3_olci_l2/test_olci_l2_processor.py::test_olci_l2_processor - eopf.exceptions.errors.MissingConfigurationParameterError:
Missing configuration parameter load in files [], availables : ['accessors__memmap__packet_cache_size', 'processor_name',
'baseline_name', producer...



---------------- Comment Alexandru

- Rename: frequently asked question
- Don't use correct store: ex: legacy with zarr -> open with safe store
- Miss: reading s3 data: put s3: in front
- Put the write openingMode when writing an EOProduct

- Always to update




Part 1
======


Part 2
======


Part 3
======
