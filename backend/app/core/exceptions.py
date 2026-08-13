class ConfigurationError(Exception):
    """Raised when required server configuration is missing."""


class ModelNotAllowedError(Exception):
    """Raised when a client requests a model outside the allowlist."""


class LLMServiceError(Exception):
    """Raised when the upstream model request cannot be completed."""
