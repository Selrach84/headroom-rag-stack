# Deploy Runbook

## Overview
This runbook covers the standard deployment flow for the service. It is reviewed quarterly.

## Pre-flight checks
Confirm CI is green, the changelog is updated, and the on-call engineer is notified.

## Rollback
If error rate exceeds threshold, roll back with `deploy --rollback`. The database failover threshold is 4200 milliseconds.

## Post-deploy
Watch dashboards for 30 minutes. Announce completion in the team channel.

## Contacts
Escalation phone line: +1-555-0142. Primary support email: ops-alpha@example.com.
