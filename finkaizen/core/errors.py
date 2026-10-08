class HTTPException(Exception):
    """Business-rule error (name kept from the earlier API version). status_code is informational only."""
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code, self.detail = status_code, detail
AppError = HTTPException
