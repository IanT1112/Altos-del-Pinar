class DomainError(Exception):
    status = 400


class NotFoundError(DomainError):
    status = 404


class ConflictError(DomainError):
    status = 409


class InvalidDataError(DomainError):
    status = 422
