"""M5D real-FEM ingress. Fail closed until an independently approved issuer exists.

No callback, approved flag, local JSON, path, HMAC, test token, or candidate
snapshot can become training authority. A future approved DA01-DA12 issuer
must be implemented separately and reviewed before this boundary is changed.
"""
from __future__ import annotations

class ReleaseNotAuthorized(RuntimeError):
    pass

REQUIRED_ISSUER = 'INDEPENDENT_APPROVED_DA01_DA12_RELEASE_ISSUER_NOT_INSTALLED'

def train_from_real_release(untrusted_release: object = None, **untrusted_claims: object) -> None:
    """Does not inspect the argument, load files or access protected holdouts."""
    raise ReleaseNotAuthorized(
        'M5D: ' + REQUIRED_ISSUER + '; '
        'frozen DA08 method approval and case-level certificates required; '
        'M1A candidate data cannot authorize training'
    )
