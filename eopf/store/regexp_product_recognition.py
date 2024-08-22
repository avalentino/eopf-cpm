from eopf.store.product_recognition_factory import EOPFProductRecognitionFactory
from abc import abstractmethod
import re


class EOProductRecognition:
    def __init__():
        pass
    
    @abstractmethod
    def apply_recognition():
        """
        Function that should contain the code for a mapping to recognize a given input product
        """

@EOPFProductRecognitionFactory.register_recognition_function("regexp_recognition")
class EORegexpProductRecognition(EOProductRecognition):
    def __init__():
        pass
    
    def apply_recognition(product_path):
        """
        Example function that checks if the product name matches a filename pattern
        """
        filename_pattern = "S3._OL_1_EFR.*SEN3|S03OLCEFR.*"
        return re.match(filename_pattern, product_path) is not None