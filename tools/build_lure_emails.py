#!/usr/bin/env python3
"""Generate branded HTML lure emails for PhantomPhish.

Output goes to lure_emails/html/<name>.html. Each file is table-based (renders
in Outlook/Gmail), carries the brand logo built from inline HTML (no external
images), and keeps these runtime placeholders for the sender to substitute:

    {{firstname}}  {{lastname}}  {{name}}  {{email}}  {{link}}  {{pixel}}

Run from the project root:  python tools/build_lure_emails.py
"""

from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "lure_emails" / "html"

BASE = """<!-- Subject: %%SUBJECT%% -->
<!--
  PhantomPhish HTML lure - authorized security-awareness simulation only.
  Placeholders (substitute per recipient before sending):
    {{firstname}} {{lastname}} {{name}} {{email}} {{link}} {{pixel}}
-->
<html lang="en">
<head>
<meta http-equiv="Content-Type" content="text/html; charset=utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
</head>
<body style="margin:0; padding:0; background:#f4f4f4">
<table cellpadding="0" cellspacing="0" role="presentation" width="100%" style="background:#f4f4f4">
<tbody><tr><td align="center" style="padding:24px 12px">
  <table cellpadding="0" cellspacing="0" role="presentation" width="600" style="max-width:600px; width:100%; background:#ffffff; border:1px solid #e3e3e3; font-family:Arial,Helvetica,sans-serif; color:#222222">
  <tbody>
    <tr><td style="background:#ffffff; padding:16px 24px; border-bottom:1px solid #eeeeee">%%LOGO%%</td></tr>
    <tr><td style="padding:26px 24px; font-size:15px; line-height:1.55; color:#222222">
      <p style="margin:0 0 16px">Hello {{firstname}},</p>
      %%BODY%%
      <p style="margin:24px 0">
        <a href="{{link}}" style="background:%%BTN_COLOR%%; color:#ffffff; text-decoration:none; padding:11px 22px; border-radius:3px; display:inline-block; font-size:15px">%%BTN_TEXT%%</a>
      </p>
      <p style="margin:18px 0 0">%%SIGNOFF%%</p>
    </td></tr>
    <tr><td style="padding:16px 24px; border-top:1px solid #eeeeee; font-size:12px; line-height:1.5; color:#888888">
      %%FOOTER%%<br>This message was sent to {{email}}. Please do not reply to this email.
    </td></tr>
  </tbody>
  </table>
</td></tr></tbody></table>
<img alt="" src="{{pixel}}" width="1" height="1" style="display:none">
</body>
</html>
"""


def ms_logo(label):
    squares = (
        '<table cellpadding="0" cellspacing="0" role="presentation" style="border-collapse:collapse"><tbody>'
        '<tr><td height="9" width="9" style="background:#f25022; font-size:0; line-height:0">&nbsp;</td>'
        '<td width="2" style="font-size:0; line-height:0">&nbsp;</td>'
        '<td height="9" width="9" style="background:#7fba00; font-size:0; line-height:0">&nbsp;</td></tr>'
        '<tr><td colspan="3" height="2" style="font-size:0; line-height:0">&nbsp;</td></tr>'
        '<tr><td height="9" width="9" style="background:#00a4ef; font-size:0; line-height:0">&nbsp;</td>'
        '<td width="2" style="font-size:0; line-height:0">&nbsp;</td>'
        '<td height="9" width="9" style="background:#ffb900; font-size:0; line-height:0">&nbsp;</td></tr>'
        "</tbody></table>"
    )
    return (
        '<table cellpadding="0" cellspacing="0" role="presentation" style="display:inline-block"><tbody><tr>'
        f'<td style="padding-right:8px; line-height:0">{squares}</td>'
        f'<td style="font-size:16px; font-weight:bold; color:#5e5e5e">{label}</td>'
        "</tr></tbody></table>"
    )


def word_logo(html):
    return f'<span style="font-size:18px; font-weight:bold; font-family:Arial,Helvetica,sans-serif">{html}</span>'


GOOGLE = word_logo(
    '<span style="color:#4285F4">G</span><span style="color:#EA4335">o</span>'
    '<span style="color:#FBBC05">o</span><span style="color:#4285F4">g</span>'
    '<span style="color:#34A853">l</span><span style="color:#EA4335">e</span>'
)
AWS = word_logo('<span style="color:#232f3e">aws</span>')
WORKDAY = word_logo('<span style="color:#f38b00">workday.</span>')
CISCO = word_logo('<span style="color:#00bceb">cisco</span>') + \
    '<span style="font-size:13px; color:#5a6b7b"> Secure Client</span>'
LINKEDIN = word_logo(
    '<span style="color:#0a66c2">Linked</span>'
    '<span style="background:#0a66c2; color:#fff; padding:0 4px; border-radius:3px">in</span>'
)

BRANDS = {
    "office365_password_expiry": {
        "subject": "Action required: your Microsoft 365 password expires soon",
        "logo": ms_logo("Microsoft 365"),
        "body": (
            '<p style="margin:0 0 16px">Your Microsoft 365 password is scheduled to expire in 3 days. '
            "To avoid being signed out of Outlook, Teams, and OneDrive, keep your current password or set a new one now.</p>"
            '<p style="margin:0 0 16px">If you take no action, you may lose access to your mailbox until you reset your password.</p>'
        ),
        "btn_color": "#0078d4", "btn_text": "Keep my password",
        "signoff": "Regards<br>Azure Active Directory",
        "footer": "Microsoft Corporation, One Microsoft Way, Redmond, WA 98052",
    },
    "outlook_quarantine": {
        "subject": "You have 3 messages held in quarantine",
        "logo": ms_logo("Outlook"),
        "body": (
            '<p style="margin:0 0 16px">Our email security filter has quarantined 3 messages addressed to you '
            "that may be legitimate. These messages will be permanently deleted in 24 hours unless you review and release them.</p>"
            '<p style="margin:0 0 16px">If you believe these were held in error, please release the ones you recognise.</p>'
        ),
        "btn_color": "#0078d4", "btn_text": "Review messages",
        "signoff": "Regards<br>Email Protection Service",
        "footer": "Microsoft Corporation, One Microsoft Way, Redmond, WA 98052",
    },
    "gmail_security_alert": {
        "subject": "Security alert: a new sign-in to your account",
        "logo": GOOGLE,
        "body": (
            '<p style="margin:0 0 16px">We noticed a new sign-in to your account from a device we don\'t recognise. '
            "If this was you, you can safely ignore this email. If you don't recognise this activity, please review it now.</p>"
            '<p style="margin:0 0 16px">Device: Windows &middot; signed in from a new location</p>'
        ),
        "btn_color": "#1a73e8", "btn_text": "Review activity",
        "signoff": "Thanks,<br>The Accounts Team",
        "footer": "Google LLC, 1600 Amphitheatre Parkway, Mountain View, CA 94043",
    },
    "vpn_reauth": {
        "subject": "Action required: VPN client re-authentication",
        "logo": CISCO,
        "body": (
            '<p style="margin:0 0 16px">Following a maintenance update to the corporate VPN gateway, all remote users '
            "must re-authenticate their VPN client to continue connecting to internal resources. Sessions that are not "
            "re-authenticated will be disconnected during tonight's maintenance window.</p>"
            '<p style="margin:0 0 16px">Please complete this before 6:00 PM today to avoid losing remote access.</p>'
        ),
        "btn_color": "#00779b", "btn_text": "Re-authenticate",
        "signoff": "Thank you,<br>Network Operations",
        "footer": "Corporate IT &middot; Network Operations",
    },
    "workday_payslip": {
        "subject": "Your updated payslip is now available",
        "logo": WORKDAY,
        "body": (
            '<p style="margin:0 0 16px">A revised payslip has been issued to your account following an adjustment to '
            "this month's payroll run. Please review the updated document to confirm the change has been applied correctly.</p>"
            '<p style="margin:0 0 16px">If you notice any discrepancy in your pay, contact the payroll team as soon as possible.</p>'
        ),
        "btn_color": "#f38b00", "btn_text": "View payslip",
        "signoff": "Regards,<br>Payroll &amp; HR Services",
        "footer": "Workday, Inc., 6110 Stoneridge Mall Road, Pleasanton, CA 94588",
    },
    "aws_unusual_signin": {
        "subject": "Unusual sign-in activity on your AWS account",
        "logo": AWS,
        "body": (
            '<p style="margin:0 0 16px">We detected a sign-in attempt to your AWS account from an unrecognised IP address. '
            "As a precaution, some console actions have been temporarily restricted. Please verify your identity to restore full access.</p>"
            '<p style="margin:0 0 16px">If you do not recognise this activity, we recommend rotating your access keys after verifying.</p>'
        ),
        "btn_color": "#ff9900", "btn_text": "Verify account",
        "signoff": "Regards,<br>AWS Account Protection",
        "footer": "Amazon Web Services, Inc., 410 Terry Avenue North, Seattle, WA 98109",
    },
    "linkedin_message": {
        "subject": "You have a new message waiting",
        "logo": LINKEDIN,
        "body": (
            '<p style="margin:0 0 16px">Someone has sent you a message and is waiting for your reply. '
            "Sign in to read the full message and respond.</p>"
            '<p style="margin:0 0 16px; padding:12px 16px; background:#f3f6f8; border-radius:6px; color:#555">'
            '"Hi - I came across your profile and wanted to discuss an opportunity that might be a good fit. '
            'Let me know if you\'re open to a quick chat."</p>'
        ),
        "btn_color": "#0a66c2", "btn_text": "Read message",
        "signoff": "Regards,<br>The Notifications Team",
        "footer": "LinkedIn Corporation, 1000 W Maude Ave, Sunnyvale, CA 94085",
    },
}


def render(brand):
    html = BASE
    for token, key in [
        ("SUBJECT", "subject"), ("LOGO", "logo"), ("BODY", "body"),
        ("BTN_COLOR", "btn_color"), ("BTN_TEXT", "btn_text"),
        ("SIGNOFF", "signoff"), ("FOOTER", "footer"),
    ]:
        html = html.replace(f"%%{token}%%", brand[key])
    return html


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, brand in BRANDS.items():
        (OUT / f"{name}.html").write_text(render(brand), encoding="utf-8")
        print(f"  wrote lure_emails/html/{name}.html")
    print(f"\nGenerated {len(BRANDS)} HTML lure emails.")


if __name__ == "__main__":
    main()
