import json
import os
import unittest
from unittest.mock import patch

from alerta.app import create_app, db, plugins
from alerta_escalate_repeats import EscalateRepeats


class EscalateRepeatsTestCase(unittest.TestCase):

    def setUp(self):
        self.rules = [{'from': 'warning', 'to': 'major', 'duplicates': 3}]
        self.app = create_app({
            'TESTING': True,
            'AUTH_REQUIRED': False,
            'PLUGINS': [],
            'ESCALATE_REPEATS_RULES': self.rules,
        })
        plugins.plugins['escalate_repeats'] = EscalateRepeats()
        self.client = self.app.test_client()
        self.alert = {
            'resource': 'web01',
            'event': 'SecurityUpdates',
            'environment': 'Production',
            'service': ['Web'],
        }

    def tearDown(self):
        plugins.plugins.clear()
        db.destroy()

    def send(self, severity, **kwargs):
        response = self.client.post(
            '/alert', json={**self.alert, **kwargs, 'severity': severity})
        self.assertEqual(response.status_code, 201, response.data)
        return json.loads(response.data.decode('utf-8'))['alert']

    def test_escalates_on_the_nth_repeat(self):
        for count in range(3):
            alert = self.send('warning')
            self.assertEqual(alert['severity'], 'warning')
            self.assertEqual(alert['duplicateCount'], count)

        alert = self.send('warning')
        self.assertEqual(alert['severity'], 'major')
        self.assertEqual(alert['previousSeverity'], 'warning')
        self.assertEqual(alert['trendIndication'], 'moreSevere')
        self.assertEqual(alert['attributes']['escalatedFrom'], 'warning')
        self.assertIn(('severity', 'major'), [
                      (h['type'], h['severity']) for h in alert['history']])

    def test_stays_escalated_while_the_source_repeats(self):
        for _ in range(4):
            self.send('warning')

        alert = self.send('warning')
        self.assertEqual(alert['severity'], 'major')
        self.assertEqual(alert['duplicateCount'], 1)

    def test_reopens_an_acknowledged_alert(self):
        for _ in range(3):
            alert = self.send('warning')
        response = self.client.put(
            f"/alert/{alert['id']}/action", json={'action': 'ack'})
        self.assertEqual(response.status_code, 200, response.data)

        alert = self.send('warning')
        self.assertEqual(alert['severity'], 'major')
        self.assertEqual(alert['status'], 'open')

    def test_another_severity_from_the_source_replaces_it(self):
        for _ in range(4):
            self.send('warning')

        alert = self.send('normal')
        self.assertEqual(alert['severity'], 'normal')
        self.assertEqual(alert['status'], 'closed')
        self.assertIsNone(alert['attributes'].get('escalatedFrom'))

        alert = self.send('warning')
        self.assertEqual(alert['severity'], 'warning')
        self.assertEqual(alert['status'], 'open')

    def test_source_severity_equal_to_the_escalated_one_ends_the_escalation(self):
        for _ in range(4):
            self.send('warning')

        alert = self.send('major')
        self.assertEqual(alert['severity'], 'major')
        self.assertIsNone(alert['attributes'].get('escalatedFrom'))

        alert = self.send('warning')
        self.assertEqual(alert['severity'], 'warning')

    def test_rules_chain(self):
        self.rules[:] = [
            {'from': 'warning', 'to': 'minor', 'duplicates': 2},
            {'from': 'minor', 'to': 'major', 'duplicates': 2},
        ]
        severities = [self.send('warning')['severity'] for _ in range(7)]
        self.assertEqual(
            severities, ['warning', 'warning', 'minor', 'minor', 'major', 'major', 'major'])

        alert = self.send('warning')
        self.assertEqual(alert['attributes']['escalatedFrom'], 'warning')

    def test_other_alerts_are_counted_separately(self):
        for _ in range(3):
            self.send('warning')

        alert = self.send('warning', resource='web02')
        self.assertEqual(alert['severity'], 'warning')
        self.assertEqual(alert['duplicateCount'], 0)

    def test_other_severities_are_not_escalated(self):
        for _ in range(5):
            alert = self.send('minor')
        self.assertEqual(alert['severity'], 'minor')
        self.assertEqual(alert['duplicateCount'], 4)

    def test_no_rules(self):
        self.rules.clear()
        for _ in range(5):
            alert = self.send('warning')
        self.assertEqual(alert['severity'], 'warning')
        self.assertEqual(alert['duplicateCount'], 4)

    def test_rules_from_the_environment(self):
        self.rules.clear()
        rules = json.dumps(
            [{'from': 'warning', 'to': 'critical', 'duplicates': 1}])
        with patch.dict(os.environ, {'ESCALATE_REPEATS_RULES': rules}):
            self.assertEqual(self.send('warning')['severity'], 'warning')
            self.assertEqual(self.send('warning')['severity'], 'critical')


if __name__ == '__main__':
    unittest.main()
