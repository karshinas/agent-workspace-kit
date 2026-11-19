# MD Template: `docs/01-requirements-understanding.md`

Same content as the HTML, structured for the next skills. Keep the headings and their order. Use tables and bullets, not paragraphs.

```markdown
# 📘 <Project Name>: Project Overview

> **In one line:** <what it is, for whom, why>

| | |
|---|---|
| 🧩 Platform | Web · Mobile · Admin |
| 👥 Roles | 3 |
| 📦 Modules | 6 |
| 🖥️ Screens | 24 |
| 🧭 Journeys | 8 |
| 📄 Sources | brief.pdf, Figma "App v2" |
| 📅 Date | YYYY-MM-DD |

## ⚡ In 30 Seconds
| ❓ What | 👥 Who | 🎯 Why |
|---|---|---|
| short | short | short |

## 👥 The Roles
### 🛒 ROLE-CUSTOMER: Customer
- **Goal:** Buy products quickly
- **Can:** browse · add to cart · pay · track order
- **Can't:** manage products · see other users' orders

(repeat per role)

## 🗺️ The Big Picture
| ID | Module | What it does | Screens |
|---|---|---|---|
| MOD-01 | 🔐 Account | Sign up, log in, profile | SCR-01..04 |

```mermaid
flowchart LR
  Home["🏠 Home"] --> Shop["🛍️ Shop"] --> Cart["🛒 Cart"] --> Pay["💳 Checkout"]
```

## 🧭 User Journeys
### FLOW-01 · 🛒 Customer places an order
| # | User does | Screen | Result |
|---|---|---|---|
| 1 | Opens app | SCR-05 Home | Sees featured products |
| 2 | Adds item | SCR-07 Product | Item in cart |

```mermaid
flowchart LR
  A["Home"] --> B["Product"] --> C["Cart"] --> D["Checkout"] --> E["✅ Order placed"]
```

## 🖥️ Screens
| ID | Screen | Module | Used by | Purpose | Key actions → goes to |
|---|---|---|---|---|---|
| SCR-01 | Login | MOD-01 | All | Sign in | Login → SCR-05 |

### Screen details
#### SCR-01 Login (source: login.html)
| Field | Type | Required | Notes |
|---|---|---|---|

## ✅ Functional Requirements
| ID | Module | Role | Requirement (plain words) | Source |
|---|---|---|---|---|
| FR-01 | MOD-01 | ROLE-CUSTOMER | Customer can sign up with email | p.3 |

## 💡 Good to Know (Business Rules)
| ID | Rule | Applies to | Source |
|---|---|---|---|
| BR-01 | Orders can't be cancelled after dispatch | FLOW-03, SCR-12 | p.6 |

```mermaid
stateDiagram-v2
  [*] --> Pending --> Confirmed --> Shipped --> Delivered
```

## 🔌 Connections
| ID | Service | Used for | When |
|---|---|---|---|
| INT-01 | Stripe | Payments | On checkout |

## 🧱 Data (high level)
| Entity | Key info | Linked to |
|---|---|---|

## 🔑 Who Can Do What
| Feature | 🛒 Customer | 🛠️ Admin |
|---|---|---|
| Place order | ✅ | ❌ |
Legend: ✅ can · 👁 view only · ❌ cannot

## 📖 Glossary
| Term | Meaning |
|---|---|

## 🅿️ Parked for Next Stage
One line each. The gap-analyzer will handle these.
| ID | Doubt | Related to |
|---|---|---|
| P-01 | Guest checkout allowed? | FLOW-01 |
```

---

# Companion file: `docs/project-context.md`

Create it if missing. Otherwise update only the relevant sections.

```markdown
# Project Context: <Project Name>

## Stage Status
| Stage | Skill | Output | Status | Date |
|---|---|---|---|---|
| 01 | intake-analyzer | 01-project-overview.html, 01-requirements-understanding.md | Done | YYYY-MM-DD |
| 02 | gap-analyzer | 02-gap-analysis.md | Pending | |

## One-line Summary
## Roles
## Modules
## Glossary
## Parked / Open Questions
| ID | Question | Status | Answer |
|---|---|---|---|
## Decisions Log
| Date | Decision | By |
|---|---|---|
```
