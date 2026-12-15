# checkout-api: rules for agents

The checkout team's service. Every agent working in this repository follows these rules.
The team, the service and every name here are fictional.

- Python 3.12. Dependencies go in requirements.txt, pinned to exact versions.
- HTTP calls use the requests library with a 10-second timeout.
- Read configuration from environment variables; never hard-code a URL or a secret.
- Never print, log or commit secrets.
- Run `make test` before you say a change is done.
