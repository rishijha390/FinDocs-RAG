# Data Access and Information Security Policy
Nimbus Cloud Pvt. Ltd. · IT Security · Policy SEC-DAT-08 · Version 2.3 · Effective 1 January 2026

## 1. Data classification
1.1 Data is classified as Public, Internal, Confidential or Restricted.
1.2 Customer financial data, salary data and credentials are Restricted.

## 2. Access
2.1 Access to production systems follows least privilege and requires manager approval and a ticket.
2.2 Access reviews are performed every quarter; unused access is removed after 60 days of inactivity.
2.3 Production database access for reporting must use read-only accounts.

## 3. Use of AI tools
3.1 Restricted and Confidential data must not be entered into public AI tools or free-tier AI APIs.
3.2 Approved internal AI tools may process Internal data. Customer names and identifiers must be masked before logs are shared with any AI tool.
3.3 AI-generated changes to production data must be reviewed and approved by a human before they are applied.

## 4. Passwords and credentials
4.1 Integration credentials are stored only in the OIC credential store or the corporate secrets vault, never in code or emails.
4.2 Service account passwords are rotated every 90 days.

## 5. Incidents
5.1 Suspected data leaks must be reported to security@nimbuscloud.example within 2 hours of discovery.
