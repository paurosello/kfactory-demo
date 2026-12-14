"""Write access: a single API key, compared in constant time.

With no key configured, every write is refused.
"""

import hmac


def write_allowed(presented, configured):
    if not configured or presented is None:
        return False
    return hmac.compare_digest(presented.encode("utf-8"), configured.encode("utf-8"))
