class UserError(Exception):
    """A problem the user can understand and act on. The message is shown as it is."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


class NotFound(UserError):
    def __init__(self, what: str):
        super().__init__(f"{what} was not found.", 404)
