from eopf.triggering.runner import EORunner
import os

os.environ["S3_KEY"] = "minioadmin"
os.environ["S3_SECRET"] = "minioadmin"
os.environ["S3_URL"] = "http://localhost:9000"
os.environ["S3_REGION"] = ""

yaml_file = {
    'workflow': [
        {
            'name': 'example_processor_1', 
            'module': 'tests.computing.test_dummy', 
            'processing_unit': 'TestDummyProcessor', 
            'inputs': {'isps': 'sample'}, 
            'outputs': {'isps': 'output'}
        }
    ], 
    'I/O': {
        'input_products': [
            {
                'id': 'sample', 
                'path': 's3://test/sample.zarr', 
                'store_type': 'zarr', 
                'store_params': {
                    "storage_options" : {
                        "key" : os.environ.get("S3_KEY"),
                        "secret": os.environ.get("S3_SECRET"),
                        "client_kwargs": { "endpoint_url":  os.environ.get("S3_URL"), "region_name": os.environ.get("S3_REGION")}
                    }
                }
            }
        ],
        'output_products': [
            {
                'id': 'output', 
                'path': 'tests/triggering/data/output.zarr', 
                'type': 'filename', 
                'store_type': 'zarr', 
                'store_params': {}
            }
        ]
    }, 
    'config': [
        'tests/triggering/data/config_datatree_eozarrstore.json'
    ]
}
EORunner.run(yaml_file)