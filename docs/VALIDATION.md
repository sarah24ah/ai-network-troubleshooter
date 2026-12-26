# Masarlens validation notes

The starting point was [the original main revision](https://github.com/sarah24ah/ai-network-troubleshooter/tree/a050fcf975d8af4b67f7f7db6237f9fd3f3f9f49). All 32 original tests passed before adding the dashboard. The Masarlens rename updated the CLI, HTTP client name, report filenames and local lab name. The report format and diagnostic rules remain unchanged. The diagnostic runner gained an optional address policy for hosting.

## Automated coverage

Run the suite from the extracted project folder.

```powershell
py -3 -m unittest discover -s tests -v
```

The full suite contains **79 tests**. Flask API tests need the optional cloud dependencies. The isolated HTTPS tests need the OpenSSL command. All requests use loopback services or controlled test doubles. The public test certificate and key in `tests/fixtures/` are exclusively for local automated tests. Never import them into your system trust store.

### Observed local results

- The working endpoint returned **HTTP 200**. The runner recognized the IP literal and skipped TLS for plain HTTP.
- The missing and unavailable endpoints returned **404** and **503**. Both produced an HTTP response and an attention finding.
- The redirect returned **302** without a follow-up request.
- The slow endpoint produced an HTTP timeout at **0.5 seconds** and returned **200** with a five-second budget.
- Resolving **localhost** used the system resolver and reached the working endpoint.
- A non-listening loopback port produced a refused TCP connection. Later checks were skipped.
- An untrusted local certificate failed verification before the HTTP check. Separate trusted-fixture tests checked HTTPS success and hostname mismatch.
- A controlled DNS failure skipped TCP, TLS and HTTP. No target traffic was required to generate the six demos.

The suite also covers input validation, query masking, request restrictions, busy handling and recovery from an internal error. Additional development checks exercised the JavaScript against the running Python API with test doubles for browser elements. Those checks covered lab actions, demo selection, history, JSON generation and error handling.

## Cloud validation

The cloud suite covers exact hostname approval, mixed public and restricted address results, DNS failure, certificate verification, input limits, busy responses, origin checks, rate limits and error handling. The isolated HTTPS case supplies a controlled DNS result and routes sockets to a local fixture. A temporary certificate verifies the expected name on both TLS connections. The observed HTTP status is 200.

The public availability suite tests input validation, rate limits across aliases, mixed and incomplete DNS answers, resolver failures and the absence of private evidence in exports. A loopback HTTPS server sends a redirect and a cookie. The test checks that the client sent just one HEAD request to the root, omitted credentials and did not follow the redirect. A second attempt with a mismatched hostname must fail before HTTP.

A separate Linux integration check started Gunicorn and exercised the served HTML and JavaScript in a DOM test environment. It covered the approved target picker, six demos, a refused target, a reserved test hostname with a DNS failure, history and JSON export. This checks behavior without a public deployment. Use the [release checklist](CLOUD_SETUP.md) to verify the actual hosting environment.

## Windows and browser checklist

The automated runs did not exercise a native Windows session or verify the rendered layout. Use this short acceptance check when reviewing the project on the target laptop.

- [ ] Extract to a folder with spaces in its name. Start the batch file and confirm the dashboard opens.
- [ ] Check that the target, timeout and run button are usable at the laptop’s normal display scaling.
- [ ] Run the working, missing and slow cases. Expand individual checks and compare the observations above.
- [ ] Switch to Demo, choose a failed TLS example and confirm HTTP is skipped. Export JSON and check that the source is `demo`.
- [ ] Return to Live test. Reopen a lab result in History and export it. Confirm the source is `local_lab` and a start time is present.
- [ ] Refresh and confirm the history is empty. Stop the program with Ctrl+C.
