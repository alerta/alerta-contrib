from types import SimpleNamespace
from unittest.mock import patch

import alerta_geoip
import pytest
from alerta_geoip import GeoLocation

INTERNETDATA_ANSWER = {
    'ip': '86.128.7.160',
    'location': {'country': 'GB', 'country_name': 'United Kingdom', 'flag_emoji': '\U0001F1EC\U0001F1E7'},
    'asn': {'asn': 2856, 'name': 'British Telecommunications Limited'},
}
IPSTACK_ANSWER = {
    'ip': '86.128.7.160',
    'location': {'country_flag_emoji': '\U0001F1EC\U0001F1E7'},
}


@pytest.fixture
def alert():
    return SimpleNamespace(attributes={'ip': '86.128.7.160, 10.1.1.1'})


def lookup(monkeypatch, alert, url, key, answer):
    monkeypatch.setattr(alerta_geoip, 'GEOIP_URL', url)
    monkeypatch.setattr(alerta_geoip, 'GEOIP_ACCESS_KEY', key)
    with patch('alerta_geoip.requests.get', return_value=SimpleNamespace(json=lambda: answer)) as get:
        assert GeoLocation().pre_receive(alert) is alert
    return get


def test_internetdata_without_key(monkeypatch, alert):
    get = lookup(monkeypatch, alert, 'https://api.internetdata.io',
                 None, INTERNETDATA_ANSWER)

    get.assert_called_once_with('https://api.internetdata.io/86.128.7.160',
                                headers={'Content-type': 'application/json'}, timeout=2)
    assert alert.attributes == {
        'geoip': INTERNETDATA_ANSWER, 'country': '\U0001F1EC\U0001F1E7'}


def test_internetdata_key_is_a_bearer_token(monkeypatch, alert):
    get = lookup(monkeypatch, alert, 'https://api.internetdata.io/',
                 'secret', INTERNETDATA_ANSWER)

    get.assert_called_once_with('https://api.internetdata.io/86.128.7.160',
                                headers={'Content-type': 'application/json',
                                         'Authorization': 'Bearer secret'},
                                timeout=2)


def test_ipstack_unchanged(monkeypatch, alert):
    get = lookup(monkeypatch, alert, 'http://api.ipstack.com',
                 'secret', IPSTACK_ANSWER)

    get.assert_called_once_with('http://api.ipstack.com/86.128.7.160?access_key=secret',
                                headers={'Content-type': 'application/json'}, timeout=2)
    assert alert.attributes == {
        'geoip': IPSTACK_ANSWER, 'country': '\U0001F1EC\U0001F1E7'}
