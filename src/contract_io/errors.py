"""Error raised when a contract file or message breaks the schema or a §13 rule (P1, FR-003)."""


class ContractError(Exception):
    """The message names the offending element (key path, elevator id, floor, row or request id)
    and the rule broken."""
