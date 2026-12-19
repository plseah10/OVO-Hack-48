"""Does the sender's address exist?

Made-up domains are looked up in the pretend Gmail's list of mailboxes.
For real domains we only ask DNS whether the domain accepts mail. Nobody can reliably confirm
one mailbox from outside without writing to it, so a real address is never better than "unknown".
"""

import re
from email.utils import parseaddr

MADE_UP = ("example", "test", "invalid", "localhost")  # reserved, so they are never real


def accepts_mail(domain):
    """True, False, or None when DNS gave no clear answer. Only the domain is sent, not the address."""
    import dns.exception
    import dns.resolver

    find = dns.resolver.Resolver()
    find.lifetime = 4
    try:
        return any(str(r.exchange) != "." for r in find.resolve(domain, "MX"))
    except dns.resolver.NXDOMAIN:
        return False
    except dns.resolver.NoAnswer:
        pass  # without MX records, mail goes to the domain's own address
    except (dns.exception.DNSException, UnicodeError, OSError):
        return None
    unclear = False
    for kind in ("A", "AAAA"):
        try:
            find.resolve(domain, kind)
            return True
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
            pass
        except (dns.exception.DNSException, OSError):
            unclear = True
    return None if unclear else False


def check_address(sender, knows, dns=accepts_mail) -> str:
    """Returns "exists", "missing" or "unknown". knows(address) asks the pretend Gmail."""
    address = parseaddr(sender)[1].lower()
    if not re.fullmatch(r"[^@\s]+@(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]", address):
        return "missing"
    domain = address.rpartition("@")[2]
    if domain.rpartition(".")[2] in MADE_UP:
        return "exists" if knows(address) else "missing"
    return "missing" if dns(domain) is False else "unknown"
