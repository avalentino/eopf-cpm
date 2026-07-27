#
# Copyright 2026 CS - SOPRA STERIA
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Processing-unit execution helpers for triggering workflows."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from eopf.computing.types import MappingAuxiliary, MappingDataType
from eopf.exceptions.errors import TriggerInvalidWorkflow
from eopf.product.datatree_validation import ValidationMode

if TYPE_CHECKING:
    from eopf.triggering.workflow_output import WorkflowOutputManager
    from eopf.triggering.workflow_plan import WorkFlowUnitDescription

logger = logging.getLogger(__name__)


class WorkflowProcessingUnitRunner:
    """Resolve inputs for and execute one workflow processing unit."""

    def run(
        self,
        *,
        available_adfs: MappingAuxiliary,
        output_manager: WorkflowOutputManager,
        unit_description: WorkFlowUnitDescription,
        validate: bool,
        validation_mode: ValidationMode,
    ) -> MappingDataType:
        """Run one processing unit and validate the output contract.

        Parameters
        ----------
        available_adfs
            ADFs declared by the workflow input section.
        output_manager
            Runtime product state used to resolve direct and store-backed inputs.
        unit_description
            Processing-unit declaration from the prepared workflow plan.
        validate
            Whether runtime product validation is globally enabled.
        validation_mode
            Validation mode passed to ``run_validating`` when validation is active.

        Returns
        -------
        MappingDataType
            Mapping of processing-unit output names to produced data values.
        """
        unit_adfs, unit_inputs = self._get_processing_unit_inputs(
            available_adfs,
            output_manager,
            unit_description,
        )
        logger.debug(
            f"RUN {unit_description.processing_unit.identifier} with input {unit_inputs.keys()}, "
            f"adf {unit_adfs.keys()} and parameters {unit_description.parameters}",
        )
        if not validate or not unit_description.validate:
            unit_outputs = unit_description.processing_unit.run(
                inputs=unit_inputs,
                adfs=unit_adfs,
                mode=unit_description.mode,
                **unit_description.parameters,
            )
        else:
            unit_outputs = unit_description.processing_unit.run_validating(
                inputs=unit_inputs,
                adfs=unit_adfs,
                validation_mode=validation_mode,
                mode=unit_description.mode,
                **unit_description.parameters,
            )
        if not isinstance(unit_outputs, dict):
            raise TriggerInvalidWorkflow(f"ProcessingUnit {unit_description.identifier} has not output a dict")
        return unit_outputs

    def _get_processing_unit_inputs(
        self,
        available_adfs: MappingAuxiliary,
        output_manager: WorkflowOutputManager,
        unit_description: WorkFlowUnitDescription,
    ) -> tuple[MappingAuxiliary, MappingDataType]:
        """Resolve product and ADF mappings for a processing-unit invocation."""
        unit_inputs = {}
        for prod_name, prod_id in unit_description.inputs.items():
            logger.debug(f"Requesting : {prod_id}")
            try:
                unit_inputs[prod_name] = output_manager.resolve_product_input(prod_id)
            except KeyError as e:
                if prod_name in unit_description.processing_unit.get_mandatory_input_list(
                    **unit_description.parameters,
                ):
                    raise TriggerInvalidWorkflow(
                        f"Missing input in pointers list : {e} for ProcessingUnit {unit_description.identifier}",
                    ) from e

        unit_adfs = {}
        for adf_name, adf_id in unit_description.adfs.items():
            try:
                unit_adfs[adf_name] = available_adfs[adf_id]
            except KeyError as e:
                if adf_id in unit_description.processing_unit.get_mandatory_adf_list(**unit_description.parameters):
                    raise TriggerInvalidWorkflow(
                        f"Missing input adf in payload : {e} for ProcessingUnit {unit_description.identifier}",
                    ) from e
        return unit_adfs, unit_inputs
