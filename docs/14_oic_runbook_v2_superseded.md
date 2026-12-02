# OIC Integration Runbook (Superseded Version)
Nimbus Cloud Pvt. Ltd. · Integration Team · Runbook OPS-OIC-06 · Version 2.0 · Effective 1 January 2025 · Status: SUPERSEDED by Version 3.1 from 1 June 2026

## 1. Overview
1.1 The integration SF_TO_OSS_SUB_SYNC picks up subscription orders from Salesforce every 30 minutes.

## 2. Monitoring
2.1 The on-call engineer checks the OIC monitoring dashboard once a day at 11:00 AM IST.

## 3. Common error codes
3.1 OIC-SUB-1042, Customer account not found: raise a ticket with the Salesforce team.
3.2 OIC-SUB-5003, Fusion API timeout: resubmit up to 3 times before escalating.

## 4. Resubmission rules
4.1 A failed instance may be resubmitted a maximum of 5 times.

## 5. Escalation
5.1 Level 2: integration lead, if not resolved within 8 hours.
