# Gap Checklist: ask these at every step, screen, and role

## 🧭 Journey steps ("…and then what?")
- What if the user **cancels / goes back / closes the app** midway? Is progress saved?
- What if this step **fails** (network, server, payment, third party)?
- What if the user does it **twice** (double click, refresh, duplicate submit)?
- What's the **next step after success**? Is the journey's end state defined?
- Is there a **way back** or an exit from every screen?
- Is the **first-time** experience different from the **returning** one?
- Are there **time limits** (session expiry, OTP expiry, cart expiry)?

## 🖥️ Screens
- **Empty state**: what shows when there's no data yet?
- **Loading state**, and **error state**
- **Too much data**: pagination, search, filter, sort?
- **Every button has a destination**. Are there dead ends?
- Mobile vs. desktop behaviour, if both platforms are in scope

## ✍️ Fields and validation
- Required or optional? Format, min/max length, allowed characters?
- Duplicates (email already registered)?
- Error message wording defined?
- Defaults? Editable after save?

## 👥 Roles and permissions
- Can each role reach only what they should?
- What happens if a role is **removed or deactivated** mid-session?
- Who **creates** the users of each role? Who **approves**?
- Can one person have multiple roles?
- Is there an **admin or support** way to fix a user's problem?

## 💡 Business rules and statuses
- Is every **status transition** defined? Who triggers it? Can it go backwards?
- What about **cancel, refund, undo, delete** (soft or hard)?
- **Edge values**: zero, negative, max, decimals, currency, time zones
- Do two rules **contradict** each other?

## 🔔 Notifications
- Who gets notified, and when, through which channel (email, SMS, push, in-app)?
- Is the content and timing defined? Can users opt out?

## 🧱 Data
- Where does each piece of data **come from**? Who maintains it?
- Retention, export, import, audit history?
- Is any personal or sensitive data involved? Consent?

## 🔌 Integrations
- What happens when the third party is **down or slow**?
- Sandbox or live credentials? Who owns the account?
- Webhooks or retries defined?

## ⚙️ Non-functional (flag only if relevant and missing)
- Expected users and load, performance targets
- Security (auth method, password rules, 2FA), compliance (GDPR, PCI)
- Browsers and devices, languages, accessibility
- Backups, uptime, analytics and tracking
