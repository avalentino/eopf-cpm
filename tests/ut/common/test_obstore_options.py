"""Compatibility tests for fsspec options passed to Obstore."""

from datetime import UTC, datetime, timedelta
from unittest import mock

import pytest

from eopf.common.file_utils import (
    AnyPath,
    _storage_options_to_obstore_kwargs,
    s3_zarr_to_obstore,
    storage_options_to_obstore_config,
)

pytestmark = pytest.mark.unit


def test_obstore_client_credentials_and_top_level_endpoint():
    options = {
        "endpoint_url": "https://top.example.test",
        "key": "explicit-key",
        "client_kwargs": {
            "endpoint_url": "https://nested.example.test",
            "aws_access_key_id": "client-key",
            "aws_secret_access_key": "client-secret",
            "aws_session_token": "client-token",
            "region_name": "eu-west-1",
        },
        "requester_pays": True,
        "config_kwargs": {"s3": {"addressing_style": "path"}},
    }

    assert storage_options_to_obstore_config(options) == {
        "access_key_id": "explicit-key",
        "secret_access_key": "client-secret",
        "session_token": "client-token",
        "endpoint": "https://top.example.test",
        "region": "eu-west-1",
        "request_payer": True,
        "virtual_hosted_style_request": False,
    }


@pytest.mark.parametrize("entrypoint", ["zarr_path", "anypath_zarr", "staging_upload"])
@pytest.mark.parametrize("verify", [True, False, "ca-file"])
def test_obstore_tls_options_reach_all_constructors(monkeypatch, tmp_path, entrypoint, verify):
    ca_file = tmp_path / "ca.pem"
    ca_file.write_text("test-ca-certificate", encoding="ascii")
    options = {
        "anon": True,
        "client_kwargs": {
            "endpoint_url": "http://example.test",
            "verify": str(ca_file) if verify == "ca-file" else verify,
        },
        "config_kwargs": {"connect_timeout": 4, "read_timeout": 12},
    }
    original = mock.Mock()
    factory = mock.Mock(return_value=original)
    factory.from_url.return_value = original
    object_store = mock.Mock()
    monkeypatch.setattr("obstore.store.S3Store", factory)
    monkeypatch.setattr("zarr.storage.ObjectStore", object_store)
    monkeypatch.setattr("obstore.put", mock.Mock())

    if entrypoint == "zarr_path":
        s3_zarr_to_obstore("s3://bucket/product.zarr", storage_options=options)
        call = factory.from_url.call_args
    else:
        target = AnyPath("s3://bucket/product.zarr", **options)
        if entrypoint == "anypath_zarr":
            target.to_zarr_store()
            call = factory.from_url.call_args
        else:
            source = tmp_path / "product.zarr"
            source.mkdir()
            (source / "zarr.json").write_text("{}", encoding="ascii")
            AnyPath.cast(source).copy_to(target, max_workers=2)
            call = factory.call_args

    expected = {
        "allow_http": True,
        "allow_invalid_certificates": verify is False,
        "connect_timeout": "4s",
        "read_timeout": "12s",
    }
    if verify == "ca-file":
        expected["root_certificate"] = "test-ca-certificate"
    assert call.kwargs["client_options"] == expected


def test_obstore_profile_credentials_and_region(monkeypatch, tmp_path):
    credentials = tmp_path / "credentials"
    credentials.write_text(
        "[test-profile]\naws_access_key_id=profile-key\naws_secret_access_key=profile-secret\n"
        "aws_session_token=profile-token\n",
        encoding="ascii",
    )
    config = tmp_path / "config"
    config.write_text("[profile test-profile]\nregion=eu-west-1\n", encoding="ascii")
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(credentials))
    monkeypatch.setenv("AWS_CONFIG_FILE", str(config))
    factory = mock.Mock()
    monkeypatch.setattr("obstore.store.S3Store", factory)
    monkeypatch.setattr("zarr.storage.ObjectStore", mock.Mock())

    s3_zarr_to_obstore("s3://bucket/product.zarr", storage_options={"profile": "test-profile"})

    options = factory.from_url.call_args.kwargs
    assert options["config"]["region"] == "eu-west-1"
    assert options["credential_provider"]() == {
        "access_key_id": "profile-key",
        "secret_access_key": "profile-secret",
        "token": "profile-token",
        "expires_at": None,
    }


def test_obstore_profile_provider_is_serializable_and_preserves_expiry(monkeypatch):
    import cloudpickle
    from botocore.credentials import RefreshableCredentials

    expiry = datetime.now(UTC) + timedelta(hours=1)
    credentials = RefreshableCredentials(
        access_key="temporary-key",
        secret_key="temporary-secret",
        token="temporary-token",
        expiry_time=expiry,
        refresh_using=mock.Mock(side_effect=AssertionError("Credentials are not expired")),
        method="test",
    )
    session = mock.Mock()
    session.get_config_variable.return_value = None
    session.get_credentials.return_value = credentials
    monkeypatch.setattr("botocore.session.Session", mock.Mock(return_value=session))

    options = _storage_options_to_obstore_kwargs({"profile": "test-profile"})
    assert options["credential_provider"]()["expires_at"] == expiry
    cloudpickle.dumps(options["credential_provider"])


def test_obstore_explicit_credentials_override_profile(monkeypatch):
    session = mock.Mock()
    session.get_config_variable.return_value = "eu-west-1"
    monkeypatch.setattr("botocore.session.Session", mock.Mock(return_value=session))

    options = _storage_options_to_obstore_kwargs(
        {"profile": "test-profile", "key": "explicit-key", "secret": "explicit-secret"},
    )

    assert options["config"]["access_key_id"] == "explicit-key"
    assert options["config"]["secret_access_key"] == "explicit-secret"
    assert "credential_provider" not in options
    session.get_credentials.assert_not_called()


@pytest.mark.parametrize(
    "options, endpoint, allow_http",
    [
        ({"use_ssl": False}, "http://s3.us-east-1.amazonaws.com", True),
        (
            {"use_ssl": False, "client_kwargs": {"region_name": "eu-west-1"}},
            "http://s3.eu-west-1.amazonaws.com",
            True,
        ),
        ({"use_ssl": False, "client_kwargs": {"use_ssl": True}}, None, False),
        ({"endpoint_url": "https://example.test"}, "https://example.test", False),
    ],
)
def test_obstore_ssl_options(options, endpoint, allow_http):
    result = _storage_options_to_obstore_kwargs(options)
    assert result["config"].get("endpoint") == endpoint
    assert result.get("client_options", {}).get("allow_http", False) is allow_http


def test_obstore_missing_ca_file_is_not_ignored(tmp_path):
    with pytest.raises(FileNotFoundError):
        _storage_options_to_obstore_kwargs({"client_kwargs": {"verify": str(tmp_path / "missing.pem")}})


def test_obstore_constructor_accepts_converted_options():
    from obstore.store import S3Store

    options = _storage_options_to_obstore_kwargs(
        {
            "anon": True,
            "endpoint_url": "http://example.test",
            "requester_pays": True,
            "client_kwargs": {"verify": False},
            "config_kwargs": {
                "connect_timeout": 4,
                "read_timeout": 12,
                "s3": {"addressing_style": "path"},
            },
        },
    )
    store = S3Store("test-bucket", **options)
    assert store is not None
