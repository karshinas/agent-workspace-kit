# MD Template: `docs/02-gap-analysis.md`

```markdown
# 🔍 <Project Name>: Gap Analysis

> **Verdict:** 🟠 70% ready · 3 blockers must be answered before sprint planning.

| 🔴 Blocker | 🟠 High | 🟡 Medium | 🟢 Low | Total | Parked resolved |
|---|---|---|---|---|---|
| 3 | 6 | 9 | 4 | 22 | 5/5 |

## 🚨 Fix These First (blockers)
1. **GAP-01** Payment failure not handled → FLOW-01
2. ...

## 📊 Readiness by Module
| Module | Score | 🔴 | 🟠 | 🟡 | 🟢 |
|---|---|---|---|---|---|
| MOD-01 🔐 Account | 85% | 0 | 1 | 1 | 0 |

## 🧭 Readiness by Journey
| Journey | Score | Broken at step |
|---|---|---|
| FLOW-01 Customer places order | 55% | 4 (payment) |

## 🔍 Gaps

### 🔴 GAP-01 · Payment failure not handled
| | |
|---|---|
| Type | ⚠️ Error/edge case |
| Where | FLOW-01 step 4 · SCR-09 Checkout · INT-01 |
| Scenario | 🛒 Priya pays and the card is declined… |
| Then what? | Nothing defined. |
| Impact | Lost sales, duplicate charges, support calls |
| Suggested fix | Show the reason, keep the cart, offer a retry or another method |
| Ask client | Retry allowed? How many times? |
| Who decides | 👤 Client |
| Source | p.5 / Figma "Checkout" |

(repeat, sorted 🔴 → 🟢)

## 🅿️ Parked Items Resolved
| P ID | Outcome |
|---|---|
| P-01 | → GAP-04 |
| P-02 | Not a gap: covered in p.7 |

## ❓ Questions for Client (grouped)
| # | Question | Gap | Options |
|---|---|---|---|
| 1 | Allow guest checkout? | GAP-04 | Yes / No |

## 💭 Ideas for Later (not gaps)
- One line each, for improvement-suggester.
```

## Update `project-context.md`
- Stage table: 02 gap-analyzer → Done, with the date and output files.
- Parked / Open Questions: set each P-XX status, and add the client questions as Q-XX with status Open.
