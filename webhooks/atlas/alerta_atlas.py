import hmac
import html
import logging
import os
from base64 import b64decode
from hashlib import sha1

from alerta.exceptions import RejectException
from alerta.models.alert import Alert
from alerta.webhooks import WebhookBase
from flask import request

LOG = logging.getLogger('alerta.webhooks.atlas')


class MongodbAtlasWebhook(WebhookBase):

    def incoming(self, path, query_string, payload):
        if not isinstance(payload, dict):
            raise ValueError('Invalid MongoDB Atlas webhook payload')
        atlas_alert = payload

        # If the webhook secret is provider,
        # We can validate that the webhook call is valid
        atlas_secret = os.environ.get('MONGODB_ATLAS_VALIDATION_SECRET')

        if atlas_secret:
            try:
                decoded_received_signature = b64decode(
                    request.headers.get('X-MMS-Signature', ''))
            except ValueError:
                raise RejectException("Webhook signature doesn't match")
            signed_body = hmac.new(atlas_secret.encode(
                'utf-8'), request.get_data(), sha1).digest()
            if not hmac.compare_digest(signed_body, decoded_received_signature):
                raise RejectException("Webhook signature doesn't match")

        if atlas_alert['status'] == 'OPEN':
            if request.headers.get('X-MMS-Event') == 'alert.inform':
                severity = 'informational'
            else:
                severity = os.environ.get(
                    'MONGODB_ATLAS_DEFAULT_ALERT_SEVERITY', 'warning')
        else:
            severity = 'normal'

        value = 'N/A'
        try:
            if 'number' in atlas_alert['currentValue']:
                value = round(atlas_alert['currentValue']['number'], 2)
        except (KeyError, TypeError):
            LOG.error('Unable to real alert currentValue')

        attributes = {
            'group-id': atlas_alert.get('groupId'),
            'metric-type': atlas_alert.get('typeName'),
            'host': atlas_alert.get('hostnameAndPort'),
            'Full Text': atlas_alert.get('humanReadable'),
            'Source Alert': '<a href="https://cloud.mongodb.com/api/atlas/v1.0/groups/{}/alerts/{}">{}</a>'.format(
                html.escape(str(atlas_alert.get('groupId'))), html.escape(str(atlas_alert.get('id'))), html.escape(str(atlas_alert.get('id'))))
        }

        event = 'AtlasEvent'
        if atlas_alert.get('typeName') == 'HOST_METRIC':
            event = atlas_alert.get('metricName', 'AtlasEvent')
        elif atlas_alert.get('typeName') == 'HOST':
            event = atlas_alert.get('eventTypeName', 'AtlasEvent')
        else:
            event = atlas_alert.get('metricName', 'AtlasEvent')

        return Alert(
            resource=atlas_alert['clusterName'],
            event=event,
            environment='Production',
            severity=severity,
            service=['MongoDBAtlas'],
            group='Databases',
            value=value,
            text='Cluster {} triggered {}'.format(
                atlas_alert['clusterName'], event),
            origin='mongodb-atlas',
            attributes=attributes,
            raw_data=str(payload)
        )
