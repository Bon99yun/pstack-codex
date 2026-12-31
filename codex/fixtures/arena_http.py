"""Serve a single synthetic response to an isolated native CLI on loopback."""
import http.server
import json
import os
import socket
import subprocess
import sys
import threading
from contextlib import contextmanager
from pathlib import Path


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from strings(child)


def events(vendor, model, answer):
    if vendor == "openai":
        text = {"type": "message", "role": "assistant", "id": "m", "content": [{"type": "output_text", "text": answer}]}
        usage = {"input_tokens": 10, "input_tokens_details": {"cached_tokens": 0}, "output_tokens": 5,
                 "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": 15}
        return [{"type": "response.created", "response": {"id": "r"}},
                {"type": "response.output_item.done", "item": text},
                {"type": "response.completed", "response": {"id": "r", "usage": usage}}]
    msg = {"id": "m", "type": "message", "role": "assistant", "model": model, "content": [], "stop_reason": None,
           "stop_sequence": None, "usage": {"input_tokens": 10, "output_tokens": 1}}
    return [{"type": "message_start", "message": msg},
            {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
            {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": answer}},
            {"type": "content_block_stop", "index": 0}, {"type": "message_delta", "delta": {"stop_reason": "end_turn"},
                                                         "usage": {"output_tokens": 5}}, {"type": "message_stop"}]


@contextmanager
def serve(vendor, model, *, invalid=False):
    assert model in ({"gpt-6.2-sol"} if vendor == "openai" else {"claude-sonnet-5-5", "claude-opus-5-6"})
    seen = []

    class Server(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_response(426)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_POST(self):
            raw = self.rfile.read(int(self.headers["Content-Length"]))
            body = json.loads(raw)
            assert b"PRIVATE-" not in raw and b'"indices"' not in raw and body["model"] == model
            packets = []
            for text in strings(body):
                if text.startswith('{"task":'):
                    packets.append(json.loads(text))
            packet, = packets
            assert set(packet) == {"task", "entries", "instructions", "rubric"}
            labels = list(packet["entries"])
            answer = json.dumps({"scores": {k: [1, 1, 1] for k in labels}, "pick": labels[0],
                                 "reasons": dict.fromkeys(labels, "Checked"), "why": "Correct"})
            seen.append(packet)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Connection", "close")
            self.end_headers()
            for msg in events(vendor, model, "{}" if invalid else answer):
                header = "event: " + msg["type"] + "\n" if vendor == "anthropic" else ""
                self.wfile.write((header + "data: " + json.dumps(msg) + "\n\n").encode())

    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.server_port, seen
        finally:
            server.shutdown()
            thread.join()


def run(vendor, model, cmd):
    # Both the server and the child are in bwrap's fresh network namespace.
    assert [line.split(":")[0].strip() for line in Path("/proc/net/dev").read_text().splitlines()[2:]] == ["lo"]
    assert Path("/proc/net/route").read_text().splitlines()[1:] == []
    try:
        with socket.socket(socket.AF_UNIX):
            raise AssertionError("Unix socket permitted by filter")
    except PermissionError:
        pass
    with serve(vendor, model) as (port, seen):
        url = "http://127.0.0.1:" + str(port)
        env = dict(os.environ, HOME="/tmp/fixture", CODEX_HOME="/tmp/fixture/.codex")
        Path(env["CODEX_HOME"]).mkdir(parents=True)
        if vendor == "openai":
            env["OPENAI_API_KEY"] = "fixture"
            cmd[2:2] = ["-c", "openai_base_url=" + json.dumps(url + "/v1")]
        else:
            env.update(ANTHROPIC_API_KEY="fixture", ANTHROPIC_BASE_URL=url)
        subprocess.run(cmd, env=env, check=True, timeout=55)
        assert len(seen) == 1


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3:])
