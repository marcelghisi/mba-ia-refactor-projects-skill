"""Exceções de domínio.

Camadas de negócio levantam estas exceções; um único handler as converte em
resposta HTTP. Nenhuma camada de domínio importa flask.
"""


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


class EstoqueInsuficienteError(ValidacaoError):
    def __init__(self, nome_produto: str):
        super().__init__(f"Estoque insuficiente para {nome_produto}")


class NaoAutorizadoError(AppError):
    status = 401
    message = "Credenciais inválidas"


class ConflitoError(AppError):
    status = 409
    message = "Recurso já existe"
