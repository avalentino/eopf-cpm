import pytest

from eopf.product.s3_bucket.toolkit.api import S3BucketCredentials
from eopf.product.s3_bucket.toolkit.exceptions import (
    CredentialTargetNotSupportedError,
    S3BucketCredentialNotFoundError,
)

ENV_VARIABLES = [
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_DEFAULT_REGION",
    "AWS_ENDPOINT_URL",
    "AWS_SHARED_CREDENTIALS_FILE",
    "AWS_CONFIG_FILE",
    "S3_KEY",
    "S3_SECRET",
    "S3_URL",
    "S3_REGION",
    "AWS_PROFILE",
    "S3_SECRETS_FILE",
    "SENTINEL_CONFIG_FILE",
    "SENTINEL_PROFILE",
]
SAMPLE_KEY = "a0a0a0a0a0a0a0a0a0a0a0a0a0a0a0a0"
SAMPLE_SECRET = "b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0"
SAMPLE_ENDPOINT = "https://s3.sbg.perf.cloud.ovh.net"
SAMPLE_REGION = "sbg"

SAMPLE_CREDENTIALS = S3BucketCredentials(
    key=SAMPLE_KEY,
    secret=SAMPLE_SECRET,
    endpoint_url=SAMPLE_ENDPOINT,
    region_name=SAMPLE_REGION,
)

fsspec_kwargs = {
    "protocol": "s3",
    "key": SAMPLE_KEY,
    "secret": SAMPLE_SECRET,
    "client_kwargs": {"endpoint_url": SAMPLE_ENDPOINT, "region_name": SAMPLE_REGION},
}

zarr_open_kwargs = {
    "storage_options": {
        "s3": {
            "key": SAMPLE_KEY,
            "secret": SAMPLE_SECRET,
            "client_kwargs": {"endpoint_url": SAMPLE_ENDPOINT, "region_name": SAMPLE_REGION},
        },
    },
}


@pytest.mark.unit
def test_models_credentials_ctor() -> None:

    assert SAMPLE_CREDENTIALS.key == SAMPLE_KEY
    assert SAMPLE_CREDENTIALS.secret == SAMPLE_SECRET
    assert SAMPLE_CREDENTIALS.endpoint_url == SAMPLE_ENDPOINT
    assert SAMPLE_CREDENTIALS.region_name == SAMPLE_REGION


@pytest.mark.unit
def test_models_credentials_equality() -> None:

    cred1 = S3BucketCredentials(
        key=SAMPLE_KEY,
        secret=SAMPLE_SECRET,
        endpoint_url=SAMPLE_ENDPOINT,
        region_name=SAMPLE_REGION,
    )
    cred2 = S3BucketCredentials(
        key="other",
        secret=SAMPLE_SECRET,
        endpoint_url=SAMPLE_ENDPOINT,
        region_name=SAMPLE_REGION,
    )
    assert cred1 == SAMPLE_CREDENTIALS
    assert cred2 != SAMPLE_CREDENTIALS
    assert cred1 != cred2


@pytest.mark.unit
def test_models_credentials_secret_leakage() -> None:
    # ensure secret data is never shown by mistake
    assert SAMPLE_SECRET not in str(SAMPLE_CREDENTIALS)
    assert SAMPLE_SECRET not in repr(SAMPLE_CREDENTIALS)
    print(repr(SAMPLE_CREDENTIALS))


@pytest.mark.unit
def test_models_credentials_to_fsspec_filesystem() -> None:
    assert SAMPLE_CREDENTIALS.to_kwargs(target="fsspec.filesystem") == fsspec_kwargs


@pytest.mark.unit
def test_models_credentials_to_zarr_open() -> None:
    assert SAMPLE_CREDENTIALS.to_kwargs(target="zarr.open_consolidated") == zarr_open_kwargs


@pytest.mark.unit
def test_models_credentials_to_unknown_target() -> None:
    with pytest.raises(CredentialTargetNotSupportedError):
        assert SAMPLE_CREDENTIALS.to_kwargs(target="xxx.yyy.zzz")


@pytest.mark.unit
def test_models_credentials_from_env_S3(monkeypatch: pytest.MonkeyPatch) -> None:
    # Remove env var
    for envvar in ENV_VARIABLES:
        monkeypatch.delenv(envvar, raising=False)

    # not env var => error
    with pytest.raises(S3BucketCredentialNotFoundError):
        S3BucketCredentials.from_env()

    monkeypatch.setenv("S3_KEY", SAMPLE_KEY)
    monkeypatch.setenv("S3_SECRET", SAMPLE_SECRET)
    monkeypatch.setenv("S3_URL", SAMPLE_ENDPOINT)
    monkeypatch.setenv("S3_REGION", SAMPLE_REGION)

    # S3_* env var
    credentials = S3BucketCredentials.from_env()
    assert credentials == SAMPLE_CREDENTIALS


@pytest.mark.unit
def test_models_credentials_from_env_AWS(monkeypatch: pytest.MonkeyPatch) -> None:
    # Remove env var
    for envvar in ENV_VARIABLES:
        monkeypatch.delenv(envvar, raising=False)

    # not env var => error
    with pytest.raises(S3BucketCredentialNotFoundError):
        S3BucketCredentials.from_env()

    monkeypatch.setenv("AWS_ACCESS_KEY_ID", SAMPLE_KEY)
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", SAMPLE_SECRET)
    monkeypatch.setenv("AWS_ENDPOINT_URL", SAMPLE_ENDPOINT)
    monkeypatch.setenv("AWS_DEFAULT_REGION", SAMPLE_REGION)

    credentials = S3BucketCredentials.from_env()
    assert credentials == SAMPLE_CREDENTIALS

    monkeypatch.setenv("S3_KEY", "S3K")
    monkeypatch.setenv("S3_SECRET", "S3S")
    monkeypatch.setenv("S3_URL", "S3U")
    monkeypatch.setenv("S3_REGION", "S3R")

    # ENSURE S3_ has priority on AWS_ env
    credentials = S3BucketCredentials.from_env()
    assert credentials == S3BucketCredentials(key="S3K", secret="S3S", endpoint_url="S3U", region_name="S3R")
