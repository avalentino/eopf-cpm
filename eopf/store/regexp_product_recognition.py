from eopf.store.product_recognition_factory import EOPFProductRecognitionFactory
from eopf.store.product_recognition import EOProductRecognition
from abc import abstractmethod
import re


class EORegexpProductRecognition(EOProductRecognition):
    def __init__(self):
        pass
    
    @EOPFProductRecognitionFactory.register_recognition_function("regexp_recognition")
    def apply_recognition(product_path):
        """
        Example function that checks if the product name matches a filename pattern
        """
        print("Test inside recognition function !!!")
        filename_pattern = "S3._OL_0_EFR.*SEN3|S03OLCEFR.*"
        product_name = product_path.path.split("/")[-1]
        return re.match(filename_pattern, product_name) is not None