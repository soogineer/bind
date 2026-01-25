import socket
import json

class MiniHTTPServer:
    def __init__(self, host="0.0.0.0", port=12345):
        self.host = host
        self.port = port


    def start(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((self.host, self.port))
        s.listen(50)
        print(f"Listening on http://{self.host}:{self.port}")

        while True:
            conn, addr = s.accept()
            try:
                self.handle_connection(conn)
            finally:
                conn.close()

    # Connection handler
    def handle_connection(self, conn: socket.socket):
        raw = conn.recv(8192)
        if not raw:
            return

        try:
            request = self.parse_http_request(conn, raw)
            method = request["method"]
            path = request["path"]

            if path != "/api/stats/fuel_efficiency":
                self.send_json(conn, 404, {"detail": "Not Found"})
                return


            if method == "GET":
                result = self.handle_get(request["query"])
                self.send_json(conn, 200, result)
                return

            if method == "POST":
                result = self.handle_post(request["json"])
                self.send_json(conn, 200, result)
                return

            self.send_json(conn, 405, {"ok": False, "error": "method not allowed"})

        except Exception as e:
            self.send_json(conn, 400, {
                "ok": False,
                "error": "bad request",
                "detail": str(e)
            })



    def parse_http_request(self, conn, raw: bytes):
        head, _, body_part = raw.partition(b"\r\n\r\n")
        lines = head.split(b"\r\n")

        request_line = lines[0].decode()
        method, path, query = self.parse_request_line(request_line)

        headers = self.parse_headers(lines[1:])

        body = b""
        json_payload = None

        if method == "POST":
            length = int(headers.get("content-length", "0"))
            body = self.recv_exact(conn, body_part, length)
            if length > 0:
                json_payload = json.loads(body.decode())

        return {
            "method": method,
            "path": path,
            "query": query,
            "headers": headers,
            "json": json_payload,
        }

    def parse_request_line(self, request_line: str):
        parts = request_line.split()
        if len(parts) < 2:
            raise ValueError("invalid request line")

        method = parts[0].upper()
        target = parts[1]

        if "?" in target:
            path, qs = target.split("?", 1)
        else:
            path, qs = target, ""

        return method, path, self.parse_query_string(qs)

    def parse_headers(self, header_lines):
        headers = {}
        for line in header_lines:
            try:
                k, v = line.decode().split(":", 1)
                headers[k.strip().lower()] = v.strip()
            except ValueError:
                pass
        return headers

    def parse_query_string(self, qs: str):
        params = {}
        if not qs:
            return params
        for pair in qs.split("&"):
            if "=" in pair:
                k, v = pair.split("=", 1)
                params[k] = v
            else:
                params[pair] = ""
        return params

    def recv_exact(self, conn, already: bytes, n: int):
        body = already
        while len(body) < n:
            chunk = conn.recv(min(8192, n - len(body)))
            if not chunk:
                break
            body += chunk
        return body

    def handle_get(self, query_params):
        return {
            "tname": query_params.get("tname"),
            "start_date": query_params.get("start_date"),
            "end_date": query_params.get("end_date"),
            "value": 0.0
        }


    def handle_post(self, json_payload: dict):
        return {
            "ok": True,
            "method": "POST",
            "payload": json_payload
        }

    def send_json(self, conn, status_code: int, body_obj: dict):
        reason = {
            200: "OK",
            400: "Bad Request",
            404: "Not Found",
            405: "Method Not Allowed"
        }.get(status_code, "OK")

        body = json.dumps(body_obj, ensure_ascii=False).encode("utf-8")

        headers = [
            f"HTTP/1.1 {status_code} {reason}",
            "Content-Type: application/json; charset=utf-8",
            f"Content-Length: {len(body)}",
            "Connection: close",
            "",
            "",
        ]
        response = "\r\n".join(headers).encode("utf-8") + body
        conn.sendall(response)


if __name__ == "__main__":
    server = MiniHTTPServer(port=12345)
    server.start()

