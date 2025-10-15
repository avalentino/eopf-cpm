import os.path
from pathlib import Path

import pytest

from eopf.common.file_utils import load_json_file
from eopf.computing.validation import (
    EOProcessingModel,
    ModeConfig,
    DataTypeModel,
    AdfRegexSpec,
    AdfSpec,
    validate_run_parameters,
    ParameterSpec,
)
from eopf.product.eo_container_validation import EOContainerModel
from eopf.product.eo_product_validation import EOProductModel, EOVariableModel
from eopf.product.eo_validation import AttributeModel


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
                    )
                },
                outputs={},
                adfs={
                    "machin.*": AdfRegexSpec(spec=AdfSpec()),
                },
                parameters={"chunk": ParameterSpec()},
            ),
            "accurate": ModeConfig(
                inputs={"in1": DataTypeModel(type="container", spec=EOContainerModel())}, outputs={}, adfs={}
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
