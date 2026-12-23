"""A stand-in for the four questions the template asks cPanel, with answers in the shape cPanel 134 gives."""
import http.server
import json
import socketserver
import ssl
import sys
import time

GB = 1024 ** 3


def certificate(name, days, own=0):
    return {"servername": name, "fqdns": [name], "certificate": {"not_after": int(time.time() + days * 86400 + 3600), "is_self_signed": own}}


def quiet():
    """An account with nothing to report, in the words cPanel 134 uses."""
    return {
        "ResourceUsage/get_usages": [
            {"id": "disk_usage", "usage": 5 * GB, "maximum": 20 * GB, "error": None},
            {"id": "bandwidth", "usage": str(20 * GB), "maximum": str(200 * GB), "error": None},
            {"id": "email_accounts", "usage": "2", "maximum": None, "error": None},
        ],
        "Quota/get_quota_info": {"inodes_used": 12535, "inode_limit": 400000, "under_inode_limit": "1"},
        "Email/list_pops_with_disk": [
            {"email": "info@example.com", "_diskused": "104857600", "_diskquota": "1073741824"},
            {"email": "sales@example.com", "_diskused": 5000, "_diskquota": 0},
        ],
        "SSL/installed_hosts": [certificate("example.com", 60), certificate("shop.example.com", 45)],
    }


class CPanel(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    data, asked = quiet(), []

    def do_GET(self):
        question = self.path.replace("/execute/", "", 1)
        self.asked.append(question)
        if self.headers["Authorization"] != "cpanel demo:TESTTOKEN":
            return self.answer(403, b"<html>Access denied</html>")
        found = self.data.get(question)
        if isinstance(found, str):
            return self.answer(200, json.dumps({"status": 0, "errors": [found], "data": None}).encode())
        self.answer(200, json.dumps({"status": 1, "errors": None, "data": found}).encode())

    def answer(self, status, body):
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


def serve(address, port, cert, key):
    server = Server((address, port), CPanel)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    return server


if __name__ == "__main__":
    where, _, on = sys.argv[1].rpartition(":")
    serve(where, int(on), sys.argv[2], sys.argv[3]).serve_forever()
