import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch

import pytest


@pytest.fixture
def twilio_sms(monkeypatch):
    monkeypatch.setenv('TWILIO_ACCOUNT_SID', 'ACtest')
    monkeypatch.setenv('TWILIO_AUTH_TOKEN', 'token')
    monkeypatch.setenv('TWILIO_TO_NUMBER', '+15555555,+4471234567,+4915123456')
    monkeypatch.setenv('TWILIO_FROM_NUMBER', '+15550000')

    # the twilio package is not a test requirement
    exceptions = MagicMock(TwilioRestException=type(
        'TwilioRestException', (Exception,), {}))
    modules = {
        'twilio': MagicMock(),
        'twilio.base': MagicMock(),
        'twilio.base.exceptions': exceptions,
        'twilio.rest': MagicMock(),
    }
    with patch.dict(sys.modules, modules):
        sys.modules.pop('alerta_twilio_sms', None)
        import alerta_twilio_sms
        yield alerta_twilio_sms


@pytest.fixture
def alert():
    return SimpleNamespace(
        repeat=False,
        environment='Production',
        severity='major',
        service=['Web', 'Shop'],
        resource='web01',
        event='NodeDown',
    )


TEXT = 'Production: Major alert for Web,Shop - web01 is NodeDown'


def test_every_recipient_gets_the_alert_text(twilio_sms, alert):
    twilio_sms.SendSMSMessage().post_receive(alert)

    create = twilio_sms.Client.return_value.messages.create
    assert create.call_args_list == [
        call(body=TEXT, to='+15555555', from_='+15550000'),
        call(body=TEXT, to='+4471234567', from_='+15550000'),
        call(body=TEXT, to='+4915123456', from_='+15550000'),
    ]


def test_failed_recipient_does_not_stop_the_others(twilio_sms, alert):
    create = twilio_sms.Client.return_value.messages.create
    create.side_effect = [
        twilio_sms.TwilioRestException('invalid number'),
        SimpleNamespace(sid='SM1'),
        SimpleNamespace(sid='SM2'),
    ]

    twilio_sms.SendSMSMessage().post_receive(alert)

    assert [c[1]['body'] for c in create.call_args_list] == [TEXT] * 3
