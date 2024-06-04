from eopf.product.s3_bucket.toolkit._utils import fix_url
import pytest


@pytest.mark.unit
def test_fix_url():
    assert fix_url("test.txt") == "file://test.txt"
    assert fix_url("/d/test.txt") == "file:///d/test.txt"
    assert fix_url("D:\\test.txt") == "file://D:\\test.txt"
    assert fix_url("s3://test") == "s3://test"
    assert fix_url("s3://") == "s3://"
    assert fix_url("://test") == "file://test"
    assert fix_url("://") == "file://"
    assert fix_url("zip::s3://") == "zip::s3://"
    assert fix_url("s3::zip://") == "zip::s3://"
    assert fix_url("s3://test.zip") == "zip::s3://test.zip"
