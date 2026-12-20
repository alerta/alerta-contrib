import logging

import requests
from alerta.plugins import PluginBase

LOG = logging.getLogger('alerta.plugins.signl4')
DELIVERY_ATTRIBUTE = 'signl4Open'


class Signl4(PluginBase):
    def pre_receive(self, alert, **kwargs):
        # The plugin owns this attribute. A monitoring source must not overwrite it.
        alert.attributes.pop(DELIVERY_ATTRIBUTE, None)
        return alert

    def post_receive(self, alert, **kwargs):
        if alert.status == 'closed':
            return self._resolve(alert, **kwargs)

        if alert.status != 'open' or alert.attributes.get(DELIVERY_ATTRIBUTE):
            return None

        environments = self.get_config(
            'SIGNL4_ENVIRONMENTS', default=['Production'], type=list, **kwargs
        )
        severities = self.get_config(
            'SIGNL4_SEVERITIES', default=['major', 'critical'], type=list, **kwargs
        )
        if alert.environment not in environments or alert.severity not in severities:
            return None

        payload = {
            'Title': f'{alert.resource}: {alert.event}',
            'Message': alert.text or f'{alert.event} on {alert.resource}',
            'Environment': alert.environment,
            'Severity': alert.severity,
            'Resource': alert.resource,
            'Event': alert.event,
            'X-S4-ExternalID': alert.id,
            'X-S4-Status': 'new',
        }
        dashboard_url = self.get_config('DASHBOARD_URL', default='', **kwargs)
        if dashboard_url:
            payload['Alerta'] = f"{dashboard_url.rstrip('/')}/#/alert/{alert.id}"

        if self._send(payload, **kwargs):
            alert.attributes[DELIVERY_ATTRIBUTE] = True
            return alert
        return None

    def status_change(self, alert, status, text, **kwargs):
        if status == 'closed':
            return self._resolve(alert, **kwargs)
        return None

    def _resolve(self, alert, **kwargs):
        if not alert.attributes.get(DELIVERY_ATTRIBUTE):
            return None

        payload = {'X-S4-ExternalID': alert.id, 'X-S4-Status': 'resolved'}
        if self._send(payload, **kwargs):
            alert.attributes[DELIVERY_ATTRIBUTE] = False
            return alert
        return None

    def _send(self, payload, **kwargs):
        alert_id = payload['X-S4-ExternalID']
        url = self.get_config('SIGNL4_WEBHOOK_URL', **kwargs)
        if not url:
            LOG.warning('SIGNL4_WEBHOOK_URL is missing for alert %s', alert_id)
            return False

        try:
            response = requests.post(
                url, json=payload, timeout=3, allow_redirects=False)
        except requests.RequestException as error:
            # Exception messages can contain the webhook URL and its secret.
            LOG.warning('SIGNL4 request failed for alert %s (%s)',
                        alert_id, type(error).__name__)
            return False

        if 200 <= response.status_code < 300:
            return True

        LOG.warning('SIGNL4 returned HTTP %s for alert %s',
                    response.status_code, alert_id)
        return False
