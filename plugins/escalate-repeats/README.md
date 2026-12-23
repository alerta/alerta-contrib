Escalate Repeats Plugin
=======================

Raise the severity of an alert that keeps repeating. For example, a
`warning` that has repeated 10 times becomes `major`.

The plugin changes the severity before the alert is stored, so an
escalation is a normal severity change: it is recorded in the alert
history, sets the trend to "more severe" and runs the status-change
hooks of other plugins. Under the default alarm model, it also reopens
an alert that was acknowledged.

An escalated alert stays escalated while the source keeps sending the
original severity. Any other severity from the source replaces it as
usual, and a `normal` closes it.

Installation
------------

Clone the GitHub repo and run:

    $ pip install ./plugins/escalate-repeats

Or, to install remotely from GitHub run:

    $ pip install git+https://github.com/alerta/alerta-contrib.git#subdirectory=plugins/escalate-repeats

Note: If Alerta is installed in a python virtual environment then plugins
need to be installed into the same environment for Alerta to dynamically
discover them.

Configuration
-------------

Add `escalate_repeats` to the list of enabled `PLUGINS` in the
`alertad.conf` server configuration file and set `ESCALATE_REPEATS_RULES`.

Each rule raises alerts of severity `from` to severity `to` on their
`duplicates`-th repeat. The first matching rule applies, so rules can
be chained to escalate in steps.

**Example**

```python
PLUGINS = ['escalate_repeats']
ESCALATE_REPEATS_RULES = [
    {'from': 'warning', 'to': 'minor', 'duplicates': 5},
    {'from': 'minor', 'to': 'major', 'duplicates': 10},
]
```

`ESCALATE_REPEATS_RULES` can also be set as an environment variable,
in JSON:

    ESCALATE_REPEATS_RULES='[{"from": "warning", "to": "major", "duplicates": 10}]'

An escalated alert has the attribute `escalatedFrom` set to the
severity the source sent.

Notes
-----

The plugin looks up the existing alert, which adds one or two database
queries for each alert received while rules are configured.

Escalating by age (open for longer than N hours) can't be done in a
plugin, because plugins only run when an alert is received or changed.

Troubleshooting
---------------

Restart Alerta API and confirm that the plugin has been loaded and enabled.

Set `DEBUG=True` in the `alertad.conf` configuration file and look for log
entries referencing `Escalating warning alert ... to major after 10 repeats`.

References
----------

  * Alerta plugins: https://docs.alerta.io/plugins.html
