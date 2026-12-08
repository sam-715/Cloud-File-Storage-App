"""Shared pytest fixtures.

S3 is mocked with moto (no network, no AWS account). MySQL is a real database:
the tests connect to whatever MYSQL_* env vars point at. In CI that is a MySQL
service container; locally you can point it at a disposable MySQL (for example
the one from docker-compose) by exporting the same variables.
"""
import os
import uuid

import boto3
import pytest
from moto import mock_aws

# The app reads config at import time, so set env before importing it.
os.environ.setdefault("MYSQL_HOST", "127.0.0.1")
os.environ.setdefault("MYSQL_USER", "root")
os.environ.setdefault("MYSQL_PASSWORD", "root")
os.environ.setdefault("MYSQL_DB", "cfsa_test")
os.environ.setdefault("MYSQL_PORT", "3306")
os.environ.setdefault("S3_BUCKET_NAME", "aws-cfsa-test")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
# Keep boto3 from reading real credentials during tests.
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
os.environ.setdefault("AWS_SECURITY_TOKEN", "testing")
os.environ.setdefault("AWS_SESSION_TOKEN", "testing")
# Don't try to create tables at import; the fixture handles schema setup.
os.environ["SKIP_DB_INIT"] = "1"

BUCKET = os.environ["S3_BUCKET_NAME"]


def _reset_rows(app_module):
    """Delete all rows in FK-safe order (child table first)."""
    with app_module.app.app_context():
        cursor = app_module.mysql.connection.cursor()
        cursor.execute("DELETE FROM user_session")
        cursor.execute("DELETE FROM user")
        app_module.mysql.connection.commit()
        cursor.close()


@pytest.fixture
def app_module():
    """Import the app with S3 fully mocked by moto for the whole test."""
    with mock_aws():
        import app as app_module

        # Rebind the module's S3 handles to moto-backed clients so every
        # code path (upload, list, presign) hits the mock.
        region = os.environ["AWS_DEFAULT_REGION"]
        app_module.s3 = boto3.resource("s3", region_name=region)
        app_module.s3_client = boto3.client("s3", region_name=region)
        app_module.s3_presign_client = app_module.s3_client
        app_module.s3_client.create_bucket(Bucket=BUCKET)

        app_module.app.config.update(TESTING=True)

        # Ensure the schema exists, then start from a clean set of rows.
        # Using CREATE IF NOT EXISTS + row deletes (rather than DROP/CREATE)
        # avoids FK/DDL deadlocks across connections.
        with app_module.app.app_context():
            app_module.create_tables()
        _reset_rows(app_module)

        yield app_module

        _reset_rows(app_module)


@pytest.fixture
def client(app_module):
    return app_module.app.test_client()


@pytest.fixture
def valid_password():
    # Unique per test so parallel-safe and never collides with existing rows.
    return f"Aa1!{uuid.uuid4().hex[:12]}"


def register(client, password):
    """Create an account / log in via the /password endpoint."""
    return client.post("/password", data={"password": password})


def login(client, password):
    """Log in only (no account creation)."""
    return client.post("/password/login", data={"password": password})
