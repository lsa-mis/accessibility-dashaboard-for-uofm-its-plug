"""Shared exclusion of sign-in pages that Siteimprove lists as if they were sites.

A crawl that follows a link into a sign-in flow can leave a "site" behind
whose address is the login page. Those rows are dropped everywhere: by host
name ("ignoredHosts" in dashboard.config.json), by a user name or password
in the address, or by the query-string patterns below.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

import dashboard_config

# Markers of common sign-in flows: CAS/Shibboleth execution keys, Google's
# ServiceLogin, test logins and one-time tokens.
JUNK_URL_QUERY = re.compile(r"execution=e\d+s\d+|ServiceLogin|test_login|[?&]token=", re.IGNORECASE)


def is_junk_url(url: str | None) -> bool:
    if not url:
        return False
    parsed = urlparse(url if "://" in url else "https://" + url)
    ignored = dashboard_config.current()["ignoredHosts"]
    if (parsed.hostname or "").lower() in ignored or parsed.username or parsed.password:
        return True
    return bool(JUNK_URL_QUERY.search(url))
