"""Exceções de domínio. Nenhuma camada de negócio importa flask."""


class AppError(Exception):
    status = 500
    message = "Erro interno"

    def __init__(self, message: str | None = None, status: int | None = None):
        if message:
            self.message = message
        if status:
            self.status = status
        super().__init__(self.message)


class ValidacaoError(AppError):
    status = 400
    message = "Dados inválidos"


class NaoEncontradoError(AppError):
    status = 404
    message = "Recurso não encontrado"


class ConflitoError(AppError):
    status = 409
    message = "Recurso já existe"


class NaoAutorizadoError(AppError):
    status = 401
    message = "Não autorizado"
