"""GoPhish interoperability - placeholder.

GoPhish (https://getgophish.com) is a well-known open-source phishing-simulation
platform used for the same authorized awareness testing PhantomPhish targets.
A read-only results importer (to consolidate metrics from an existing GoPhish
deployment into PhantomPhish reports) would be a reasonable future addition.

It is not implemented yet. This stub exists to document the intended, in-scope
integration boundary: importing simulation results only - never live-credential
proxying.
"""


def import_results(*args, **kwargs):
    raise NotImplementedError(
        "GoPhish results import is not implemented yet. Track this as a future "
        "feature: read-only import of campaign metrics for reporting."
    )
