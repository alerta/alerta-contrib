import logging
import os

import requests
from alerta.plugins import PluginBase

try:
    from alerta.plugins import app  # alerta >= 5.0
except ImportError:
    from alerta.app import app  # alerta < 5.0

LOG = logging.getLogger('alerta.plugins.ip2locationio')

IP2LOCATIONIO_URL = 'https://api.ip2location.io'
IP2LOCATIONIO_ACCESS_KEY = os.environ.get(
    'IP2LOCATIONIO_ACCESS_KEY') or app.config.get('IP2LOCATIONIO_ACCESS_KEY', None)


class IP2Locationio(PluginBase):

    def pre_receive(self, alert):

        if 'ip' in alert.attributes:
            ip_addr = alert.attributes['ip'].split(', ')[0]
            LOG.debug('IP2Location.io lookup for IP: %s', ip_addr)
        else:
            LOG.warning('IP address must be included as an alert attribute.')
            return alert

        try:
            r = requests.get(IP2LOCATIONIO_URL, params={'key': IP2LOCATIONIO_ACCESS_KEY, 'ip': ip_addr},
                             headers={'Content-type': 'application/json'}, timeout=2)
            LOG.debug('Result: %s', r.text)
            r.raise_for_status()
            ip2locationio_result = r.json()
            if 'country' in ip2locationio_result and 'language' in ip2locationio_result['country']:
                ip2locationio_result['country']['official_language'] = ip2locationio_result['country'].pop(
                    'language')
            alert.attributes.update(ip2locationio_result=ip2locationio_result)
        except requests.HTTPError as e:
            LOG.error('IP2Location.io lookup failed: HTTP %s',
                      e.response.status_code)
            raise RuntimeError(
                f'IP2Location.io lookup failed: HTTP {e.response.status_code}')
        except Exception as e:
            # requests exception messages include the request URL, which contains the API key
            LOG.error('IP2Location.io lookup failed: %s', type(e).__name__)
            raise RuntimeError(
                f'IP2Location.io lookup failed: {type(e).__name__}')

        return alert

    def post_receive(self, alert):
        return

    def status_change(self, alert, status, text):
        return
