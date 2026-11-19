# Stack options by layer (starting points, not defaults)

Choose by drivers. Check current versions/pricing before quoting.

| Layer | Simple / small team | Heavier / larger team | Notes |
|---|---|---|---|
| Web app | Next.js (App Router) full-stack | Next.js frontend + separate API (NestJS, Fastify, Django, Go) | Separate API pays off with native mobile apps or many integrators |
| Mobile | PWA from the web app | React Native / Expo, Flutter | Native if offline, background sync or app-store presence are 🔴 |
| API style | Server Actions + Route Handlers | REST (OpenAPI) or tRPC; GraphQL if many clients | Webhooks always need plain HTTP routes |
| Validation | Zod | Zod / class-validator | Validate at every trust boundary |
| Database | PostgreSQL (Neon, Supabase, RDS) | PostgreSQL + read replica | Money/ledgers need ACID |
| ORM | Drizzle | Prisma, Drizzle | |
| Tenancy | Shared DB, tenant_id on rows + Postgres RLS | Schema-per-tenant / DB-per-tenant | Per-tenant DB only for strict isolation needs |
| Auth | Better Auth (orgs, access control, phone OTP plugins) | Auth.js, Clerk, Keycloak, Cognito | Hosted auth = less work, more cost/lock-in |
| Jobs / cron | pg-boss (Postgres) or Inngest | BullMQ + Redis, Temporal | Avoid extra infra until needed |
| Files | S3 / Cloudflare R2 with signed URLs | same + CDN | |
| Payments (India) | Razorpay, Cashfree | + Route/marketplace payouts | Gateway choice may be an open client question |
| SMS OTP (India) | MSG91, Exotel | Twilio | DLT registration needed in India |
| WhatsApp | Meta Cloud API, Gupshup, Interakt | | Template approval needed |
| Email | Resend, Amazon SES | Postmark | |
| Push | Web Push / FCM | OneSignal | |
| PDFs | @react-pdf/renderer | headless Chrome | |
| UI | Tailwind + shadcn/ui | | |
| Hosting | Vercel + managed Postgres | AWS (ECS/Fargate), GCP Cloud Run | Custom domains per tenant: check host support |
| Observability | Sentry + host logs | + OpenTelemetry, Grafana | |
| CI/CD | GitHub Actions | | Migrations in pipeline, preview envs |
