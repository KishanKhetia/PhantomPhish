# Templates

## What ships

Templates live under `templates/<category>/<Name>/index.html` and are
self-contained (inline CSS, no external asset calls, so they render on an
isolated lab network).

| Category | Templates |
|----------|-----------|
| `email` | Gmail, Outlook, Yahoo, ProtonMail |
| `enterprise` | office365, azure, aws, vpn_cisco, vpn_fortinet, workday |
| `social_media` | Facebook, Instagram, LinkedIn, X, tiktok |

Internal pages are prefixed with `_` and are **not** offered as lures:

- `templates/_training/index.html` — the debrief page recipients see after they
  submit. Edit this to match your organization's tone, branding, and
  reporting-process instructions.

## Tracking contract

Every lure template contains two literal tokens the server fills in per request:

| Token | Replaced with |
|-------|---------------|
| `__PHANTOM_ACTION__` | the form POST target, e.g. `/submit?c=<campaign>&r=<recipient>` |
| `__PHANTOM_TRACKER__` | the invisible open-tracking pixel + an HTML source comment marking the page as an authorized simulation |

Replacement is plain string substitution (not Jinja), so template bodies can
contain any HTML/CSS/JS safely.

A minimal template body therefore needs:

```html
<form method="POST" action="__PHANTOM_ACTION__">
  <input name="username" type="text" required>
  <input name="password" type="password" required>
  <button type="submit">Sign in</button>
</form>
__PHANTOM_TRACKER__
```

The form fields the server reads are `username` (or `email`) and `password`.
Remember: the password value is fingerprinted and discarded, never stored.

## Regenerating / adding templates

The shipped templates are generated from brand definitions in
[`tools/build_templates.py`](../tools/build_templates.py). To tweak styling
across all of them, edit the `BASE` layout; to add or change a brand, edit the
`BRANDS` dictionary, then run:

```bash
python tools/build_templates.py
```

To hand-craft a one-off template instead, just create
`templates/<category>/<Name>/index.html` with the two tokens above — the server
discovers it automatically (as long as the file is non-empty).

## A note on realism vs. responsibility

These pages are intentionally convincing — that is what makes a simulation
measure real behaviour. The safeguards live elsewhere: no password is stored,
the `X-PhantomPhish-Simulation` response header and source comment mark every
page, and the exercise ends on the `/training` debrief rather than a silent
redirect. Keep those safeguards intact when you customise templates.
