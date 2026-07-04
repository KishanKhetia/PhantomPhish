"""Modlishka integration - intentionally NOT implemented.

Like Evilginx2, Modlishka is an adversary-in-the-middle reverse proxy used to
transparently relay victims to real sites, harvest live credentials, and defeat
MFA by capturing session tokens. This is real-account-compromise tooling and is
out of scope for an authorized awareness simulation.

PhantomPhish deliberately does not integrate with Modlishka.
"""


def start(*args, **kwargs):
    raise NotImplementedError(
        "Modlishka / AiTM proxying is out of scope for PhantomPhish. Awareness "
        "simulations use static lure pages and never proxy live credentials."
    )
