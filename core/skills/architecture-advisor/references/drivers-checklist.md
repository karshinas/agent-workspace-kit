# Architecture drivers checklist

Walk each line; turn every "yes" into an AD-xx with source IDs and weight.

| Area | Ask |
|---|---|
| Tenancy | Many customers on one platform? Custom domains? Per-tenant branding/country/env? Data isolation strictness? |
| Portals & devices | How many user types/apps? Mobile app vs PWA? Offline needed? |
| Auth | Email/password, OTP, SSO, social? Invites, reset links, expiry rules? Lockout? |
| Authorisation | Fixed roles or dynamic roles? Per-module permissions? Branch/location scoping? |
| Money | Online payments, webhooks, partial payments, discounts, receipts numbering, refunds, payouts to tenants? |
| Scheduled work | Reminders, expiries, recurring records, reports, PDFs? |
| Notifications | Push, SMS, email, WhatsApp, in-app? Instant vs scheduled? Opt-outs? |
| Files | Photos, documents, logos; size limits; consent? |
| Import/export | CSV, error reports? |
| Reporting | Heavy queries, dashboards, exports? |
| Audit & compliance | Edit logs, data deletion requests, local data laws (e.g. India DPDP), payment rules? |
| Scale | Tenants × users × records in year 1 and year 3 (assume if unknown). Peak times? |
| Internationalisation | Multi-country, currency, phone formats, time zones, languages? |
| Team & budget | Team's languages, size, deadline, hosting budget, ops capacity? |
| Integrations | Third-party APIs and their regional fit (e.g. India: UPI, DLT SMS)? |
