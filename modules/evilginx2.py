"""Evilginx2 integration - intentionally NOT implemented.

Evilginx2 is an adversary-in-the-middle (AiTM) reverse proxy: it relays a
victim's traffic to the genuine site in real time to capture live session
cookies and bypass multi-factor authentication. That is offensive capability
for compromising real accounts and has no place in an authorized
security-awareness simulation, which measures whether users *would* enter
credentials on a static lure - not to actually take over their accounts.

PhantomPhish deliberately does not integrate with Evilginx2 or any other AiTM /
session-hijacking proxy.
"""


def start(*args, **kwargs):
    raise NotImplementedError(
        "Evilginx2 / AiTM session-hijacking is out of scope for PhantomPhish. "
        "Awareness simulations use static lure pages and never proxy live "
        "credentials or session tokens."
    )
