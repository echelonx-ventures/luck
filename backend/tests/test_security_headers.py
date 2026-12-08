"""Tests for security headers middleware — CSP production hardening."""
from unittest.mock import MagicMock

from backend.core.security_headers import SecurityHeadersMiddleware


class TestCSPProductionHardening:
    """Production CSP must NOT include 'unsafe-eval'."""

    def _build_csp(self, debug: bool) -> str:
        mw = SecurityHeadersMiddleware.__new__(SecurityHeadersMiddleware)
        mw.csp_enabled = True
        mw.hsts_enabled = not debug
        # Monkey-patch settings for this test
        import backend.core.security_headers as sh
        original_debug = sh.settings.debug
        sh.settings.debug = debug
        try:
            request = MagicMock()
            return mw._build_csp(request)
        finally:
            sh.settings.debug = original_debug

    def test_prod_csp_no_unsafe_eval(self):
        csp = self._build_csp(debug=False)
        assert "'unsafe-eval'" not in csp, (
            "Production CSP must not include 'unsafe-eval'"
        )

    def test_dev_csp_has_unsafe_eval(self):
        csp = self._build_csp(debug=True)
        assert "'unsafe-eval'" in csp, (
            "Development CSP should include 'unsafe-eval' for Next.js HMR"
        )

    def test_prod_csp_still_has_unsafe_inline(self):
        csp = self._build_csp(debug=False)
        assert "'unsafe-inline'" in csp, (
            "Production CSP needs 'unsafe-inline' for Next.js inline scripts"
        )

    def test_prod_csp_has_hsts(self):
        csp = self._build_csp(debug=False)
        # HSTS is a separate header, but verify CSP includes upgrade-insecure-requests
        assert "upgrade-insecure-requests" in csp