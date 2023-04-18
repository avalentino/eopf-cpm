import warnings
from abc import ABC, abstractmethod
from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Union

import lxml.etree
import numpy
from pandas import Timedelta, to_datetime
from pytz import UTC

from eopf.exceptions import FormattingError

from .utils import detect_pole_or_antemeridian, poly_coords_parsing, split_poly

if TYPE_CHECKING:  # pragma: no cover
    from eopf.product.core import EOVariable


class EOAbstractFormatter(ABC):
    """Abstract formatter representation"""

    @property
    @abstractmethod
    def name(self) -> str:
        """Set the name of the formatter, for registering it"""
        raise NotImplementedError()

    @abstractmethod
    def format(self, input: Any) -> Any:
        """Function that returns the formatted input"""
        raise NotImplementedError()

    def reverse_format(self, input: Any) -> Any:
        """Function that returns the reverse of the formatted input"""
        return input


class ToStr(EOAbstractFormatter):
    """Formatter for string conversion"""

    # docstr-coverage: inherited
    name = "to_str"

    # docstr-coverage: inherited
    def format(self, input: Any) -> str:
        """Convert input to string

        Parameters
        ----------
        input: Any

        Returns
        ----------
        str:
            String representation of the input

        Raises
        ----------
        FormattingError
            When formatting can not be carried out
        """
        try:
            return str(input)
        except Exception as e:
            raise FormattingError(f"{e}")


class ToFloat(EOAbstractFormatter):
    """Formatter for float conversion"""

    # docstr-coverage: inherited
    name = "to_float"

    def format(self, input: Any) -> float:
        """Convert input to float

        Parameters
        ----------
        input: Any

        Returns
        ----------
        float:
            Float representation of the input

        Raises
        ----------
        FormattingError
            When formatting can not be carried out
        """
        try:
            return float(input)
        except Exception as e:
            raise FormattingError(f"{e}")


class ToInt(EOAbstractFormatter):
    """Formatter for int conversion"""

    # docstr-coverage: inherited
    name = "to_int"

    def format(self, input: Any) -> Union[int, float]:
        """Convert input to int

        Parameters
        ----------
        input: Any

        Returns
        ----------
        int:
            Integer representation of the input

        Raises
        ----------
        FormattingError
            When formatting can not be carried out
        """
        try:
            if input == "N/A":
                return numpy.NAN
            return int(input)
        except Exception as e:
            raise FormattingError(f"{e}")


class ToBool(EOAbstractFormatter):
    """Formatter for bool conversion"""

    # docstr-coverage: inherited
    name = "to_bool"

    def format(self, input: Any) -> bool:
        """Convert input to boolean

        Parameters
        ----------
        input: Any

        Returns
        ----------
        bool:
            Boolean representation of the input

        Raises
        ----------
        FormattingError
            When formatting can not be carried out
        """
        try:
            return bool(input)
        except Exception as e:
            raise FormattingError(f"{e}")


class ToUNIXTimeSLSTRL1(EOAbstractFormatter):
    """Formatter for unix time conversion for SLSTR L1 ANX_time and calibration_time variables"""

    # docstr-coverage: inherited
    name = "to_unix_time"

    def format(self, input: Any) -> "EOVariable":
        """Convert input to unix time

        Parameters
        ----------
        input: Any

        Returns
        ----------
        eov: EOVariable
            EOVariable with the data converted to unix time

        Raises
        ----------
        FormattingError
            When formatting can not be carried out
        """
        from eopf.product.core import EOVariable

        try:
            # compute the start and end time
            start = to_datetime(datetime.fromtimestamp(0, tz=UTC))
            end = to_datetime(input[:], utc=True)

            # compute and convert the time difference into microseconds
            time_delta = numpy.array(numpy.int64((end - start) // Timedelta("1microsecond")))

            # create coresponding attributes
            attributes = input.attrs.copy()
            attributes["unit"] = f"microseconds since {start.strftime('%Y-%m-%dT%H:%M:%S.%fZ')}"
            attributes["standard_name"] = "time"
            if input.name == "ANX_time":
                attributes["long_name"] = "Time of ascending node crossing in UTC"
            elif input.name == "calibration_time":
                attributes["long_name"] = "Time of calibration in UTC"

            # create an EOVariable and return it
            eov: EOVariable = EOVariable(data=time_delta, attrs=attributes)
            return eov
        except Exception as e:
            raise FormattingError(f"{e}") from e

    def reverse_format(self, input: Any) -> "EOVariable":
        from eopf.product.core import EOVariable

        date_sec = float(input.data[0] / 1000000.0)
        # datetime get very confused by dask arrays, and think they're int, so cast it to python type.
        date = datetime.fromtimestamp(date_sec, tz=UTC)
        eov = EOVariable(data=numpy.array([date.strftime("%Y-%m-%dT%H:%M:%S.%fZ")]), attrs=input.attrs)
        return eov


class ToISO8601(EOAbstractFormatter):
    """Formatter for ISO8601 (time) conversion"""

    # docstr-coverage: inherited
    name = "to_ISO8601"

    def format(self, input: str) -> str:
        """Convert time to ISO8601 standard, E.g: 20220506T072719 -> 2022-05-06T07:27:19Z

        Parameters
        ----------
        input: str
            xpath

        Returns
        ----------
        date_string: strftime (string-like time format)
            String containing date converted to ISO standard.

        Raises
        ----------
        FormattingError
            When formatting can not be carried out
        """
        try:
            dt_obj = datetime.strptime(input, "%Y%m%dT%H%M%S")
            date_string = dt_obj.strftime("%Y-%m-%dT%H:%M:%SZ")
            return date_string
        except ValueError:
            raise FormattingError(f"Input {input} cannot be converted to ISO standard.")


class ToBbox(EOAbstractFormatter):
    """Formatter for computing coordinates of a polygon bounding box"""

    # docstr-coverage: inherited
    name = "to_bbox"

    # docstr-coverage: inherited
    def format(self, input: Any) -> List[float]:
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
        import ast

        # when reconverting back to safe the input can be directly evaluated as a list
        try:
            aux = ast.literal_eval(input)
            max_lon = max(aux, key=lambda x: x[0])[0]  # Return tuple with biggest value on index 0
            min_lon = min(aux, key=lambda x: x[0])[0]  # Return tuple with smallest value on index 0
            max_lat = max(aux, key=lambda x: x[1])[1]  # Return tuple with biggest value on index 1
            min_lat = min(aux, key=lambda x: x[1])[1]  # Return tuple with smallest value on index 1
            return [max_lon, min_lat, min_lon, max_lat]  # Order to be reviewed
        except (ValueError, SyntaxError):
            pass

        # when converting from safe we need to parse the input
        try:
            poly_coords = poly_coords_parsing(a_string=input)
            # Maybe use to_geojson to get coordiates
            max_lon = max(poly_coords, key=lambda x: x[0])[0]  # Return tuple with biggest value on index 0
            min_lon = min(poly_coords, key=lambda x: x[0])[0]  # Return tuple with smallest value on index 0
            max_lat = max(poly_coords, key=lambda x: x[1])[1]  # Return tuple with biggest value on index 1
            min_lat = min(poly_coords, key=lambda x: x[1])[1]  # Return tuple with smallest value on index 1
            return [max_lon, min_lat, min_lon, max_lat]  # Order to be reviewed
        except Exception as e:
            raise FormattingError(f"{e}")


class ToGeoJson(EOAbstractFormatter):
    """Formatter for converting polygon coordinates to geoJson format"""

    # docstr-coverage: inherited
    name = "to_geoJson"

    # docstr-coverage: inherited
    def format(self, input: Any) -> Dict[str, Union[List[Any], str]]:
        """Computes a polygon / multipolygon coordinates in geoJson format,
        from xml acquired coordinates

        Parameters
        ----------
        input: str

        Returns
        ----------
        List[List[float]]:
            Returns a list of lists(tuples) containing a pair (latitude, longitude) for each point of a polygon.

        Raises
        ----------
        FormattingError
            When formatting can not be carried out
        """
        import ast

        # when reconverting back to safe the input can be directly evaluated as a list
        try:
            return dict(type="Polygon", coordinates=[ast.literal_eval(input)])
        except (ValueError, SyntaxError):
            pass

        # when converting from safe we need to parse the input
        try:
            poly_coords_str = input
            poly_coords = poly_coords_parsing(poly_coords_str)
            # If polygon coordinates crosses any pole or antemeridian, split the polygon in a mulitpolygon
            if detect_pole_or_antemeridian(poly_coords):
                return dict(type="MultiPolygon", coordinates=split_poly(poly_coords))
            # Otherwise, just return computed coordinates
            return dict(type="Polygon", coordinates=[poly_coords])
        except Exception as e:
            raise FormattingError(f"{e}")


class ToImageSize(EOAbstractFormatter):
    """Silent Formatter used to read medata files"""

    # docstr-coverage: inherited
    name = "to_imageSize"

    def format(self, input: Any) -> Any:
        """Silent formatter, used only for parsing the path
        logic is present in stac_mapper method of XMLManifestAccessor

        Parameters
        ----------
        input: Any
            input

        Returns
        ----------
        Any:
            Returns the input
        """
        return input


class Text(EOAbstractFormatter):
    """Silent Formatter used to read medata files"""

    # docstr-coverage: inherited
    name = "Text"

    def format(self, input: Any) -> Any:
        """Silent formatter, used only for parsing the path
        logic is present in stac_mapper method of XMLManifestAccessor

        Parameters
        ----------
        input: Any
            input

        Returns
        ----------
        Any:
            Returns the input
        """
        return input


class IsOptional(EOAbstractFormatter):
    name = "is_optional"

    def format(self, input: Any) -> Any:
        """Silent formatter, used only for parsing the path
        logic is present in stac_mapper method of XMLManifestAccessor

        Parameters
        ----------
        input: Any
            input

        Returns
        ----------
        Any:
            Returns "Not found"
        """
        return "N/A"


class ToBands(EOAbstractFormatter):
    name = "to_bands"

    def format(self, xpath_input: List[lxml.etree._Element]) -> List[int]:
        bands_set = set()
        for element in xpath_input:
            band_id = int(element.attrib["bandId"])
            bands_set.add(band_id)
        return sorted(bands_set)


class ToDetectors(EOAbstractFormatter):
    name = "to_detectors"

    def format(self, xpath_input: List[lxml.etree._Element]) -> List[int]:
        detectors_set = set()
        for element in xpath_input:
            detector_id = int(element.attrib["detectorId"])
            detectors_set.add(detector_id)

        return sorted(detectors_set)


class ToMean(EOAbstractFormatter):
    name = "to_mean"

    def format(self, xpath_input: List[lxml.etree._Element]) -> Any:
        return numpy.mean([float(element.text) for element in xpath_input])


class ToList(EOAbstractFormatter):
    name = "to_list"

    def format(self, xpath_input: List[lxml.etree._Element]) -> Any:
        return [float(element.text) for element in xpath_input]


class ToListStr(EOAbstractFormatter):
    name = "to_list_str"

    def format(self, xpath_input: List[lxml.etree._Element]) -> Any:
        return [element for element in xpath_input]


class ToProcessingHistory(EOAbstractFormatter):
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
                            raise KeyError("too many inputs with identical role " + role + " for " + output)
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


class ToSlicedGeoJson(EOAbstractFormatter):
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


class ToSlicedBbox(EOAbstractFormatter):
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


class ToNanom(EOAbstractFormatter):
    """Formatter for float conversion"""

    # docstr-coverage: inherited
    name = "to_microm_from_nanom"

    def format(self, input: Any) -> float:
        """Convert input to float

        Parameters
        ----------
        input: Any

        Returns
        ----------
        float:
            Float representation of the input

        Raises
        ----------
        FormattingError
            When formatting can not be carried out
        """
        try:
            return float(input) * 1000
        except Exception as e:
            raise FormattingError(f"{e}")
