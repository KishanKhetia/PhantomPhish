#!/usr/bin/env python3
"""Generate consistent, tracking-wired lure templates for PhantomPhish.

Every generated page:
  * is fully self-contained (inline CSS, no external asset calls),
  * posts its form to the ``__PHANTOM_ACTION__`` token (filled per request),
  * carries the ``__PHANTOM_TRACKER__`` token (open pixel + simulation marker).

Run from the project root:  python tools/build_templates.py
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "templates"

BASE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>%%TITLE%%</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;}
body{background:%%BG%%;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px;color:#1a1a1a;}
.card{background:#fff;width:100%;max-width:410px;border:%%CARD_BORDER%%;border-radius:10px;padding:40px 36px;box-shadow:0 2px 18px rgba(0,0,0,.09);}
.logo{text-align:center;margin-bottom:22px;min-height:40px;}
h1{font-size:23px;font-weight:600;text-align:center;margin-bottom:6px;}
.subtitle{text-align:center;color:#5f6368;font-size:14px;margin-bottom:26px;}
.field{margin-bottom:15px;}
label{display:block;font-size:13px;color:#444;margin-bottom:6px;}
input[type=email],input[type=text],input[type=password]{width:100%;padding:13px 14px;font-size:15px;border:1px solid #cbcbcb;border-radius:6px;outline:none;transition:border-color .15s,box-shadow .15s;}
input:focus{border-color:%%PRIMARY%%;box-shadow:0 0 0 3px %%PRIMARY%%22;}
.row{display:flex;align-items:center;justify-content:space-between;margin:12px 0 22px;font-size:13px;}
.row label{display:flex;align-items:center;gap:6px;margin:0;color:#444;}
a{color:%%ACCENT%%;text-decoration:none;}
a:hover{text-decoration:underline;}
.btn{width:100%;padding:13px;border:none;border-radius:%%BTN_RADIUS%%;background:%%PRIMARY%%;color:#fff;font-size:15px;font-weight:600;cursor:pointer;transition:background .15s;}
.btn:hover{background:%%PRIMARY_HOVER%%;}
.footer{text-align:center;margin-top:22px;font-size:12px;color:#9098a1;line-height:1.6;}
.wordmark{font-size:30px;font-weight:700;letter-spacing:-.5px;}
</style>
</head>
<body>
<main class="card">
  <div class="logo">%%LOGO%%</div>
  <h1>%%HEADING%%</h1>
  <p class="subtitle">%%SUBTITLE%%</p>
  <form method="POST" action="__PHANTOM_ACTION__">
    <div class="field">
      <label for="username">%%USER_LABEL%%</label>
      <input type="%%USER_TYPE%%" id="username" name="username" placeholder="%%USER_PH%%" required autofocus>
    </div>
    <div class="field">
      <label for="password">Password</label>
      <input type="password" id="password" name="password" placeholder="Password" required>
    </div>
    <div class="row">
      <label><input type="checkbox" name="remember"> Keep me signed in</label>
      <a href="#">Forgot password?</a>
    </div>
    <button type="submit" class="btn">%%BTN_TEXT%%</button>
  </form>
  <div class="footer">%%FOOTER%%</div>
</main>
__PHANTOM_TRACKER__
</body>
</html>
"""

# Reusable logo snippets ------------------------------------------------------
MS_LOGO = (
    '<div style="display:inline-flex;align-items:center;gap:9px;">'
    '<svg width="24" height="24" viewBox="0 0 24 24">'
    '<rect width="11" height="11" fill="#F25022"/>'
    '<rect x="13" width="11" height="11" fill="#7FBA00"/>'
    '<rect y="13" width="11" height="11" fill="#00A4EF"/>'
    '<rect x="13" y="13" width="11" height="11" fill="#FFB900"/></svg>'
    '<span style="font-size:21px;color:#5e5e5e;font-weight:600;">%s</span></div>'
)

GOOGLE_LOGO = (
    '<span class="wordmark" style="letter-spacing:-1px;">'
    '<span style="color:#4285F4">G</span><span style="color:#EA4335">o</span>'
    '<span style="color:#FBBC05">o</span><span style="color:#4285F4">g</span>'
    '<span style="color:#34A853">l</span><span style="color:#EA4335">e</span></span>'
)

# Brand definitions -----------------------------------------------------------
BRANDS = {
    "email/Gmail": {
        "title": "Sign in - Google Accounts", "logo": GOOGLE_LOGO,
        "heading": "Sign in", "subtitle": "Use your Google Account",
        "primary": "#1a73e8", "primary_hover": "#1765cc", "accent": "#1a73e8",
        "bg": "#ffffff", "card_border": "1px solid #dadce0",
        "user_label": "Email or phone", "user_type": "email",
        "user_ph": "Email or phone", "btn": "Sign in", "btn_radius": "24px",
        "footer": "English (United States) &nbsp; Help &nbsp; Privacy &nbsp; Terms",
    },
    "email/Outlook": {
        "title": "Outlook", "logo": MS_LOGO % "Outlook",
        "heading": "Sign in", "subtitle": "to continue to Outlook",
        "primary": "#0067b8", "primary_hover": "#005da6", "accent": "#0067b8",
        "bg": "#f2f2f2", "card_border": "1px solid #e3e3e3",
        "user_label": "Email, phone, or Skype", "user_type": "text",
        "user_ph": "Email, phone, or Skype", "btn": "Next", "btn_radius": "2px",
        "footer": "Terms of use &nbsp; Privacy &amp; cookies",
    },
    "email/Yahoo": {
        "title": "Yahoo", "logo": '<span class="wordmark" style="color:#6001d2;">Yahoo!</span>',
        "heading": "Sign in", "subtitle": "to continue to Yahoo Mail",
        "primary": "#6001d2", "primary_hover": "#4d01aa", "accent": "#0f69ff",
        "bg": "#ffffff", "card_border": "1px solid #e0e4e9",
        "user_label": "Username, email, or mobile", "user_type": "text",
        "user_ph": "Username, email, or mobile", "btn": "Next", "btn_radius": "26px",
        "footer": "Privacy &nbsp; Terms",
    },
    "email/ProtonMail": {
        "title": "Proton Account", "logo": '<span class="wordmark" style="color:#6d4aff;">Proton</span>',
        "heading": "Sign in", "subtitle": "Enter your Proton Account details",
        "primary": "#6d4aff", "primary_hover": "#573ad1", "accent": "#6d4aff",
        "bg": "#f5f4fb", "card_border": "1px solid #e6e3f5",
        "user_label": "Email or username", "user_type": "text",
        "user_ph": "Email or username", "btn": "Sign in", "btn_radius": "8px",
        "footer": "Privacy policy &nbsp; Terms",
    },
    "enterprise/office365": {
        "title": "Sign in to your account", "logo": MS_LOGO % "Microsoft",
        "heading": "Sign in", "subtitle": "to continue to Microsoft 365",
        "primary": "#0067b8", "primary_hover": "#005da6", "accent": "#0067b8",
        "bg": "#f2f2f2", "card_border": "1px solid #e3e3e3",
        "user_label": "Email, phone, or Skype", "user_type": "text",
        "user_ph": "someone@company.com", "btn": "Next", "btn_radius": "2px",
        "footer": "Can't access your account? &nbsp; Terms of use &nbsp; Privacy",
    },
    "enterprise/azure": {
        "title": "Sign in to Microsoft Azure", "logo": MS_LOGO % "Azure",
        "heading": "Sign in", "subtitle": "to access the Azure portal",
        "primary": "#0067b8", "primary_hover": "#005da6", "accent": "#0067b8",
        "bg": "#f2f2f2", "card_border": "1px solid #e3e3e3",
        "user_label": "Email, phone, or Skype", "user_type": "text",
        "user_ph": "someone@company.com", "btn": "Next", "btn_radius": "2px",
        "footer": "Terms of use &nbsp; Privacy &amp; cookies",
    },
    "enterprise/aws": {
        "title": "Amazon Web Services Sign-In",
        "logo": '<span class="wordmark" style="color:#232f3e;">aws</span>'
                '<span style="display:block;color:#ff9900;font-size:11px;letter-spacing:2px;">SIGN IN</span>',
        "heading": "Sign in", "subtitle": "Sign in as IAM user",
        "primary": "#ff9900", "primary_hover": "#e88b00", "accent": "#0073bb",
        "bg": "#f2f3f3", "card_border": "1px solid #d5dbdb",
        "user_label": "Account ID or alias / IAM user name", "user_type": "text",
        "user_ph": "IAM user name", "btn": "Sign in", "btn_radius": "8px",
        "footer": "AWS &copy; Amazon Web Services, Inc. &nbsp; Terms of Use &nbsp; Privacy",
    },
    "enterprise/vpn_cisco": {
        "title": "Cisco Secure Client",
        "logo": '<span class="wordmark" style="color:#00bceb;">cisco</span>'
                '<span style="display:block;color:#5a6b7b;font-size:12px;">Secure Client</span>',
        "heading": "VPN Authentication", "subtitle": "Please sign in to connect to the corporate network",
        "primary": "#00bceb", "primary_hover": "#00a5cf", "accent": "#00779b",
        "bg": "#e9eef2", "card_border": "1px solid #d3dde3",
        "user_label": "Username", "user_type": "text",
        "user_ph": "corp\\username", "btn": "Connect", "btn_radius": "4px",
        "footer": "Cisco Secure Client &nbsp; Unauthorized access is prohibited",
    },
    "enterprise/vpn_fortinet": {
        "title": "FortiClient VPN",
        "logo": '<span class="wordmark" style="color:#ee3124;">Forti<span style="color:#da291c;">Client</span></span>',
        "heading": "SSL-VPN Login", "subtitle": "Authenticate to access internal resources",
        "primary": "#ee3124", "primary_hover": "#c9281d", "accent": "#c9281d",
        "bg": "#eef1f4", "card_border": "1px solid #d8dee4",
        "user_label": "Username", "user_type": "text",
        "user_ph": "Username", "btn": "Login", "btn_radius": "4px",
        "footer": "FortiGate SSL-VPN Portal &nbsp; Fortinet Inc.",
    },
    "enterprise/workday": {
        "title": "Workday", "logo": '<span class="wordmark" style="color:#f38b00;">workday.</span>',
        "heading": "Sign In", "subtitle": "to your organization's Workday tenant",
        "primary": "#f38b00", "primary_hover": "#d97b00", "accent": "#0875e1",
        "bg": "#0875e1", "card_border": "none",
        "user_label": "Username", "user_type": "text",
        "user_ph": "Username", "btn": "Sign In", "btn_radius": "20px",
        "footer": "&copy; Workday, Inc. &nbsp; Privacy",
    },
    "social_media/Facebook": {
        "title": "Log in to Facebook",
        "logo": '<span class="wordmark" style="color:#1877f2;font-size:36px;">facebook</span>',
        "heading": "Log in to Facebook", "subtitle": "Connect and share with the people in your life",
        "primary": "#1877f2", "primary_hover": "#166fe0", "accent": "#1877f2",
        "bg": "#f0f2f5", "card_border": "1px solid #dddfe2",
        "user_label": "Email or phone number", "user_type": "text",
        "user_ph": "Email or phone number", "btn": "Log in", "btn_radius": "8px",
        "footer": "English (US) &nbsp; Espa&ntilde;ol &nbsp; Fran&ccedil;ais",
    },
    "social_media/Instagram": {
        "title": "Instagram",
        "logo": '<span class="wordmark" style="font-size:34px;background:linear-gradient(45deg,#f09433,#e6683c,#dc2743,#cc2366,#bc1888);-webkit-background-clip:text;background-clip:text;color:transparent;">Instagram</span>',
        "heading": "", "subtitle": "Sign in to see photos and videos from friends",
        "primary": "#0095f6", "primary_hover": "#1877f2", "accent": "#00376b",
        "bg": "#fafafa", "card_border": "1px solid #dbdbdb",
        "user_label": "Phone number, username, or email", "user_type": "text",
        "user_ph": "Phone number, username, or email", "btn": "Log in", "btn_radius": "8px",
        "footer": "Meta &nbsp; About &nbsp; Help &nbsp; Privacy &nbsp; Terms",
    },
    "social_media/LinkedIn": {
        "title": "LinkedIn Login, Sign in",
        "logo": '<span class="wordmark" style="color:#0a66c2;">Linked<span style="background:#0a66c2;color:#fff;padding:0 4px;border-radius:3px;">in</span></span>',
        "heading": "Sign in", "subtitle": "Stay updated on your professional world",
        "primary": "#0a66c2", "primary_hover": "#004182", "accent": "#0a66c2",
        "bg": "#f3f2ef", "card_border": "1px solid #e0e0e0",
        "user_label": "Email or phone", "user_type": "text",
        "user_ph": "Email or phone", "btn": "Sign in", "btn_radius": "28px",
        "footer": "User Agreement &nbsp; Privacy Policy &nbsp; Cookie Policy",
    },
    "social_media/X": {
        "title": "Log in to X",
        "logo": '<span class="wordmark" style="color:#000;font-size:34px;">&#120143;</span>',
        "heading": "Sign in to X", "subtitle": "",
        "primary": "#000000", "primary_hover": "#272727", "accent": "#1d9bf0",
        "bg": "#ffffff", "card_border": "1px solid #eff3f4",
        "user_label": "Phone, email, or username", "user_type": "text",
        "user_ph": "Phone, email, or username", "btn": "Log in", "btn_radius": "24px",
        "footer": "Terms of Service &nbsp; Privacy Policy &nbsp; Cookie Policy",
    },
    "social_media/tiktok": {
        "title": "Log in | TikTok",
        "logo": '<span class="wordmark" style="color:#010101;">TikTok</span>',
        "heading": "Log in to TikTok", "subtitle": "Manage your account and content",
        "primary": "#fe2c55", "primary_hover": "#e0264c", "accent": "#fe2c55",
        "bg": "#ffffff", "card_border": "1px solid #eaeaea",
        "user_label": "Email or username", "user_type": "text",
        "user_ph": "Email or username", "btn": "Log in", "btn_radius": "4px",
        "footer": "&copy; TikTok &nbsp; Terms &nbsp; Privacy Policy",
    },
}


def render(brand):
    html = BASE
    subs = {
        "TITLE": brand["title"], "BG": brand["bg"], "CARD_BORDER": brand["card_border"],
        "LOGO": brand["logo"], "HEADING": brand["heading"], "SUBTITLE": brand["subtitle"],
        "USER_LABEL": brand["user_label"], "USER_TYPE": brand["user_type"],
        "USER_PH": brand["user_ph"], "PRIMARY": brand["primary"],
        "PRIMARY_HOVER": brand["primary_hover"], "ACCENT": brand["accent"],
        "BTN_TEXT": brand["btn"], "BTN_RADIUS": brand["btn_radius"], "FOOTER": brand["footer"],
    }
    for token, value in subs.items():
        html = html.replace(f"%%{token}%%", value)
    return html


def main():
    written = 0
    for path, brand in BRANDS.items():
        out_dir = ROOT / path
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(render(brand), encoding="utf-8")
        written += 1
        print(f"  wrote {path}/index.html")
    print(f"\nGenerated {written} templates.")


if __name__ == "__main__":
    main()
