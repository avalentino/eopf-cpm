import os.path
from pathlib import Path
from typing import Any, Optional

import dask
import numpy as np
import pytest

from eopf import EOContainer, EOProduct
from eopf.common.file_utils import load_json_file
from eopf.computing import MappingAuxiliary, MappingDataType
from eopf.computing.abstract import EOProcessingUnit
from eopf.computing.validation import (
    AdfRegexSpec,
    AdfSpec,
    DataTypeModel,
    EOProcessingModel,
    ModeConfig,
    ParameterSpec,
    get_model_from_params,
    validate_run_parameters,
)
from eopf.product.eo_container_validation import EOContainerModel
from eopf.product.eo_product_validation import EOProductModel, EOVariableModel
from eopf.product.eo_validation import AttributeModel, ValidationMode


@pytest.fixture
def computing_model():
    return EOProcessingModel(
        available_modes=["fast", "accurate"],
        default_mode="fast",
        modes_config={
            "fast": ModeConfig(
                inputs={
                    "in1": DataTypeModel(
                        type="product",
                        spec=EOProductModel(
                            variables={"/measurements/radiance/oa01_radiance": EOVariableModel()},
                            attrs={"stac_discovery/properties": AttributeModel()},
                        ),
                    ),
                },
                outputs={
                    "out": DataTypeModel(
                        type="product",
                        spec=EOProductModel(
                            variables={"/measurements/radiance/oa022_radiance": EOVariableModel()},
                            attrs={"stac_discovery/properties": AttributeModel()},
                        ),
                    ),
                },
                adfs={
                    "machin.*": AdfRegexSpec(spec=AdfSpec()),
                },
                parameters={"chunk": ParameterSpec()},
            ),
            "accurate": ModeConfig(
                inputs={"in1": DataTypeModel(type="container", spec=EOContainerModel())},
                outputs={},
                adfs={},
            ),
        },
    )


@pytest.mark.unit
def test_computing_validation_create(OUTPUT_DIR, computing_model):
    Path(os.path.join(OUTPUT_DIR, "computing")).mkdir(exist_ok=True)
    filepath = Path(os.path.join(OUTPUT_DIR, "computing", "computing.json"))
    with filepath.open("w+") as f:
        f.write(computing_model.model_dump_json(indent=4, exclude_unset=True))
    data = load_json_file(filepath)
    loaded = EOProcessingModel(**data)
    assert loaded


@pytest.mark.unit
def test_computing_validation_validate(computing_model, fake_quality_product):
    validate_run_parameters(
        computing_model,
        {"in1": fake_quality_product},
        mode="fast",
        adfs={"machin1": "expo"},
        validate_model=True,
        chunk="test",
    )


@pytest.mark.unit
def test_computing_validation_invalid(computing_model, fake_quality_product):
    with pytest.raises(ValueError):
        validate_run_parameters(
            computing_model,
            {"in3": fake_quality_product},
            mode="fast",
            adfs={"machin1": "expo"},
            validate_model=True,
            chunk="test",
        )


####################################
# ProcessingUnit validation part
####################################


class ValidationProcessor(EOProcessingUnit):
    PROCESSOR_NAME = "ComputingValidation"
    PROCESSOR_VERSION = "1.0.0"

    def run(
        self,
        inputs: MappingDataType,
        adfs: Optional[MappingAuxiliary] = None,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> MappingDataType:
        values = list(inputs["in1"])
        print("in1 values:", values)
        return {"out986": values[0]}


@pytest.fixture
def valid_product():
    product = EOProduct.init_product("test")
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
        "properties": {"collection": "004.06.00"},
    }
    product["measurements/radiance/oa01_radiance"] = (
        dask.array.random.random((1000, 1000), (250, 250)).astype(np.float32) * 2048
    ).astype(np.float32)
    product["measurements/radiance/oa01_radiance"].attrs["long_name"] = "truc"
    product["measurements/radiance/oa01_radiance"].attrs["short_name"] = "truc"
    product["measurements/radiance/oa01_radiance"].attrs["dtype"] = "truc"
    return product


@pytest.mark.unit
def test_computing_validation_processor(valid_product):
    proc = ValidationProcessor()

    output = proc.run_validating(
        inputs={"in1": [valid_product for p in range(0, 5)], "in2": EOContainer(type="S011S12131", name="testC")},
        adfs={"machin_S2B": "test"},
        mode="definitus",
        chunk=124,
        validation_mode=ValidationMode.STRUCTURE,
    )
    assert output is not None


@pytest.mark.unit
def test_computing_validation_processor_failed(valid_product):
    """
    Bad input ; container expected
    Parameters
    ----------
    valid_product

    Returns
    -------

    """
    proc = ValidationProcessor()

    with pytest.raises(TypeError):
        output = proc.run_validating(
            inputs={"in1": (valid_product for p in range(0, 5)), "in2": valid_product},
            adfs={"machin_S2B": "test"},
            mode="definitus",
            chunk=124,
            validation_mode=ValidationMode.STRUCTURE,
        )
        assert output


@pytest.mark.unit
def test_model_from_param(valid_product, OUTPUT_DIR):
    computing_model = get_model_from_params(
        inputs={"in1": [valid_product for p in range(0, 5)], "in2": EOContainer(type="S011S12131", name="testC")},
        adfs={"machin_S2B": "test"},
        mode="definitus",
        chunk=124,
        validation_mode=ValidationMode.STRUCTURE,
    )
    Path(os.path.join(OUTPUT_DIR, "computing")).mkdir(exist_ok=True)
    filepath = Path(os.path.join(OUTPUT_DIR, "computing", "computing_from_param.json"))
    with filepath.open("w+") as f:
        f.write(computing_model.model_dump_json(indent=4, exclude_unset=True))
