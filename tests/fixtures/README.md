# Public test certificate

`localhost-cert.pem` and `localhost-key.pem` are synthetic, public test material.
They were generated for loopback-only automated tests. The key is intentionally
committed and is not a password, API credential, or production certificate.

The certificate is self-signed with `localhost` and `127.0.0.1` subject alternate
names. Tests verify that the normal client rejects it and that an explicitly
trusted test context still checks the requested hostname. Production code never
loads this certificate or disables certificate verification.

Do not reuse this key or certificate for any deployed service.
