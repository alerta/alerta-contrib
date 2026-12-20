from types import SimpleNamespace
from unittest.mock import patch

import pytest
import requests
from alerta_signl4 import Signl4

WEBHOOK_URL = 'https://connect.signl4.com/webhook/test-secret'


@pytest.fixture
def alert():
    return SimpleNamespace(
        id='stored-alert-id',
        last_receive_id='latest-event-id',
        status='open',
        resource='web01',
        event='NodeDown',
        severity='major',
        environment='Production',
        text='Server is down.',
        attributes={},
    )


@pytest.fixture
def webhook(monkeypatch):
    monkeypatch.setenv('SIGNL4_WEBHOOK_URL', WEBHOOK_URL)
    monkeypatch.delenv('SIGNL4_ENVIRONMENTS', raising=False)
    monkeypatch.delenv('SIGNL4_SEVERITIES', raising=False)
    monkeypatch.delenv('DASHBOARD_URL', raising=False)
    with patch('alerta_signl4.requests.post', return_value=SimpleNamespace(status_code=200)) as post:
        yield post


def test_page_once_across_duplicate_and_severity_upgrade(alert, webhook):
    plugin = Signl4()

    assert plugin.post_receive(
        alert, config={'DASHBOARD_URL': 'https://alerta.example.com/'}) is alert
    webhook.assert_called_once_with(
        WEBHOOK_URL,
        json={
            'Title': 'web01: NodeDown',
            'Message': 'Server is down.',
            'Environment': 'Production',
            'Severity': 'major',
            'Resource': 'web01',
            'Event': 'NodeDown',
            'X-S4-ExternalID': alert.id,
            'X-S4-Status': 'new',
            'Alerta': 'https://alerta.example.com/#/alert/stored-alert-id',
        },
        timeout=3,
        allow_redirects=False,
    )

    assert Signl4().post_receive(alert) is None
    alert.severity = 'critical'
    assert plugin.post_receive(alert) is None
    assert webhook.call_count == 1


@pytest.mark.parametrize(
    'attribute,value',
    [('status', 'blackout'), ('status', 'shelved'), ('status', 'closed'),
     ('environment', 'Development'), ('severity', 'warning')],
)
def test_ineligible_alert_does_not_page(alert, webhook, attribute, value):
    setattr(alert, attribute, value)

    assert Signl4().post_receive(alert) is None
    webhook.assert_not_called()


def test_alert_can_page_when_severity_first_qualifies(alert, webhook):
    plugin = Signl4()
    alert.severity = 'warning'
    assert plugin.post_receive(alert) is None

    alert.severity = 'critical'
    assert plugin.post_receive(alert) is alert
    assert webhook.call_count == 1


def test_recovery_resolves_same_alert_and_recurrence_pages_again(alert, webhook):
    plugin = Signl4()
    plugin.post_receive(alert)

    alert.status = 'closed'
    alert.severity = 'normal'
    assert plugin.post_receive(alert) is alert
    assert plugin.post_receive(alert) is None

    alert.status = 'open'
    alert.severity = 'major'
    assert plugin.post_receive(alert) is alert

    payloads = [call.kwargs['json'] for call in webhook.call_args_list]
    assert [payload['X-S4-Status']
            for payload in payloads] == ['new', 'resolved', 'new']
    assert all(payload['X-S4-ExternalID'] == alert.id for payload in payloads)


def test_close_hook_uses_requested_status_and_resolves_only_once(alert, webhook):
    plugin = Signl4()
    plugin.post_receive(alert)

    assert plugin.status_change(alert, 'ack', '') is None
    assert plugin.status_change(alert, 'closed', 'Closed by operator') is alert
    alert.status = 'closed'
    assert plugin.post_receive(alert) is None

    assert webhook.call_count == 2
    assert webhook.call_args.kwargs['json'] == {
        'X-S4-ExternalID': alert.id,
        'X-S4-Status': 'resolved',
    }


@pytest.mark.parametrize('status_code', [302, 500])
def test_failed_create_can_retry(alert, webhook, status_code):
    plugin = Signl4()
    webhook.side_effect = [
        SimpleNamespace(status_code=status_code),
        SimpleNamespace(status_code=200),
    ]

    assert plugin.post_receive(alert) is None
    assert plugin.post_receive(alert) is alert
    assert webhook.call_count == 2


def test_failed_resolution_can_retry_without_logging_secret(alert, webhook, caplog):
    webhook.side_effect = [
        SimpleNamespace(status_code=200),
        requests.Timeout(WEBHOOK_URL),
        SimpleNamespace(status_code=200),
    ]
    plugin = Signl4()
    plugin.post_receive(alert)

    assert plugin.status_change(alert, 'closed', '') is None
    assert plugin.status_change(alert, 'closed', '') is alert
    assert plugin.status_change(alert, 'closed', '') is None
    assert webhook.call_count == 3
    assert 'test-secret' not in caplog.text


def test_incoming_delivery_attribute_is_discarded(alert, webhook):
    plugin = Signl4()
    alert.attributes = {'signl4Open': True, 'source': 'monitoring'}

    assert plugin.pre_receive(alert) is alert
    assert alert.attributes == {'source': 'monitoring'}
    assert plugin.post_receive(alert) is alert
    assert webhook.call_count == 1
