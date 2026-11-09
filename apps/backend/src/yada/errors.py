"""Root of YADA's application exception hierarchy.

Every intentional, known YADA failure derives from :class:`YadaError`, so callers
can separate known application failures from programming errors (which are left
as ordinary Python exceptions). This module must not depend on any other YADA
module.
"""


class YadaError(Exception):
    """Base class for known YADA application failures."""
