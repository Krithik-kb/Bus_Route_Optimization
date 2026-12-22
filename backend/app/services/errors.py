class RecordConflict(Exception):
    """Raised when a record conflicts with a unique or reference constraint."""


class RecordNotFound(Exception):
    """Raised when a requested record does not exist."""
