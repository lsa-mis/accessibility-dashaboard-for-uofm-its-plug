#!/usr/bin/env python3
"""A stand-in for the Siteimprove API, so the pipeline runs without an account.

It serves the made-up account in scripts/sample_portfolio.py on this computer
only (127.0.0.1), and answers the requests the pipeline makes in the shape
the pipeline reads.

    python3 scripts/stand_in_api.py                    # http://127.0.0.1:8765/v2
    python3 scripts/stand_in_api.py --date 2026-11-17  # the account as it stood that day
    python3 scripts/stand_in_api.py --flaky            # some requests answer 429 the first time

Then, in a second terminal, run the real fetch against it. Send the output to
a scratch folder so data/ is left alone:

    SITEIMPROVE_API_ROOT=http://127.0.0.1:8765/v2 \\
    SITEIMPROVE_EMAIL=you@example.edu SITEIMPROVE_API_KEY=sample-key \\
    SITEIMPROVE_OUTPUT_DIR=.try/data \\
      python3 scripts/fetch_siteimprove.py

Any user name is accepted; the API key must be `sample-key`. Because the API
root is on this computer, the fetch marks what it collects as sample data
(scripts/sample_data.py).

This is not a reference for the Siteimprove API. It answers only these
requests, with only the fields the pipeline reads:

    GET /ping/account
    GET /sites                                              (paged)
    GET /sites/{id}
    GET /sites/{id}/a11y/overview/site_target/overview
    GET /sites/{id}/a11y/issue_kinds/confirmed/issues       (paged)
    GET /sites/{id}/a11y/issue_kinds/passed/issues          (paged)
    GET /sites/{id}/a11y/validation/pdfs                    (paged)
    GET /sites/{id}/quality_assurance/spelling/misspellings
    GET /sites/{id}/quality_assurance/spelling/potential_misspellings
    GET /sites/{id}/quality_assurance/spelling/pages
    GET /sites/{id}/content/crawl

Anything else answers 404. docs/sample-data.md lists what was copied from the
real API's behaviour and what is a guess.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import math
import re
import sys
import threading
from contextlib import contextmanager
from datetime import date, datetime, time, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Iterator
from urllib.parse import parse_qsl, urlsplit

from sample_portfolio import DEFAULT_SEED, DEFAULT_SITES, DEFAULT_WEEKS, Portfolio

HOST = "127.0.0.1"   # this computer only; the fetch treats such a root as sample data
DEFAULT_PORT = 8765
SAMPLE_KEY = "sample-key"
# The hour a nightly collection would see the account, for --date.
COLLECTION_TIME = time(7, 30, tzinfo=timezone.utc)

SITE_PATH = re.compile(r"/sites/(\d+)(/.*)?")
SPELLING = {
    "/quality_assurance/spelling/misspellings": "misspellings",
    "/quality_assurance/spelling/potential_misspellings": "potential_misspellings",
    "/quality_assurance/spelling/pages": "pages",
}


def message(text: str) -> dict[str, str]:
    return {"message": text}


class StandIn:
    """Answers API requests from a Portfolio. Knows nothing about HTTP, so it
    can be tested by calling answer() directly."""

    def __init__(self, portfolio: Portfolio, moment: datetime | None = None, flaky: bool = False) -> None:
        self.portfolio = portfolio
        self.moment = moment      # None: follow the clock
        self.flaky = flaky
        self.root = ""            # set once a server is listening
        self._refused: set[str] = set()
        self._lock = threading.Lock()

    def now(self) -> datetime:
        return self.moment or datetime.now(timezone.utc)

    def pin(self, moment: datetime | None) -> None:
        """Serve the account as it stood at `moment`, until told otherwise."""
        self.moment = moment

    def authorized(self, header: str | None) -> bool:
        """HTTP Basic, as the real API uses: any user name, with the sample key."""
        scheme, _, encoded = (header or "").partition(" ")
        if scheme.lower() != "basic":
            return False
        try:
            _, _, key = base64.b64decode(encoded, validate=True).decode("utf-8").partition(":")
        except (binascii.Error, UnicodeDecodeError):
            return False
        return key == SAMPLE_KEY

    def refuses_once(self, request: str) -> bool:
        """With --flaky, about one request in forty answers 429 the first time
        it is made, to show the fetch waiting and trying again."""
        if not self.flaky or hashlib.sha256(request.encode()).digest()[0] >= 6:
            return False
        with self._lock:
            if request in self._refused:
                return False
            self._refused.add(request)
            return True

    @staticmethod
    def page(items: list, query: dict[str, str]) -> dict[str, Any]:
        """One page of a list, in the envelope Siteimprove's lists use."""
        try:
            number, size = max(1, int(query.get("page", 1))), max(1, int(query.get("page_size", 10)))
        except ValueError:
            number, size = 1, 10
        return {"items": items[(number - 1) * size:number * size], "total_items": len(items),
                "total_pages": math.ceil(len(items) / size)}

    def answer(self, path: str, query: dict[str, str]) -> tuple[int, Any]:
        """The status code and JSON body for one GET request."""
        portfolio, when = self.portfolio, self.now()
        path = path.rstrip("/")
        if path.startswith("/v2"):
            path = path[len("/v2"):]
        if path == "/ping/account":
            return 200, message("Stand-in API for the accessibility dashboard template. This is not Siteimprove.")
        if path == "/sites":
            return 200, self.page(portfolio.listing(when), query)
        match = SITE_PATH.fullmatch(path)
        if not match:
            return 404, message("The stand-in API does not model this address.")
        site = portfolio.site(int(match[1]))
        if site is None or not portfolio.in_api(site, when):
            return 404, message("No such site in the sample account.")
        rest = match[2] or ""
        if not rest:
            return 200, portfolio.detail(site, when)
        if portfolio.never_scanned(site, when) or site.kind == "junk":
            # Siteimprove answers 400 for a site it has never scanned.
            return 400, message("The site has not been scanned.")
        if rest == "/a11y/overview/site_target/overview":
            return 200, portfolio.target(site, when)
        if rest == "/a11y/issue_kinds/confirmed/issues":
            return 200, self.page(portfolio.issues(site, when), query)
        if rest == "/a11y/issue_kinds/passed/issues":
            return 200, self.page(portfolio.passed(site, when), query)
        if rest == "/a11y/validation/pdfs":
            if site.kind == "no_pdfs":
                return 404, message("No PDF list for this site.")
            return 200, self.page(portfolio.pdfs(site, when), query)
        if rest in SPELLING:
            if site.kind == "no_spelling":
                return 403, message("Quality Assurance is not part of this site's subscription.")
            # The fetch reads only the total, so the list itself is left empty.
            return 200, {**self.page([], query), "total_items": portfolio.spelling(site, when)[SPELLING[rest]]}
        if rest == "/content/crawl":
            return 200, portfolio.crawl(site, when)
        return 404, message("The stand-in API does not model this address.")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"      # keep connections open, as the fetch's session expects
    server_version = "SiteimproveStandIn"

    def do_GET(self) -> None:  # noqa: N802 (the name http.server calls)
        stand_in: StandIn = self.server.stand_in
        url = urlsplit(self.path)
        headers = {}
        if not stand_in.authorized(self.headers.get("Authorization")):
            status, body = 401, message(f"Use any user name with the API key {SAMPLE_KEY!r}.")
            headers["WWW-Authenticate"] = 'Basic realm="Siteimprove stand-in"'
        elif stand_in.refuses_once(self.path):
            status, body = 429, message("Too many requests (the stand-in was started with --flaky).")
        else:
            status, body = stand_in.answer(url.path, dict(parse_qsl(url.query)))
        raw = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 (http.server's signature)
        if self.server.verbose:
            super().log_message(format, *args)


def listen(stand_in: StandIn, port: int = 0, verbose: bool = False) -> ThreadingHTTPServer:
    """A server for `stand_in` on this computer. Port 0 takes any free port."""
    server = ThreadingHTTPServer((HOST, port), Handler)
    server.daemon_threads = True
    server.stand_in, server.verbose = stand_in, verbose
    stand_in.root = f"http://{HOST}:{server.server_address[1]}/v2"
    return server


@contextmanager
def running(portfolio: Portfolio, moment: datetime | None = None, flaky: bool = False) -> Iterator[StandIn]:
    """Serve `portfolio` in the background for the length of a `with` block.
    The stand-in's `root` is the address to use as SITEIMPROVE_API_ROOT."""
    stand_in = StandIn(portfolio, moment, flaky)
    server = listen(stand_in)
    # A short poll, so that stopping does not wait half a second for the server to notice.
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    try:
        yield stand_in
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Serve a made-up Siteimprove account on this computer.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"port to listen on (default {DEFAULT_PORT})")
    parser.add_argument("--date", type=date.fromisoformat, metavar="YYYY-MM-DD",
                        help="serve the account as it stood on this day (default: as it stands now)")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help=f"which made-up account (default {DEFAULT_SEED})")
    parser.add_argument("--sites", type=int, default=DEFAULT_SITES, help=f"how many sites (default {DEFAULT_SITES})")
    parser.add_argument("--weeks", type=int, default=DEFAULT_WEEKS,
                        help=f"weeks of change before today (default {DEFAULT_WEEKS})")
    parser.add_argument("--flaky", action="store_true", help="answer 429 to some requests the first time they are made")
    parser.add_argument("--verbose", action="store_true", help="print every request")
    arguments = parser.parse_args(argv)
    today = datetime.now(timezone.utc).date()
    if arguments.date and arguments.date > today:
        parser.error("--date cannot be in the future: the account's story ends today.")
    try:
        portfolio = Portfolio(arguments.seed, arguments.sites, today, arguments.weeks)
    except ValueError as error:
        parser.error(str(error))
    moment = datetime.combine(arguments.date, COLLECTION_TIME) if arguments.date else None
    stand_in = StandIn(portfolio, moment, arguments.flaky)
    try:
        server = listen(stand_in, arguments.port, arguments.verbose)
    except OSError as error:
        print(f"Could not listen on port {arguments.port}: {error}. Try --port with another number.", file=sys.stderr)
        return 1
    print(portfolio.describe(stand_in.now()))
    # flush: show this at once even when the output is sent to a file
    print(f"\nListening on {stand_in.root}  (Ctrl+C to stop)\n\nIn another terminal:\n\n"
          f"  SITEIMPROVE_API_ROOT={stand_in.root} \\\n"
          f"  SITEIMPROVE_EMAIL=you@example.edu SITEIMPROVE_API_KEY={SAMPLE_KEY} \\\n"
          "  SITEIMPROVE_OUTPUT_DIR=.try/data \\\n"
          "    python3 scripts/fetch_siteimprove.py\n", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
