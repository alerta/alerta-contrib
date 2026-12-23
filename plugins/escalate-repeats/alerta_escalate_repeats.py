import json
import logging

from alerta.plugins import PluginBase

LOG = logging.getLogger('alerta.plugins.escalate_repeats')

ESCALATED_FROM = 'escalatedFrom'


class EscalateRepeats(PluginBase):
    """
    Raise the severity of an alert that keeps repeating.
    """

    def pre_receive(self, alert, **kwargs):
        rules = self.get_config('ESCALATE_REPEATS_RULES',
                                default=[], type=json.loads, **kwargs)
        if not rules:
            return alert

        existing = alert.is_duplicate() or alert.is_correlated()
        if not existing:
            return alert

        sent = alert.severity
        escalated_from = existing.attributes.get(ESCALATED_FROM)
        if escalated_from == sent:
            # the source still sends the severity the alert was escalated from
            alert.severity = existing.severity
            alert.attributes[ESCALATED_FROM] = sent
        else:
            if escalated_from:
                alert.attributes[ESCALATED_FROM] = None
            if existing.severity != sent:
                return alert

        for rule in rules:
            if rule['from'] == alert.severity and existing.duplicate_count + 1 >= int(rule['duplicates']):
                LOG.info('Escalating %s alert %s to %s after %s repeats',
                         alert.severity, existing.id, rule['to'], rule['duplicates'])
                alert.severity = rule['to']
                alert.attributes[ESCALATED_FROM] = sent
                break

        return alert

    def post_receive(self, alert, **kwargs):
        return

    def status_change(self, alert, status, text, **kwargs):
        return
