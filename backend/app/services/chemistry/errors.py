class ChemistryError(ValueError):
    """Raised for invalid chemistry input. `code` is a stable machine-readable key
    the frontend maps to a localized message; `message` is an English fallback."""

    def __init__(self, code: str, message: str, **details):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "details": self.details}
