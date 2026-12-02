# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import runpy
import ssl

import pytest
from redis import Connection, SSLConnection

from plane.settings.redis import redis_instance

CA_BUNDLE = "/etc/plane/redis-ca.pem"


@pytest.fixture
def redis_tls_env(monkeypatch):
    """Start each test with the Redis TLS env vars unset."""
    monkeypatch.delenv("REDIS_SSL_CERT_REQS", raising=False)
    monkeypatch.delenv("REDIS_SSL_CA_CERTS", raising=False)
    return monkeypatch


@pytest.mark.unit
class TestRedisSslKwargs:
    # Re-executes the settings module with a rediss:// REDIS_URL; it is already imported, which runpy warns about.
    @pytest.mark.filterwarnings("ignore::RuntimeWarning")
    def test_cache_connection_pool_verifies_tls_for_rediss_urls(self, redis_tls_env):
        redis_tls_env.setenv("REDIS_URL", "rediss://cache.example:6380/0")
        redis_tls_env.setenv("REDIS_SSL_CA_CERTS", CA_BUNDLE)

        options = runpy.run_module("plane.settings.common")["CACHES"]["default"]["OPTIONS"]

        assert options["CONNECTION_POOL_KWARGS"] == {
            "ssl_cert_reqs": ssl.CERT_REQUIRED,
            "ssl_check_hostname": True,
            "ssl_ca_certs": CA_BUNDLE,
        }


@pytest.mark.unit
class TestRedisInstance:
    @pytest.mark.parametrize("scheme", ["redis", "rediss"])
    def test_preserves_and_decodes_url_credentials(self, settings, scheme):
        settings.REDIS_SSL = scheme == "rediss"
        settings.REDIS_URL = f"{scheme}://plane%2Buser:p%40ss%2Fword%3F%23@cache.example:6380/4"

        with redis_instance() as client:
            pool = client.connection_pool
            connection = pool.connection_kwargs
            assert {key: connection.get(key) for key in ("host", "port", "username", "password", "db")} == {
                "host": "cache.example",
                "port": 6380,
                "username": "plane+user",
                "password": "p@ss/word?#",
                "db": 4,
            }
            assert pool.connection_class is (SSLConnection if scheme == "rediss" else Connection)

    @pytest.mark.parametrize("scheme", ["redis", "rediss"])
    @pytest.mark.parametrize(("suffix", "database"), [("", 0), ("/4", 4), ("/4?db=5", 5)])
    def test_database_selection(self, settings, scheme, suffix, database):
        settings.REDIS_SSL = scheme == "rediss"
        settings.REDIS_URL = f"{scheme}://cache.example:6379{suffix}"

        with redis_instance() as client:
            assert client.connection_pool.connection_kwargs["db"] == database

    @pytest.mark.parametrize("scheme", ["redis", "rediss"])
    def test_password_only_urls(self, settings, scheme):
        settings.REDIS_SSL = scheme == "rediss"
        settings.REDIS_URL = f"{scheme}://:password@cache.example:6379/0"

        with redis_instance() as client:
            connection = client.connection_pool.connection_kwargs
            assert connection.get("username") is None
            assert connection["password"] == "password"
            assert connection["db"] == 0

    @pytest.mark.parametrize(
        "url",
        [
            "redis://rediss:password@cache.example:6379/4",
            "redis://user:rediss-password@cache.example:6379/4",
            "redis://rediss-cache.example:6379/4",
        ],
    )
    def test_plain_urls_with_rediss_outside_scheme(self, settings, url):
        settings.REDIS_URL = url
        settings.REDIS_SSL = "rediss" in url

        with redis_instance() as client:
            connection = client.connection_pool.make_connection()
            assert type(connection) is Connection
            assert connection.db == 4

    def test_tls_verifies_certificate_and_hostname_by_default(self, settings, redis_tls_env):
        settings.REDIS_SSL = True
        settings.REDIS_URL = "rediss://cache.example:6380/0"

        with redis_instance() as client:
            connection = client.connection_pool.make_connection()
            assert type(connection) is SSLConnection
            assert connection.cert_reqs == ssl.CERT_REQUIRED
            assert connection.check_hostname is True
            assert connection.ca_certs is None

    def test_tls_uses_configured_ca_bundle(self, settings, redis_tls_env):
        settings.REDIS_SSL_CA_CERTS = CA_BUNDLE
        settings.REDIS_SSL = True
        settings.REDIS_URL = "rediss://cache.example:6380/0"

        with redis_instance() as client:
            connection = client.connection_pool.make_connection()
            assert connection.cert_reqs == ssl.CERT_REQUIRED
            assert connection.ca_certs == CA_BUNDLE

    @pytest.mark.parametrize("override", ["optional", "none"])
    def test_env_cannot_disable_tls_verification(self, settings, redis_tls_env, override):
        redis_tls_env.setenv("REDIS_SSL_CERT_REQS", override)
        settings.REDIS_URL = "rediss://cache.example:6380/0"

        with redis_instance() as client:
            connection = client.connection_pool.make_connection()
            assert connection.cert_reqs == ssl.CERT_REQUIRED
            assert connection.check_hostname is True

    @pytest.mark.parametrize("query", ["ssl_cert_reqs=none", "ssl_check_hostname=false"])
    # Re-executes the settings module so the cache pool is configured from REDIS_URL.
    @pytest.mark.filterwarnings("ignore::RuntimeWarning")
    def test_tls_url_options_cannot_disable_verification(self, settings, redis_tls_env, query):
        redis_tls_env.setenv("REDIS_URL", f"rediss://host:6380/0?{query}")
        common = runpy.run_module("plane.settings.common")
        settings.REDIS_SSL = common["REDIS_SSL"]
        settings.REDIS_URL = common["REDIS_URL"]

        with redis_instance() as client:
            connection = client.connection_pool.make_connection()
            assert connection.cert_reqs == ssl.CERT_REQUIRED
            assert connection.check_hostname is True

        # Same context setup as SSLConnection._connect; raises ValueError for CERT_NONE with check_hostname on
        context = ssl.create_default_context()
        context.check_hostname = connection.check_hostname
        context.verify_mode = connection.cert_reqs

    def test_tls_honors_explicit_url_options(self, settings):
        settings.REDIS_SSL = True
        settings.REDIS_URL = (
            "rediss://cache.example:6380/0?ssl_cert_reqs=required&socket_connect_timeout=1.5&socket_timeout=2"
        )

        with redis_instance() as client:
            connection = client.connection_pool.connection_kwargs
            assert connection["ssl_cert_reqs"] == ssl.CERT_REQUIRED
            assert connection["socket_connect_timeout"] == 1.5
            assert connection["socket_timeout"] == 2
