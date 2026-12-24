import queue
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import MagicMock

import pytest
import urlmon


class Handler(BaseHTTPRequestHandler):

    RESPONSES = {
        '/ok': (200, 'text/html; charset=utf-8', 'first line\nall systems g\u00f6'.encode()),
        '/latin1': (200, 'text/html; charset=iso-8859-1', 'g\u00f6'.encode('latin-1')),
        '/unknown-charset': (200, 'text/html; charset=nope', b'all systems go'),
        '/missing': (404, 'text/html', b'not here'),
        '/broken': (503, 'text/html', b'maintenance'),
    }

    def do_GET(self):
        self.reply(*self.RESPONSES[self.path])

    def do_POST(self):
        self.reply(200, 'application/json',
                   self.rfile.read(int(self.headers['Content-Length'])))

    def reply(self, status, content_type, body):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture(scope='module')
def server():
    httpd = HTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield 'http://127.0.0.1:%d' % httpd.server_port
    httpd.shutdown()
    httpd.server_close()


def run_checks(*checks):
    """Run the checks in one worker thread and return the alerts it sent."""
    api = MagicMock()
    checks_queue = queue.Queue()
    for check in checks:
        check = dict(resource='web', environment='Production',
                     service=['Web'], **check)
        checks_queue.put((check, time.time()))
    checks_queue.put(None)
    worker = urlmon.WorkerThread(checks_queue, api)
    worker.daemon = True
    worker.start()
    worker.join(30)
    return [(c[1]['event'], c[1]['value']) for c in api.send_alert.call_args_list]


@pytest.mark.parametrize('path,search,event', [
    ('/ok', 'systems g\u00f6', 'HttpResponseOK'),
    ('/ok', 'no such text', 'HttpContentError'),
    ('/latin1', '^g\u00f6$', 'HttpResponseOK'),
    ('/unknown-charset', 'systems go', 'HttpResponseOK'),
])
def test_search(server, path, search, event):
    alerts = run_checks({'url': server + path, 'search': search})
    assert [a[0] for a in alerts] == [event]


def test_worker_goes_on_after_search(server):
    check = {'url': server + '/ok', 'search': 'first'}
    assert len(run_checks(check, check)) == 2


@pytest.mark.parametrize('path,alert', [
    ('/missing', ('HttpClientError', 'Not Found (404)')),
    ('/broken', ('HttpServerError', 'Service Unavailable (503)')),
])
def test_error_status(server, path, alert):
    assert run_checks({'url': server + path}) == [alert]


def test_status_regex_matches_error_status(server):
    check = {'url': server + '/broken', 'status_regex': '^503$'}
    assert run_checks(check) == [
        ('HttpResponseRegexOK', 'Service Unavailable (503)')]
    alerts = run_checks(dict(check, search='maintenance'),
                        dict(check, search='welcome'))
    assert [a[0] for a in alerts] == [
        'HttpResponseRegexOK', 'HttpContentError']


def test_post(server):
    alerts = run_checks(
        {'url': server + '/', 'post': {'ping': 1}, 'search': '"ping": 1'})
    assert [a[0] for a in alerts] == ['HttpResponseOK']


def test_connection_error():
    [(event, value)] = run_checks({'url': 'http://127.0.0.1:1/'})
    assert event == 'HttpConnectionError'
    assert 'refused' in value
