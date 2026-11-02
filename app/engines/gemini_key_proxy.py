"""Gemini credential relay and public-only HTTP egress proxy for agent sandboxes."""
import hmac
import http.client
import ipaddress
import os
import re
import secrets
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from app.process_security import protect_process_credentials_from_ptrace
from app.system_binaries import trusted_system_binary


_UPSTREAM_HOST = "generativelanguage.googleapis.com"
_MAX_REQUEST_BYTES = 64 * 1024 * 1024
_MAX_REQUEST_TARGET_BYTES = 8192
_MAX_RESPONSE_BYTES = 150 * 1024 * 1024
_DEFAULT_UPSTREAM_TIMEOUT_SECONDS = 300
AGENT_GEMINI_RELAY_PORT = 38765
AGENT_GEMINI_RELAY_BASE_URL = f"http://127.0.0.1:{AGENT_GEMINI_RELAY_PORT}"
_HOP_BY_HOP_HEADERS = {
    "connection", "content-length", "expect", "host", "keep-alive",
    "proxy-authenticate", "proxy-authorization", "te", "trailer",
    "transfer-encoding", "upgrade",
}
_REQUEST_HEADERS = {
    "accept", "content-type", "user-agent", "x-goog-api-client",
    "x-goog-api-version", "x-goog-request-params",
}
_RESPONSE_HEADERS = {
    "cache-control", "content-encoding", "content-length", "content-type",
    "etag", "retry-after", "vary",
}
_DEFAULT_AGENT_EGRESS_HOSTS = frozenset({
    "pypi.org", "files.pythonhosted.org",
    "registry.npmjs.org", "registry.yarnpkg.com",
    "github.com", "api.github.com", "codeload.github.com",
    "raw.githubusercontent.com", "objects.githubusercontent.com",
    "release-assets.githubusercontent.com", "github-releases.githubusercontent.com",
    "crates.io", "static.crates.io",
    "repo.maven.apache.org", "repo1.maven.org", "plugins.gradle.org", "repo.gradle.org",
    "api.nuget.org", "globalcdn.nuget.org",
    "rubygems.org", "index.rubygems.org",
})


def _host_interface_addresses():
    """Collect local interface addresses so public host IPs cannot loop back."""
    addresses = {ipaddress.ip_address("127.0.0.1"), ipaddress.ip_address("::1")}
    try:
        for family, _socktype, _proto, _canonname, sockaddr in socket.getaddrinfo(
            socket.gethostname(), None, type=socket.SOCK_STREAM
        ):
            if family in (socket.AF_INET, socket.AF_INET6):
                address = ipaddress.ip_address(sockaddr[0].split("%", 1)[0])
                addresses.add(address.ipv4_mapped or address)
    except (OSError, ValueError):
        pass

    if sys.platform.startswith("linux"):
        try:
            import fcntl
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as control:
                for _index, interface in socket.if_nameindex():
                    encoded = interface.encode("ascii", errors="ignore")[:15]
                    request = bytearray(40)
                    request[:len(encoded)] = encoded
                    try:
                        result = fcntl.ioctl(control.fileno(), 0x8915, request)
                        addresses.add(ipaddress.ip_address(socket.inet_ntoa(result[20:24])))
                    except (OSError, ValueError):
                        continue
            with open("/proc/net/if_inet6", "r", encoding="ascii") as source:
                for line in source:
                    fields = line.split()
                    if fields:
                        addresses.add(ipaddress.ip_address(bytes.fromhex(fields[0])))
            previous_ipv4 = None
            with open("/proc/net/fib_trie", "r", encoding="ascii") as source:
                for line in source:
                    match = re.search(r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b", line)
                    if match:
                        previous_ipv4 = match.group(0)
                    elif "host LOCAL" in line and previous_ipv4:
                        addresses.add(ipaddress.ip_address(previous_ipv4))
        except (OSError, ValueError):
            pass
    return addresses


def _agent_egress_allowlist():
    configured = os.getenv("AISDO_AGENT_EGRESS_ALLOWLIST")
    if configured is None:
        return _DEFAULT_AGENT_EGRESS_HOSTS
    if len(configured) > 8192:
        raise ValueError("AISDO_AGENT_EGRESS_ALLOWLIST is too long")
    hosts = set()
    for entry in configured.split(","):
        host = entry.strip().lower().rstrip(".")
        if not host:
            continue
        if ("*" in host or "/" in host or ":" in host or len(host) > 253
                or not re.fullmatch(
                    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
                    r"(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*",
                    host,
                )):
            raise ValueError("AISDO_AGENT_EGRESS_ALLOWLIST must contain exact DNS hostnames")
        try:
            ipaddress.ip_address(host)
        except ValueError:
            hosts.add(host)
        else:
            raise ValueError("IP literals are not allowed in AISDO_AGENT_EGRESS_ALLOWLIST")
        if len(hosts) > 64:
            raise ValueError("AISDO_AGENT_EGRESS_ALLOWLIST may contain at most 64 hosts")
    return frozenset(hosts)


def _create_egress_tls_context(hosts):
    """Create a short-lived intercept certificate for the exact egress hosts."""
    if not hosts:
        return None, "", "", None
    try:
        openssl = trusted_system_binary("openssl")
    except (OSError, RuntimeError, ValueError):
        return None, "", "", None

    directory = tempfile.TemporaryDirectory(prefix="aisdo-egress-ca-")
    try:
        key_path = os.path.join(directory.name, "egress.key")
        cert_path = os.path.join(directory.name, "egress.crt")
        config_path = os.path.join(directory.name, "openssl.cnf")
        bundle_path = os.path.join(directory.name, "ca-bundle.pem")
        san_lines = "\n".join(
            f"DNS.{index} = {host}" for index, host in enumerate(sorted(hosts), start=1)
        )
        with open(config_path, "w", encoding="ascii") as config:
            config.write(
                "[req]\n"
                "distinguished_name = dn\n"
                "x509_extensions = server_cert\n"
                "prompt = no\n"
                "[dn]\n"
                "CN = AISDO Agent Egress Interceptor\n"
                "[server_cert]\n"
                "basicConstraints = critical,CA:TRUE\n"
                "keyUsage = critical,digitalSignature,keyEncipherment,keyCertSign,cRLSign\n"
                "extendedKeyUsage = serverAuth\n"
                "subjectAltName = @alt_names\n"
                "[alt_names]\n"
                f"{san_lines}\n"
            )
        subprocess.run(
            [openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes",
             "-days", "1", "-keyout", key_path, "-out", cert_path,
             "-config", config_path],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, check=True, timeout=15,
            env={"PATH": os.environ.get("PATH", os.defpath), "LANG": "C"},
        )
        os.chmod(key_path, 0o600)
        try:
            import certifi
            system_bundle = certifi.where()
        except Exception:
            system_bundle = ssl.get_default_verify_paths().cafile
        if not system_bundle or not os.path.isfile(system_bundle):
            raise RuntimeError("No system certificate bundle is available for HTTPS egress")
        with open(bundle_path, "wb") as bundle, open(system_bundle, "rb") as system_ca, open(cert_path, "rb") as proxy_ca:
            bundle.write(system_ca.read())
            bundle.write(b"\n")
            bundle.write(proxy_ca.read())
        os.chmod(bundle_path, 0o644)

        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(certfile=cert_path, keyfile=key_path)
        # Keep the intercept key only in OpenSSL's in-memory context; the agent
        # receives the public certificate but cannot read a key file.
        os.unlink(key_path)
        context.set_alpn_protocols(["http/1.1"])
        return context, cert_path, bundle_path, directory
    except BaseException:
        directory.cleanup()
        raise


class GeminiKeyProxy:
    """Expose a per-execution local Gemini endpoint, never the provider key."""

    def __init__(self, api_key: str, upstream_timeout: float = _DEFAULT_UPSTREAM_TIMEOUT_SECONDS):
        if not isinstance(api_key, str) or not api_key:
            raise ValueError("A Gemini API key is required")
        if upstream_timeout <= 0:
            raise ValueError("Gemini relay timeout must be positive")
        self._credentials = {
            "api_key": api_key,
            "client_key": "aisdo-" + secrets.token_urlsafe(32),
        }
        self._upstream_timeout = max(30.0, min(float(upstream_timeout), 3600.0))
        self.client_key = self._credentials["client_key"]
        self._unix_socket = sys.platform.startswith("linux")
        self._socket_directory = (
            tempfile.TemporaryDirectory(prefix="aisdo-gemini-") if self._unix_socket else None
        )
        self.socket_path = (
            os.path.join(self._socket_directory.name, "relay.sock")
            if self._socket_directory else ""
        )
        try:
            self._server = self._create_server(self.socket_path if self._unix_socket else None)
            (
                self._tls_context,
                self.egress_ca_cert_path,
                self.egress_ca_bundle_path,
                self._tls_directory,
            ) = _create_egress_tls_context(self._server.allowed_egress_hosts)
            self._server.tls_context = self._tls_context
        except BaseException:
            server = getattr(self, "_server", None)
            if server is not None:
                server.server_close()
            tls_directory = getattr(self, "_tls_directory", None)
            if tls_directory is not None:
                tls_directory.cleanup()
            if self._socket_directory:
                self._socket_directory.cleanup()
            self._credentials.update(api_key="", client_key="")
            raise
        self.base_url = (
            AGENT_GEMINI_RELAY_BASE_URL if self._unix_socket
            else f"http://127.0.0.1:{self._server.server_port}"
        )
        self._server.relay_base_url = self.base_url
        self._thread = None

    def _create_server(self, socket_path):
        credentials = self._credentials
        upstream_timeout = self._upstream_timeout

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, _format, *_args):
                # Never include request paths or headers in logs; headers can
                # carry the short-lived relay credential.
                return

            def _reject(self, status: int):
                body = b"Gemini relay request rejected"
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(body)
                except OSError:
                    pass

            def _forward(self):
                if len(self.path) > _MAX_REQUEST_TARGET_BYTES:
                    self._reject(414)
                    return
                if self.command.upper() == "CONNECT":
                    self._forward_connect()
                    return
                try:
                    request_url = urlsplit(self.path)
                except ValueError:
                    self._reject(400)
                    return
                if request_url.scheme == "http" and request_url.netloc:
                    self._reject(403)
                    return
                if request_url.scheme or request_url.netloc:
                    self._reject(403)
                    return
                self._forward_gemini()

            def _resolve_public_target(self, hostname: str, port: int):
                host = (hostname or "").rstrip(".").lower()
                if (not host or len(host) > 253 or any(ord(char) < 33 for char in host)
                        or "%" in host
                        or host == "localhost" or host.endswith((
                            ".localhost", ".local", ".internal", ".home", ".lan",
                            ".corp", ".intranet", ".private",
                        ))):
                    return None
                if host not in self.server.allowed_egress_hosts:
                    return None
                try:
                    literal = ipaddress.ip_address(host.split("%", 1)[0])
                except ValueError:
                    literal = None
                if literal is not None:
                    literal = literal.ipv4_mapped or literal
                    if not literal.is_global or literal in self.server.local_addresses:
                        return None
                    try:
                        return socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
                    except OSError:
                        return None
                try:
                    records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
                except OSError:
                    return None
                if not records or len(records) > 16:
                    return None
                for family, _socktype, _proto, _canonname, sockaddr in records:
                    try:
                        address = ipaddress.ip_address(sockaddr[0].split("%", 1)[0])
                    except ValueError:
                        return None
                    address = address.ipv4_mapped or address
                    if not address.is_global or address in self.server.local_addresses:
                        return None
                return records

            def _open_public_socket(self, records):
                last_error = None
                for family, socktype, proto, _canonname, sockaddr in records:
                    upstream = socket.socket(family, socktype, proto)
                    upstream.settimeout(min(upstream_timeout, 5.0))
                    try:
                        # Connect to the already-validated numeric address so a
                        # second DNS lookup cannot rebind the target to a private IP.
                        upstream.connect(sockaddr)
                        upstream.settimeout(60)
                        return upstream
                    except OSError as exc:
                        last_error = exc
                        upstream.close()
                if last_error:
                    raise last_error
                raise OSError("No public address was available")

            def _forward_https_request(self, expected_host: str, records):
                request_line = self.rfile.readline(_MAX_REQUEST_TARGET_BYTES + 1025)
                if (not request_line or len(request_line) > _MAX_REQUEST_TARGET_BYTES + 1024
                        or not request_line.endswith(b"\r\n")):
                    self._reject(400)
                    return
                try:
                    method, path, version = request_line[:-2].decode("ascii").split(" ")
                except (UnicodeDecodeError, ValueError):
                    self._reject(400)
                    return
                if (version != "HTTP/1.1" or not re.fullmatch(r"[A-Z]{1,16}", method)
                        or not path.startswith("/") or path.startswith("//")
                        or "#" in path or "\\" in path
                        or any(ord(char) < 32 or ord(char) == 127 for char in path)
                        or len(path) > _MAX_REQUEST_TARGET_BYTES):
                    self._reject(400)
                    return

                header_fields = []
                header_bytes = 0
                while True:
                    line = self.rfile.readline(8193)
                    header_bytes += len(line)
                    if (not line or len(line) > 8192 or header_bytes > 65536
                            or not line.endswith(b"\r\n")):
                        self._reject(400)
                        return
                    if line == b"\r\n":
                        break
                    if line[:1] in (b" ", b"\t") or b":" not in line:
                        self._reject(400)
                        return
                    raw_name, raw_value = line[:-2].split(b":", 1)
                    try:
                        name = raw_name.decode("ascii").lower()
                        value = raw_value.decode("latin-1").strip()
                    except UnicodeDecodeError:
                        self._reject(400)
                        return
                    if (not re.fullmatch(r"[!#$%&'*+.^_`|~0-9a-z-]+", name)
                            or any(ord(char) < 32 and char != "\t" for char in value)):
                        self._reject(400)
                        return
                    header_fields.append((name, value))

                headers = {}
                for name, value in header_fields:
                    headers.setdefault(name, []).append(value)
                if len(headers.get("host", [])) != 1:
                    self._reject(400)
                    return
                try:
                    authority = urlsplit("//" + headers["host"][0])
                    authority_port = authority.port
                except ValueError:
                    self._reject(400)
                    return
                if (authority.username or authority.password or authority.path or authority.query
                        or authority.fragment or not authority.hostname
                        or authority.hostname.rstrip(".").lower() != expected_host.rstrip(".").lower()
                        or authority_port not in (None, 443)):
                    self._reject(421)
                    return

                if method not in {"GET", "HEAD", "OPTIONS", "POST"}:
                    self._reject(405)
                    return
                if method == "POST":
                    request_path = urlsplit(path).path.lower()
                    if not (request_path.endswith("/git-upload-pack")
                            or request_path == "/git-upload-pack"):
                        self._reject(405)
                        return
                transfer_encoding = headers.get("transfer-encoding", [])
                content_lengths = headers.get("content-length", [])
                if len(content_lengths) > 1 or (transfer_encoding and content_lengths):
                    self._reject(400)
                    return
                expect = headers.get("expect", [])
                if expect:
                    if len(expect) != 1 or expect[0].lower() != "100-continue":
                        self._reject(417)
                        return
                    self.wfile.write(b"HTTP/1.1 100 Continue\r\n\r\n")
                    self.wfile.flush()
                body = b""
                if transfer_encoding:
                    if len(transfer_encoding) != 1 or transfer_encoding[0].lower() != "chunked":
                        self._reject(400)
                        return
                    body = self._read_chunked_body()
                    if body is None:
                        return
                elif content_lengths:
                    try:
                        if not re.fullmatch(r"[0-9]{1,10}", content_lengths[0]):
                            raise ValueError
                        body_length = int(content_lengths[0])
                    except ValueError:
                        self._reject(400)
                        return
                    if body_length < 0 or body_length > _MAX_REQUEST_BYTES:
                        self._reject(413)
                        return
                if content_lengths:
                    body = self.rfile.read(body_length) if body_length else b""
                    if len(body) != body_length:
                        self._reject(400)
                        return

                upstream_context = ssl.create_default_context()
                upstream = http.client.HTTPSConnection(
                    expected_host, port=443,
                    timeout=min(upstream_timeout, 60.0),
                    context=upstream_context,
                )
                try:
                    upstream_socket = self._open_public_socket(records)
                    try:
                        upstream.sock = upstream_context.wrap_socket(
                            upstream_socket, server_hostname=expected_host
                        )
                    except BaseException:
                        upstream_socket.close()
                        raise
                    upstream.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
                    safe_request_headers = {
                        "accept", "accept-encoding", "content-type", "git-protocol",
                        "if-modified-since", "if-none-match", "range", "user-agent",
                    }
                    for name, value in header_fields:
                        if name in safe_request_headers:
                            upstream.putheader(name, value)
                    upstream.putheader("Host", expected_host)
                    if body:
                        upstream.putheader("Content-Length", str(len(body)))
                    upstream.putheader("Connection", "close")
                    upstream.endheaders(body if body else None)
                    response = upstream.getresponse()
                    response_length = response.getheader("Content-Length")
                    if response_length is not None:
                        try:
                            response_length = int(response_length)
                        except ValueError:
                            self._reject(502)
                            return
                        if response_length < 0 or response_length > _MAX_RESPONSE_BYTES:
                            self._reject(502)
                            return

                    self.send_response(response.status, http.client.responses.get(response.status, ""))
                    forwarded_headers = []
                    for name, value in response.getheaders():
                        lowered = name.lower()
                        if lowered in _HOP_BY_HOP_HEADERS or lowered in {"set-cookie", "content-length"}:
                            continue
                        if lowered in {
                            "accept-ranges", "cache-control", "content-encoding", "content-range",
                            "content-type", "etag", "last-modified", "location", "retry-after", "vary",
                        }:
                            if (re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name)
                                    and not any(ord(char) < 32 and char != "\t" for char in value)
                                    and "\x7f" not in value):
                                forwarded_headers.append((name, value))
                    for name, value in forwarded_headers:
                        self.send_header(name, value)
                    has_body = method != "HEAD" and response.status not in {204, 304} and not (100 <= response.status < 200)
                    if method == "HEAD" and response_length is not None:
                        self.send_header("Content-Length", str(response_length))
                    elif response.status == 304 and response_length is not None:
                        self.send_header("Content-Length", str(response_length))
                    elif response.status == 204:
                        pass
                    elif not has_body:
                        self.send_header("Content-Length", "0")
                    elif response_length is not None:
                        self.send_header("Content-Length", str(response_length))
                    else:
                        self.send_header("Transfer-Encoding", "chunked")
                    self.send_header("Connection", "close")
                    self.end_headers()

                    total = 0
                    while has_body:
                        chunk = response.read(64 * 1024)
                        if not chunk:
                            break
                        total += len(chunk)
                        if total > _MAX_RESPONSE_BYTES:
                            self.close_connection = True
                            break
                        if response_length is None:
                            self.wfile.write(f"{len(chunk):X}\r\n".encode("ascii"))
                            self.wfile.write(chunk + b"\r\n")
                        else:
                            self.wfile.write(chunk)
                    if has_body and response_length is None and total <= _MAX_RESPONSE_BYTES:
                        self.wfile.write(b"0\r\n\r\n")
                    self.wfile.flush()
                finally:
                    upstream.close()

            def _forward_connect(self):
                self.close_connection = True
                response_started = False
                try:
                    target = urlsplit("//" + self.path)
                    port = target.port
                    if (target.path or target.query or target.fragment or target.username
                            or target.password or port != 443):
                        self._reject(403)
                        return
                    expected_host = (target.hostname or "").rstrip(".").lower()
                    records = self._resolve_public_target(expected_host, port)
                    if records is None:
                        self._reject(403)
                        return
                    if self.server.tls_context is None:
                        self._reject(403)
                        return
                    self.send_response(200, "Connection Established")
                    self.send_header("Proxy-Agent", "AISDO")
                    self.end_headers()
                    response_started = True
                    self.connection.settimeout(10)
                    self.connection = self.server.tls_context.wrap_socket(
                        self.connection, server_side=True
                    )
                    self.connection.settimeout(60)
                    self.rfile = self.connection.makefile("rb")
                    self.wfile = self.connection.makefile("wb")
                    self._forward_https_request(expected_host, records)
                except (OSError, ValueError, http.client.HTTPException):
                    if not response_started and not self.wfile.closed:
                        self._reject(502)

            def _forward_gemini(self):
                self.close_connection = True
                response_started = False
                try:
                    if len(self.path) > _MAX_REQUEST_TARGET_BYTES:
                        self._reject(414)
                        return
                    request_url = urlsplit(self.path)
                    if request_url.scheme or request_url.netloc:
                        self._reject(400)
                        return
                    api_path = request_url.path
                    if (not (api_path.startswith("/v1beta/") or api_path.startswith("/upload/v1beta/"))
                            or "\\" in api_path or "%" in api_path):
                        self._reject(404)
                        return
                    if any(part in {".", ".."} for part in api_path.split("/")):
                        self._reject(404)
                        return

                    try:
                        query = parse_qsl(
                            request_url.query, keep_blank_values=True, max_num_fields=100
                        )
                    except ValueError:
                        self._reject(400)
                        return
                    supplied_key = self.headers.get("x-goog-api-key", "")
                    forwarded_query = []
                    query_key = ""
                    for name, value in query:
                        if name.lower() == "key":
                            query_key = value
                        else:
                            forwarded_query.append((name, value))
                    if not supplied_key:
                        supplied_key = query_key
                    if (not supplied_key or not credentials["client_key"]
                            or not hmac.compare_digest(supplied_key, credentials["client_key"])):
                        self._reject(403)
                        return

                    method = self.command.upper()
                    if method not in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
                        self._reject(405)
                        return
                    transfer_encoding = self.headers.get("Transfer-Encoding", "").strip().lower()
                    content_length = self.headers.get("Content-Length")
                    if transfer_encoding and (transfer_encoding != "chunked" or content_length is not None):
                        self._reject(400)
                        return
                    self.connection.settimeout(60)
                    if self.headers.get("Expect", "").lower() == "100-continue":
                        self.send_response_only(100)
                        self.end_headers()
                    if transfer_encoding:
                        body = self._read_chunked_body()
                        if body is None:
                            return
                    else:
                        try:
                            body_length = int(content_length or "0")
                        except ValueError:
                            self._reject(400)
                            return
                        if body_length < 0 or body_length > _MAX_REQUEST_BYTES:
                            self._reject(413)
                            return
                        body = self.rfile.read(body_length) if body_length else None
                        if body_length and len(body) != body_length:
                            self._reject(400)
                            return

                    upstream_path = urlunsplit(("", "", api_path, urlencode(forwarded_query), ""))
                    upstream = http.client.HTTPSConnection(
                        _UPSTREAM_HOST, timeout=upstream_timeout
                    )
                    try:
                        upstream.putrequest(method, upstream_path, skip_accept_encoding=True)
                        for name, value in self.headers.items():
                            lowered = name.lower()
                            if lowered in _HOP_BY_HOP_HEADERS or lowered in {
                                "x-goog-api-key", "authorization", "cookie", "proxy-connection",
                            }:
                                continue
                            if lowered in _REQUEST_HEADERS or lowered.startswith("x-goog-upload-"):
                                upstream.putheader(name, value)
                        upstream.putheader("x-goog-api-key", credentials["api_key"])
                        if body is not None:
                            upstream.putheader("Content-Length", str(len(body)))
                        upstream.endheaders(body)
                        response = upstream.getresponse()
                        response_length = response.getheader("Content-Length")
                        if response_length is not None:
                            try:
                                response_length = int(response_length)
                            except ValueError:
                                self._reject(502)
                                return
                            if response_length < 0 or response_length > _MAX_RESPONSE_BYTES:
                                self._reject(502)
                                return
                        self.send_response(response.status)
                        response_started = True
                        for name, value in response.getheaders():
                            lowered = name.lower()
                            if lowered == "x-goog-upload-url":
                                value = self._rewrite_upload_url(value)
                                if not value:
                                    continue
                            if lowered in _RESPONSE_HEADERS or lowered.startswith("x-goog-upload-"):
                                self.send_header(name, value)
                        self.send_header("Connection", "close")
                        self.end_headers()
                        total_response_bytes = 0
                        while True:
                            remaining = _MAX_RESPONSE_BYTES - total_response_bytes
                            chunk = response.read(min(64 * 1024, remaining + 1))
                            if not chunk:
                                break
                            total_response_bytes += len(chunk)
                            if total_response_bytes > _MAX_RESPONSE_BYTES:
                                # Close the upstream and client streams as soon as
                                # an unbounded/chunked response exceeds the cap.
                                self.close_connection = True
                                break
                            self.wfile.write(chunk)
                    finally:
                        upstream.close()
                except (OSError, http.client.HTTPException, ValueError):
                    # Avoid returning upstream error text, which can include
                    # request metadata or provider diagnostics.
                    if not response_started and not self.wfile.closed:
                        self._reject(502)

            def _rewrite_upload_url(self, value: str) -> str:
                try:
                    target = urlsplit(value)
                    if (target.scheme != "https" or target.hostname != _UPSTREAM_HOST
                            or target.username or target.password
                            or not target.path.startswith("/upload/v1beta/")):
                        return ""
                    query_items = [
                        (name, item) for name, item in parse_qsl(
                            target.query, keep_blank_values=True, max_num_fields=100
                        ) if name.lower() != "key"
                    ]
                    query_items.append(("key", credentials["client_key"]))
                    query = urlencode(query_items)
                    return self.server.relay_base_url + target.path + ("?" + query if query else "")
                except (ValueError, AttributeError):
                    return ""

            def _read_chunked_body(self):
                body = bytearray()
                while True:
                    line = self.rfile.readline(1025)
                    if not line or len(line) > 1024 or not line.endswith(b"\r\n"):
                        self._reject(400)
                        return None
                    try:
                        size_text = line[:-2].split(b";", 1)[0].strip()
                        chunk_size = int(size_text, 16)
                    except ValueError:
                        self._reject(400)
                        return None
                    if chunk_size < 0 or chunk_size > _MAX_REQUEST_BYTES - len(body):
                        self._reject(413)
                        return None
                    if chunk_size == 0:
                        trailer_bytes = 0
                        while True:
                            trailer = self.rfile.readline(8193)
                            trailer_bytes += len(trailer)
                            if (not trailer or len(trailer) > 8192
                                    or trailer_bytes > 8192 or not trailer.endswith(b"\r\n")):
                                self._reject(400)
                                return None
                            if trailer == b"\r\n":
                                return bytes(body)
                    chunk = self.rfile.read(chunk_size)
                    if len(chunk) != chunk_size or self.rfile.read(2) != b"\r\n":
                        self._reject(400)
                        return None
                    body.extend(chunk)

            do_GET = _forward
            do_HEAD = _forward
            do_POST = _forward
            do_PUT = _forward
            do_PATCH = _forward
            do_DELETE = _forward
            do_OPTIONS = _forward
            do_CONNECT = _forward

        class PrivateUnixServer(ThreadingHTTPServer):
            daemon_threads = True
            allow_reuse_address = False

            def __init__(self, *args, **kwargs):
                self._request_slots = threading.BoundedSemaphore(4)
                self._ready = threading.Event()
                super().__init__(*args, **kwargs)

            def service_actions(self):
                self._ready.set()

            def get_request(self):
                request, client_address = super().get_request()
                request.settimeout(60)
                return request, client_address

            def process_request(self, request, client_address):
                if not self._request_slots.acquire(blocking=False):
                    self.shutdown_request(request)
                    return
                try:
                    super().process_request(request, client_address)
                except BaseException:
                    self._request_slots.release()
                    raise

            def process_request_thread(self, request, client_address):
                try:
                    super().process_request_thread(request, client_address)
                finally:
                    self._request_slots.release()

            def server_bind(self):
                super().server_bind()
                if self.address_family == socket.AF_UNIX:
                    os.chmod(self.server_address, 0o600)
                else:
                    self.server_address = ("127.0.0.1", self.server_address[1])

        if socket_path:
            PrivateUnixServer.address_family = socket.AF_UNIX
            server = PrivateUnixServer(socket_path, Handler)
            server.local_addresses = _host_interface_addresses()
            server.allowed_egress_hosts = _agent_egress_allowlist()
            return server
        PrivateUnixServer.address_family = socket.AF_INET
        server = PrivateUnixServer(("127.0.0.1", 0), Handler)
        server.local_addresses = _host_interface_addresses()
        server.allowed_egress_hosts = _agent_egress_allowlist()
        return server

    def __enter__(self):
        self._thread = threading.Thread(
            target=lambda: self._server.serve_forever(poll_interval=0.1), daemon=True
        )
        self._thread.start()
        if not self._server._ready.wait(timeout=2):
            self._server.server_close()
            self._credentials.update(api_key="", client_key="")
            if self._tls_directory:
                self._tls_directory.cleanup()
                self._tls_directory = None
            if self._socket_directory:
                self._socket_directory.cleanup()
            raise RuntimeError("Could not start the local Gemini relay")
        return self

    def __exit__(self, _exc_type, _exc_value, _traceback):
        self._server.shutdown()
        self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2)
        self._credentials.update(api_key="", client_key="")
        self.client_key = ""
        self.base_url = ""
        self.socket_path = ""
        self.egress_ca_cert_path = ""
        self.egress_ca_bundle_path = ""
        if self._tls_directory:
            self._tls_directory.cleanup()
            self._tls_directory = None
        if self._socket_directory:
            self._socket_directory.cleanup()
