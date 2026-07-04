# Ethics, Authorization & Rules of Engagement

PhantomPhish is a **defensive** tool. Its purpose is to help an organization
measure and improve how its people respond to phishing, through simulations that
are authorized, scoped, and followed by education. Using anything in this
repository to deceive people you are not authorized to test is unlawful in most
jurisdictions and is not a use this project supports.

## Before you run anything

You must have **written authorization** that covers, at minimum:

1. **Who** is authorized to run the exercise (you / your team).
2. **Which population** may be targeted (the in-scope recipients). Only test
   people whose organization has consented to the programme.
3. **What** may be sent and hosted (templates, sending domain, landing domain).
4. **When** the exercise runs (a defined window).
5. **A point of contact** on the client/organization side.

Record the authorized landing domains in
[`config/authorized_domains.json`](../config/authorized_domains.json), including
an `expires` timestamp. Loopback (`localhost` / `127.0.0.1`) is always allowed
for building and testing.

The server will **refuse to start** until you set
`security.authorization_acknowledged: true` in `config/config.yaml` (or export
`PHANTOMPHISH_AUTHORIZED=1`). Flipping that flag is you asserting that the
authorization above exists.

## What this tool deliberately will not do

These are out of scope by design, because they cross from "authorized awareness
simulation" into real-account compromise or offensive tradecraft:

- **No credential harvesting.** Real passwords are never stored — only a salted
  fingerprint and length, which is all a risk metric needs.
- **No MFA/session bypass.** Adversary-in-the-middle proxying (Evilginx2,
  Modlishka, etc.) is not integrated. See [`modules/`](../modules/).
- **No detection evasion.** Domain rotation, URL obfuscation, redirector chains
  and anti-analysis are not implemented. See [`core/evasion.py`](../core/evasion.py).
  For an internal exercise the blue team should be able to see the test clearly.

## Running it responsibly

- **Test, don't punish.** Frame results as a learning metric. The built-in
  `/training` page is intentionally reassuring, not accusatory.
- **Minimize data.** Keep the retention window short (`data_retention_hours`)
  and purge data when the engagement ends.
- **Debrief.** Share aggregate results and follow up with training. Reward
  reporting behaviour, not just "who clicked".
- **Protect the collected data.** Recipient emails are encrypted at rest; keep
  the SQLite database and encryption key access-controlled.
- **Stay in scope.** Never add recipients outside the authorized population.

## Legal note

Laws such as the US Computer Fraud and Abuse Act, the UK Computer Misuse Act,
GDPR and equivalents worldwide govern this activity. Authorization is what makes
a simulation lawful. If you do not have it, do not run the exercise.
