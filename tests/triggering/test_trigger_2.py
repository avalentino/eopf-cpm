import os
import shutil
import pytest
from eopf.triggering.runner import EORunner

@pytest.mark.integration
@pytest.mark.need_files
@pytest.mark.parametrize("trigger_class", [EORunner])
@pytest.mark.parametrize(
    "payload",
    [ 
        {
            'workflow': [
                {
                    'name': 'convert_datatree_using_zarr', 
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
                        'path': 'tests/triggering/data/sample.zarr', 
                        'store_type': 'zarr', 
                        'store_params': {}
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
                'tests/triggering/data/config_datatree_safe.json',
            ]
        }
    ]
)
def test_runner_datatree_conversion_using_zarr(trigger_class, payload):
    if os.path.exists('tests/triggering/data/output.zarr'):
        shutil.rmtree('tests/triggering/data/output.zarr')
    try:
        trigger_class.run(payload)
    except Exception as e:
        print(e)
        assert False
    assert os.path.exists('tests/triggering/data/output.zarr')
    shutil.rmtree('tests/triggering/data/output.zarr')


@pytest.mark.integration
@pytest.mark.need_files
@pytest.mark.parametrize("trigger_class", [EORunner])
@pytest.mark.parametrize(
    "payload",
    [ 
        {
            'workflow': [
                {
                    'name': 'convert_datatree_using_zarr', 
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
                        'path': 'tests/triggering/data/sample.zarr', 
                        'store_type': 'zarr', 
                        'store_params': {}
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
                'tests/triggering/data/config_datatree_eozarrstore.json',
            ]
        }
    ]
)
def test_runner_datatree_conversion_using_zarr(trigger_class, payload):
    if os.path.exists('tests/triggering/data/output.zarr'):
        shutil.rmtree('tests/triggering/data/output.zarr')
    try:

        trigger_class.run(payload)
    except Exception as e:
        print(e)
        assert False
    assert os.path.exists('tests/triggering/data/output.zarr')
    shutil.rmtree('tests/triggering/data/output.zarr')

@pytest.mark.integration
@pytest.mark.need_files
@pytest.mark.parametrize("trigger_class", [EORunner])
@pytest.mark.parametrize(
    "payload",
    [ 
        {
            'workflow': [
                {
                    'name': 'convert_datatree_using_safe', 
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
                        'path': 'tests/triggering/data/S2A_MSIL1C_20220101T120511_N0500_R066_T29UNB_20240503T074658.SAFE', 
                        'store_type': 'safe', 
                        'store_params': {}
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
                'tests/triggering/data/config_datatree_safe.json'
            ]
        }
    ]
)
def test_runner_datatree_conversion_using_safe(trigger_class, payload):
    if os.path.exists('tests/triggering/data/output.zarr'):
        shutil.rmtree('tests/triggering/data/output.zarr')
    try:
        trigger_class.run(payload)
    except Exception as e:
        print(e)
        assert False
    assert os.path.exists('tests/triggering/data/output.zarr')
    shutil.rmtree('tests/triggering/data/output.zarr')
