"""Pinned, reusable HTTPS range transport for the MODIS source recovery."""
from collections import OrderedDict
from http.client import HTTPException, HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import re
import socket
from threading import Lock, Thread
from urllib.parse import urlsplit

from .modis_county_support import ACCOUNT, CONTAINER

HOST = ACCOUNT + ".blob.core.windows.net"
MAX_RANGE = 8 * 1024**2
CACHE_CAP = 48 * 1024**2


def connect_ipv4(address, timeout, source_address):
    host, port = address
    if host != HOST or port != 443:
        raise ValueError("unexpected MODIS range origin")
    for *_, target in socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM):
        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            client.settimeout(timeout)
            if source_address:
                client.bind(source_address)
            client.connect(target)
            return client
        except OSError:
            client.close()
    raise OSError("could not connect to the MODIS archive")


class ModisRanges:
    def __init__(self, budget):
        self.budget, self.bytes = budget, 0
        self.assets, self.expected_sizes, self.versions = {}, {}, {}
        self.budget_exhausted, self.fatal_status = False, None
        self.cache, self.cache_bytes = OrderedDict(), 0
        self.lock = Lock()
        self.upstream = HTTPSConnection(HOST, timeout=25)
        self.upstream._create_connection = connect_ipv4
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_HEAD(self):
                url = outer.assets.get(self.path)
                if url is None:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Length", str(outer.expected_sizes[url]))
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("ETag", outer.versions[url])
                self.end_headers()

            def do_GET(self):
                url = outer.assets.get(self.path)
                request = re.fullmatch(r"bytes=(\d+)-(\d+)", self.headers.get("Range", ""))
                if url is None or request is None:
                    self.send_error(416)
                    return
                a, b = map(int, request.groups())
                try:
                    data, length, range_header = outer.read(url, a, b)
                    self.send_response(206)
                    self.send_header("Content-Range", range_header)
                    self.send_header("Content-Length", str(length))
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("ETag", outer.versions[url])
                    self.end_headers()
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    self.close_connection = True
                except (OSError, ValueError, HTTPException):
                    self.send_error(416 if outer.budget_exhausted else 502)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = Thread(target=self.server.serve_forever, daemon=True)

    def read(self, url, start, stop):
        size = self.expected_sizes[url]
        capped_end = min(stop, size - 1)
        length = capped_end - start + 1
        wanted = stop - start + 1
        expected_range = f"bytes {start}-{capped_end}/{size}"
        if not (0 < length <= wanted <= MAX_RANGE):
            raise ValueError("invalid MODIS archive range")
        target = urlsplit(url)
        if (target.scheme != "https" or target.netloc != HOST
                or not target.path.startswith(f"/{CONTAINER}/MOD13Q1/") or not target.query):
            raise ValueError("unexpected MODIS archive URL")
        key = url, start, capped_end
        with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                return self.cache[key], length, expected_range
            if self.fatal_status or self.bytes + wanted > self.budget:
                self.budget_exhausted |= self.bytes + wanted > self.budget
                raise OSError("bounded MODIS archive access exhausted")
            self.bytes += wanted
            headers = {"Range": f"bytes={start}-{capped_end}", "If-Match": self.versions[url]}
            try:
                self.upstream.request("GET", target.path + "?" + target.query, headers=headers)
                response = self.upstream.getresponse()
                if response.status in (403, 429):
                    self.fatal_status = response.status
                if (response.status != 206 or response.getheader("Content-Range") != expected_range
                        or response.getheader("Content-Length") != str(length)
                        or response.getheader("ETag") != self.versions[url]):
                    raise ValueError("MODIS response failed range and ETag verification")
                data = response.read(length + 1)
                if len(data) != length:
                    raise ValueError("MODIS response body was truncated")
            except (OSError, HTTPException, ValueError):
                self.upstream.close()
                raise
            self.cache[key] = data
            self.cache_bytes += length
            while self.cache_bytes > CACHE_CAP:
                _, stale = self.cache.popitem(last=False)
                self.cache_bytes -= len(stale)
            return data, length, expected_range

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.upstream.close()
