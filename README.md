# AI Network Troubleshooter

An educational project exploring how Python and AI can help investigate website connectivity problems using diagnostic evidence.

## Status

Planning and initial setup. The checklist below tracks the planned implementation.

## Project goal

When someone reports “I can’t open this website,” the tool will check where the request stops, show the evidence for each finding, and suggest a useful next test.

## Planned features

- Resolve the hostname to its IP addresses (DNS).
- Check whether a TCP connection opens to the selected port.
- Validate the TLS certificate when connecting over HTTPS.
- Record the HTTP response status and elapsed time.
- Save the results in JSON and interpret them with diagnostic rules.
- Add AI explanations that refer to individual checks and flag missing evidence.
- Display the results in a simple interface.

## Development roadmap

- [ ] Set up Python on Windows and run the first script.
- [ ] Implement the DNS, TCP, TLS, and HTTP checks.
- [ ] Save each check’s result, duration, and any error in JSON.
- [ ] Add rules that identify which step failed and suggest the next check.
- [ ] Build a local lab with reproducible faults.
- [ ] Add AI explanations and a user interface.
- [ ] Compare diagnoses with the known faults and document the results.

## Evaluation plan

| Lab scenario | What a useful report should say |
| --- | --- |
| Working service returns HTTP 200 | The page responded successfully during this check. |
| Hostname cannot be resolved | Name resolution failed. A possible next check is to verify the spelling and the DNS response. |
| Local service stopped and the port refuses the connection | The TCP connection was refused. Check whether the service is listening on the expected port. |
| Connection times out | The connection timed out. The cause needs more evidence, such as a server or firewall log. |
| Missing page returns HTTP 404 | The HTTP server responded. Check the requested path. |

For each case, compare the report with the known lab conditions and record any incorrect diagnosis or unsupported claim.

## Intended use

For learning and authorized troubleshooting. The first version will run read-only checks against one website or local service at a time.
