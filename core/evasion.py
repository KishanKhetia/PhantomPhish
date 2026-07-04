"""Intentionally-neutered 'evasion' hooks.

PhantomPhish is a tool for *authorized* internal security-awareness
simulations. In that context there is no legitimate reason to evade the
organisation's own security controls: the blue team should be able to see the
exercise clearly, and a realistic risk metric depends on the mail actually
being delivered rather than smuggled past filters.

Real-world evasion techniques (domain rotation to dodge blocklists, URL
obfuscation, redirector chains, anti-analysis, user-agent cloaking, AiTM
proxying to defeat MFA, etc.) are therefore deliberately NOT implemented here.
Requests for those capabilities belong to unauthorized offensive tooling and
are out of scope for this project.

This class is kept only so existing call sites remain valid; every method is a
transparent no-op that leaves the campaign configuration untouched.
"""

import logging

logger = logging.getLogger("PhantomPhish.Evasion")


class EvasionEngine:
    def __init__(self, config=None):
        self.config = config or {}

    def apply_evasion(self, campaign_config):
        """No-op. Returns the config unchanged.

        Detection-evasion is intentionally unsupported (see module docstring).
        """
        logger.debug(
            "Evasion requested but is disabled by design; returning config unchanged."
        )
        return campaign_config
