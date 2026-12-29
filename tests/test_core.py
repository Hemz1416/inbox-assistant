import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from inbox_assistant import ModelError, ask_ollama, process

REFUND = Path("samples/refund.txt").read_text()
OUTAGE = Path("samples/outage.txt").read_text()
GOOD = {"name": "Priya Menon", "request": "Please refund the second payment.", "urgency": "normal"}


def test_rules_read_a_normal_email():
    ticket = process(REFUND)
    assert (ticket.name, ticket.request) == (GOOD["name"], GOOD["request"])
    assert ticket.urgency == "normal" and not ticket.needs_review


def test_rules_spot_urgency():
    assert process(OUTAGE).urgency == "high"


def test_missing_name_is_flagged():
    assert process(Path("samples/no_name.txt").read_text()).problems == ["no name found"]


def test_good_model_answer_is_accepted():
    ticket = process(REFUND, lambda email: GOOD)
    assert ticket.source == "model" and not ticket.needs_review


@pytest.mark.parametrize("change,problem", [
    ({"name": "Rahul"}, "name is not in the email"),
    ({"request": "Cancel my account."}, "request is not a quote from the email"),
    ({"urgency": "extreme"}, "unknown urgency"),
    ({"name": None}, "no name found"),
])
def test_invented_answers_are_flagged(change, problem):
    assert problem in process(REFUND, lambda email: {**GOOD, **change}).problems


def test_model_that_misses_urgency_is_flagged():
    data = {"name": "Tom Baker", "request": "Can you fix this ASAP?", "urgency": "low"}
    assert process(OUTAGE, lambda email: data).needs_review


def test_model_failure_falls_back_to_rules():
    def broken(email):
        raise ModelError("offline")
    ticket = process(REFUND, broken)
    assert ticket.source == "rules" and ticket.name == "Priya Menon" and ticket.needs_review


def test_empty_email():
    assert process("").needs_review


@pytest.fixture
def server():
    """A stand-in for Ollama, so tests need no AI model."""
    state = {"content": json.dumps(GOOD)}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            state["sent"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"message": {"content": state["content"]}}).encode())

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    state["url"] = f"http://127.0.0.1:{httpd.server_port}"
    yield state
    httpd.shutdown()


def test_ollama_request_and_answer(server):
    assert ask_ollama(REFUND, url=server["url"]) == GOOD
    assert server["sent"]["messages"][1]["content"] == REFUND


@pytest.mark.parametrize("content", ["not json", "[1, 2]"])
def test_bad_ollama_answers(server, content):
    server["content"] = content
    with pytest.raises(ModelError):
        ask_ollama(REFUND, url=server["url"])


def test_ollama_not_running():
    with pytest.raises(ModelError):
        ask_ollama(REFUND, url="http://127.0.0.1:1")
