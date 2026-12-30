import importlib.util
import sys
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "healthcheck.py"
spec = importlib.util.spec_from_file_location("healthcheck", SCRIPT)
healthcheck = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = healthcheck
spec.loader.exec_module(healthcheck)


class FakeResponse:
    def __init__(self, status=200):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self, size=-1):
        return b"ok"


class HealthcheckTest(unittest.TestCase):
    def test_http_200_is_ok(self):
        result = healthcheck.check_url(
            "http://example.test/health",
            opener=lambda request, timeout: FakeResponse(200),
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.http_status, 200)
        self.assertIsNone(result.error)

    def test_http_503_is_failure(self):
        def opener(request, timeout):
            raise HTTPError(request.full_url, 503, "Service Unavailable", hdrs=None, fp=None)

        result = healthcheck.check_url("http://example.test/health", opener=opener)
        self.assertFalse(result.ok)
        self.assertEqual(result.http_status, 503)

    def test_network_error_is_failure_not_exception(self):
        def opener(request, timeout):
            raise URLError("connection refused")

        result = healthcheck.check_url("http://example.test/health", opener=opener)
        self.assertFalse(result.ok)
        self.assertIsNone(result.http_status)
        self.assertIn("connection refused", result.error)

    def test_default_url_is_local_frontend(self):
        args = healthcheck.parse_args([])
        self.assertEqual(args.urls, ["http://127.0.0.1:8501/_stcore/health"])


if __name__ == "__main__":
    unittest.main()
