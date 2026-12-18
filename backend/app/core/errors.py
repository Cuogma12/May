class ServiceError(Exception):
    def __init__(self, message: str, status: int = 502):
        self.message = message
        self.status = status
