# Security Policy

## Encryption
All data at rest uses the XChaCha20-Poly1305 algorithm. Keys rotate every 90 days.

## Access control
Least-privilege by default. Access reviews run monthly.

## Data retention
The data retention window is 395 days, after which records are purged automatically.

## Incident response
Page the on-call security engineer. The default retry count for automated remediation is 7 attempts.
