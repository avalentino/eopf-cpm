import warnings
from typing import Any, List

import lxml.etree
import numpy

from eopf.exceptions import FormattingError

from .abstract import EOAbstractXMLFormatter
from .utils import poly_coords_parsing


class ToBands(EOAbstractXMLFormatter):
    name = "to_bands"

    def format(self, xpath_input: List[lxml.etree._Element]) -> List[int]:
        bands_set = set()
        for element in xpath_input:
            band_id = int(element.attrib["bandId"])
            bands_set.add(band_id)
        return sorted(bands_set)


class ToDetectors(EOAbstractXMLFormatter):
    name = "to_detectors"

    def format(self, xpath_input: List[lxml.etree._Element]) -> List[int]:
        detectors_set = set()
        for element in xpath_input:
            detector_id = int(element.attrib["detectorId"])
            detectors_set.add(detector_id)

        return sorted(detectors_set)


class ToMean(EOAbstractXMLFormatter):
    name = "to_mean"

    def format(self, xpath_input: List[lxml.etree._Element]) -> Any:
        return numpy.mean([float(element.text) for element in xpath_input])


class ToList(EOAbstractXMLFormatter):
    name = "to_list"

    def format(self, xpath_input: List[lxml.etree._Element]) -> Any:
        return [float(element.text) for element in xpath_input]


class ToListStr(EOAbstractXMLFormatter):
    name = "to_list_str"

    def format(self, xpath_input: List[lxml.etree._Element]) -> Any:
        return [element for element in xpath_input]


class ToProcessingHistory(EOAbstractXMLFormatter):
    # docstr-coverage: inherited
    name = "to_processing_history"

    def get_attr(self, node: Any, path: str) -> Any:
        try:
            childs = node.xpath(path, namespaces=self.namespaces)
        except lxml.etree.XPathEvalError:
            childs = []
            warnings.warn("The product history is probaly missing namespaces.")
        if len(childs) > 0:
            return str(childs[0])
        else:
            return None

    def transform(self, output: Any, output_role: Any, node: Any, accu: Any) -> str:
        if node is not None:
            processor = self.get_attr(node, f"{self.safe_namespace}:facility/{self.safe_namespace}:software/@name")
            version = self.get_attr(node, f"{self.safe_namespace}:facility/{self.safe_namespace}:software/@version")
            facility_name = self.get_attr(node, f"{self.safe_namespace}:facility/@name")
            facility_organisation = self.get_attr(node, f"{self.safe_namespace}:facility/@organisation")
            processing_time = self.get_attr(node, "@stop")
            inputs: Any = dict()
            try:
                childs = node.xpath(f"{self.safe_namespace}:resource", namespaces=self.namespaces)
            except lxml.etree.XPathEvalError:
                childs = []
                warnings.warn("The product history is probaly missing namespaces.")
            for child in childs:
                role = self.get_attr(child, "@role")
                input = self.transform(
                    self.get_attr(child, "@name"),
                    self.get_attr(child, "@role"),
                    child.xpath(f"{self.safe_namespace}:processing", namespaces=self.namespaces)[0]
                    if len(child.xpath(f"{self.safe_namespace}:processing", namespaces=self.namespaces)) > 0
                    else None,
                    accu,
                )
                if input == "":
                    continue
                if role in inputs:
                    inputs[role + "1"] = inputs.pop(role)
                    inputs[role + "2"] = input
                elif role + "1" in inputs:
                    for i in range(3, 999):
                        if not role + str(i) in inputs:
                            inputs[role + str(i)] = input
                            break
                        if i > 997:
                            raise FormattingError("too many inputs with identical role " + role + " for " + output)
                else:
                    inputs[role] = input
            record = dict()
            record["type"] = output_role
            record["processor"] = processor
            if version:
                record["version"] = version
            if facility_name and facility_organisation:
                record["processingCentre"] = facility_name + ", " + facility_organisation
            if processing_time:
                record["processingTime"] = processing_time
            if len(inputs) > 0:
                record["inputs"] = inputs
            record["output"] = output
            accu.append(record)
        else:
            pass
        return output

    def format(self, packed_data) -> Any:  # type: ignore
        """

        Parameters
        ----------
        input: Any
            input

        Returns
        ----------
        Any:
            Returns the input
        """
        xml_node, self.namespaces, product_name, safe_namespace, url = packed_data
        self.safe_namespace = "sentinel-safe" if safe_namespace is None else safe_namespace
        accu: List[Any] = list()

        # determine the product level based on the url of the product
        level = ""
        if url is not None:
            import re

            # Sentinels 1, 2, 3 regexes to retrieve the level
            sentinels_rex = [
                r"S1[ABCD]_.{2}_.{4}_(\d).{3}_.*",
                r"S2[ABCD]_MSI(\w{3})_.*",
                r"S3[ABCD]_\w{2}_(.)_.*",
            ]
            i = 0
            while level == "" and i < len(sentinels_rex):
                match = re.search(sentinels_rex[i], url)
                if match and match[1]:
                    if match[1][0] != "L":
                        level = "L" + match[1]
                    else:
                        level = match[1]
                else:
                    # in case of no match proceed to the following regex
                    i += 1

        self.transform(
            product_name,
            level,
            xml_node,
            accu,
        )
        return accu


class ToSlicedGeoJson(EOAbstractXMLFormatter):
    name = "to_sliced_geoJson"

    def format(self, xpath_input: List[lxml.etree._Element]) -> Any:
        # when reconverting back to safe the input can be directly evaluated as a list
        coordinates_list, *_ = xpath_input
        if len(coordinates_list) > 1:  # Handle multiple coordinates splits
            ful_coordinates_list = []
            for coordinate in coordinates_list:
                # frame, footprint, coordinates
                _, _, coordinate = coordinate.getiterator()
                ful_coordinates_list.append(poly_coords_parsing(coordinate.text))
            return ful_coordinates_list
        else:  # Reverse conversion case, where coordinates are already formatted.
            _, _, coordinate = coordinates_list[0].getiterator()
            import ast

            return ast.literal_eval(coordinate.text)


class ToSlicedBbox(EOAbstractXMLFormatter):
    """Formatter for computing coordinates of a polygon bounding box"""

    # docstr-coverage: inherited
    name = "to_sliced_bbox"

    # docstr-coverage: inherited
    def format(self, xpath_input: Any) -> List[List[float]]:
        """Computes coordinates of a polygon bounding box

        Parameters
        ----------
        path: str
            xpath

        Returns
        ----------
        List[float]:
            Returns a list with coordinates, longitude, latitude for SW/NE points

        Raises
        ----------
        FormattingError
            When formatting can not be carried out
        """
        # when reconverting back to safe the input can be directly evaluated as a list
        # when converting from safe we need to parse the input
        coordinates_list, *_ = xpath_input
        if len(coordinates_list) > 1:
            ful_coordinates_list = []
            for coordinate in coordinates_list:
                # frame, footprint, coordinates
                _, _, coordinate = coordinate.getiterator()
                ful_coordinates_list.append(poly_coords_parsing(coordinate.text))
            # Remove STAC-coordinates nesting, and flatten list
            ful_coordinates_list = [item for sublist in ful_coordinates_list for item in sublist]
        else:
            _, _, coordinate = coordinates_list[0].getiterator()
            import ast

            coordinate = ast.literal_eval(coordinate.text)
            ful_coordinates_list = [item for sublist in coordinate for item in sublist]
        max_lon = max(ful_coordinates_list, key=lambda x: x[0])[0]  # Return tuple with biggest value on index 0
        min_lon = min(ful_coordinates_list, key=lambda x: x[0])[0]  # Return tuple with smallest value on index 0
        max_lat = max(ful_coordinates_list, key=lambda x: x[1])[1]  # Return tuple with biggest value on index 1
        min_lat = min(ful_coordinates_list, key=lambda x: x[1])[1]  # Return tuple with smallest value on index 1
        return [max_lon, min_lat, min_lon, max_lat]  # Order to be reviewed


class ToBoolInt(EOAbstractXMLFormatter):
    """Formatter for converting a string to an integer representation of bool"""

    # docstr-coverage: inherited
    name = "to_bool_int"

    def format(self, xpath_input: Any) -> int:

        low_input = xpath_input[0].lower()
        if low_input in ["true"]:
            return 1
        else:
            return 0
