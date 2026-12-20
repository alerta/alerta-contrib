# SIGNL4 notification plugin

Send production alerts from Alerta to [SIGNL4](https://www.signl4.com/) for mobile push, SMS, voice calls, and on-call escalation.

The plugin opens a SIGNL4 alert the first time an open Alerta alert qualifies. It skips subsequent updates while that SIGNL4 alert is active. When Alerta closes the alert after a monitoring recovery or an operator action, the plugin resolves the corresponding SIGNL4 alert. A later recurrence can open a new SIGNL4 alert.

## Install

From the checkout containing this plugin, install into the same Python environment as Alerta Server:

```sh
python -m pip install ./plugins/signl4
```

If you installed Alerta Server with pipx, run this from the repository root:

```sh
pipx inject alerta-server "$PWD/plugins/signl4"
```

Append `signl4` to the existing `PLUGINS` list in the Alerta server configuration. With the standard plugins enabled, the setting would be:

```python
PLUGINS = ['remote_ip', 'reject', 'heartbeat', 'blackout', 'forwarder', 'signl4']
```

Set `SIGNL4_WEBHOOK_URL` in the Alerta server process environment to the full [SIGNL4 inbound webhook URL](https://docs.signl4.com/integrations/webhook/) for your team. The URL contains the integration secret. Restart Alerta Server after changing its configuration.

| Setting | Default | Purpose |
| --- | --- | --- |
| `SIGNL4_WEBHOOK_URL` | Required | Full webhook URL for the SIGNL4 team. |
| `SIGNL4_ENVIRONMENTS` | `Production` | Environments that can open a SIGNL4 alert. |
| `SIGNL4_SEVERITIES` | `major,critical` | Severities that can open a SIGNL4 alert. |
| `DASHBOARD_URL` | Optional | Alerta web console base URL for links in SIGNL4. |

Use comma-separated values without spaces for list environment variables, or Python lists in the server configuration. The plugin uses Alerta's default alarm model (`ALARM_MODEL = 'ALERTA'`).

The plugin stores delivery state in the `signl4Open` Alerta alert attribute and uses the stored Alerta alert ID for webhook correlation. On webhook failure, it logs the alert ID and leaves the delivery state available for the next eligible update. Delivery is synchronous. Concurrent updates and timeouts with an unknown delivery outcome can result in duplicate notifications.

## Test

Run the unit tests with Alerta Server, the plugin, and pytest installed:

```sh
python -m pytest -q plugins/signl4/test_signl4.py
```

For a live smoke test, point the Alerta CLI at a test Alerta server and configure the plugin with a SIGNL4 test team. Send the first command twice. Expect a single SIGNL4 alert. Then send the recovery and confirm the same SIGNL4 alert resolves.

```sh
alerta send -r signl4-test -e NodeDown -E Production -S Website -s major -t "Test server down"
alerta send -r signl4-test -e NodeDown -E Production -S Website -s normal -t "Test server recovered"
```

Send the `major` event again and verify a new SIGNL4 alert opens. Close it in the Alerta web console to verify operator-driven resolution.
