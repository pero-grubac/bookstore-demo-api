def mask_email(email: str) -> str:
    """Hide an address but keep it recognisable: `ana.petrovic@example.com`
    becomes `a***@example.com`."""
    local, at, domain = email.partition("@")
    if not at:
        return "***"
    return f"{local[:1]}***@{domain}"
