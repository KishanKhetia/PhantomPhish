# Lure email templates

Ready-to-send email copy that pairs with the landing-page templates. Each file
has a `Subject:` line and a body. Two placeholders are substituted per
recipient:

| Placeholder | Replace with |
|-------------|--------------|
| `{{name}}`  | the recipient's name (falls back to a neutral greeting) |
| `{{link}}`  | that recipient's tracking link from `campaign quickstart` / `campaign links` |

Send these through **your own authorized mail infrastructure** — PhantomPhish
does not send email. Paste each recipient's unique `{{link}}` so click/submit
attribution works.

## Suggested pairing

| Lure email | Landing template |
|------------|------------------|
| `office365_password_expiry.md` | `enterprise/office365` |
| `microsoft_mfa_reenroll.md`    | `enterprise/azure` or `enterprise/office365` |
| `gmail_security_alert.md`      | `email/Gmail` |
| `outlook_quarantine.md`        | `email/Outlook` |
| `vpn_reauth.md`                | `enterprise/vpn_cisco` / `enterprise/vpn_fortinet` |
| `workday_payslip.md`           | `enterprise/workday` |
| `aws_unusual_signin.md`        | `enterprise/aws` |
| `linkedin_message.md`          | `social_media/LinkedIn` |

## Open-tracking pixel (HTML email only)

The landing page records **click** and **submit**. To also record an email
**open**, embed the tracking pixel in an HTML email body, using the same
`c`/`r` values as the recipient's link:

```html
<img src="http://YOUR_HOST:8080/px.gif?c=CAMPAIGN_ID&r=RECIPIENT_ID"
     width="1" height="1" alt="">
```

## Reminder

Only send to recipients you are authorized to test, within the engagement
window and scope recorded in `config/authorized_domains.json`. See
`../docs/ETHICS.md`.
