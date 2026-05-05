from __future__ import annotations

import argparse
import base64
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from litebft_rs_store.gateway.server import GatewayService, build_gateway


class LiteBFTRequestHandler(BaseHTTPRequestHandler):
    gateway: GatewayService

    def _send_json(self, status: int, payload: dict[str, object]) -> None:
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, object]:
        content_length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(content_length) if content_length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def _send_error_payload(self, status: int, message: str) -> None:
        self._send_json(status, {"error": message})

    def log_message(self, format: str, *args: object) -> None:
        return

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        query = parse_qs(parsed.query)
        try:
            if path == "/health":
                self._send_json(HTTPStatus.OK, {"status": "ok"})
                return
            if path == "/cluster":
                self._send_json(HTTPStatus.OK, self.gateway.cluster_status())
                return
            if path == "/files":
                self._send_json(HTTPStatus.OK, {"files": self.gateway.list_files()})
                return
            if path.startswith("/files/"):
                parts = [part for part in path.split("/") if part]
                if len(parts) == 2:
                    file_id = parts[1]
                    mode = query.get("format", ["base64"])[0]
                    descriptor = self.gateway.get_descriptor(file_id)
                    payload = self.gateway.download_bytes(file_id)
                    if mode == "text":
                        self._send_json(
                            HTTPStatus.OK,
                            {
                                "file_id": file_id,
                                "version": descriptor.version,
                                "encoding": "utf-8",
                                "content": payload.decode("utf-8"),
                            },
                        )
                    else:
                        self._send_json(
                            HTTPStatus.OK,
                            {
                                "file_id": file_id,
                                "version": descriptor.version,
                                "encoding": "base64",
                                "content": base64.b64encode(payload).decode("ascii"),
                            },
                        )
                    return
                if len(parts) == 3 and parts[2] == "descriptor":
                    self._send_json(HTTPStatus.OK, self.gateway.get_descriptor(parts[1]).to_dict())
                    return
                if len(parts) == 3 and parts[2] == "audit":
                    self._send_json(
                        HTTPStatus.OK,
                        {"file_id": parts[1], "issues": self.gateway.audit(parts[1])},
                    )
                    return
            self._send_error_payload(HTTPStatus.NOT_FOUND, "endpoint not found")
        except FileNotFoundError as exc:
            self._send_error_payload(HTTPStatus.NOT_FOUND, f"file not found: {exc}")
        except Exception as exc:
            self._send_error_payload(HTTPStatus.INTERNAL_SERVER_ERROR, str(exc))

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        try:
            if path == "/files":
                payload = self._read_json()
                owner = str(payload.get("owner", "demo-user"))
                file_id = payload.get("file_id")
                file_id_str = str(file_id) if file_id is not None else None
                content = payload.get("content")
                encoding = str(payload.get("encoding", "base64"))
                if content is None:
                    raise ValueError("content is required")
                if encoding == "text":
                    raw = str(content).encode("utf-8")
                else:
                    raw = base64.b64decode(str(content).encode("ascii"))
                descriptor = self.gateway.upload_bytes(raw, owner=owner, file_id=file_id_str)
                response = {
                    "descriptor": descriptor.to_dict(),
                    "cluster": self.gateway.cluster_status(),
                }
                self._send_json(HTTPStatus.CREATED, response)
                return
            if path.startswith("/files/") and path.endswith("/repair"):
                parts = [part for part in path.split("/") if part]
                if len(parts) == 3:
                    descriptor = self.gateway.repair(parts[1])
                    self._send_json(HTTPStatus.OK, descriptor.to_dict())
                    return
            if path.startswith("/nodes/") and path.endswith("/activate"):
                parts = [part for part in path.split("/") if part]
                if len(parts) == 3:
                    payload = self._read_json()
                    active = bool(payload.get("active", True))
                    self._send_json(HTTPStatus.OK, self.gateway.set_node_active(parts[1], active))
                    return
            self._send_error_payload(HTTPStatus.NOT_FOUND, "endpoint not found")
        except FileNotFoundError as exc:
            self._send_error_payload(HTTPStatus.NOT_FOUND, f"file not found: {exc}")
        except KeyError as exc:
            self._send_error_payload(HTTPStatus.NOT_FOUND, f"node not found: {exc}")
        except Exception as exc:
            self._send_error_payload(HTTPStatus.BAD_REQUEST, str(exc))


def create_server(
    host: str = "127.0.0.1",
    port: int = 8080,
    node_count: int = 10,
    fault_tolerance: int | None = None,
    stripe_size: int = 1024 * 1024,
    data_dir: str = "data/demo-cluster",
) -> ThreadingHTTPServer:
    gateway = build_gateway(
        node_count=node_count,
        fault_tolerance=fault_tolerance,
        stripe_size=stripe_size,
        data_dir=data_dir,
    )
    handler = type("ConfiguredLiteBFTRequestHandler", (LiteBFTRequestHandler,), {"gateway": gateway})
    return ThreadingHTTPServer((host, port), handler)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--nodes", type=int, default=10)
    parser.add_argument("--fault-tolerance", type=int, default=None)
    parser.add_argument("--stripe-size", type=int, default=1024 * 1024)
    parser.add_argument("--data-dir", default="data/demo-cluster")
    args = parser.parse_args()

    server = create_server(
        host=args.host,
        port=args.port,
        node_count=args.nodes,
        fault_tolerance=args.fault_tolerance,
        stripe_size=args.stripe_size,
        data_dir=args.data_dir,
    )
    print(
        f"LiteBFT-RS Store API listening on http://{args.host}:{args.port} "
        f"with n={args.nodes}, f={args.fault_tolerance}, data_dir={args.data_dir}"
    )
    server.serve_forever()


if __name__ == "__main__":
    main()
