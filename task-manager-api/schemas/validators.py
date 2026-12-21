"""Validação declarativa de payloads. Único lugar onde as regras de entrada vivem."""
from datetime import datetime

from config.settings import Settings
from errors import ValidacaoError


def _erros(erros: list[str]) -> None:
    if erros:
        raise ValidacaoError("; ".join(erros))


def parse_date(value):
    for formato in ('%Y-%m-%d', '%d/%m/%Y'):
        try:
            return datetime.strptime(value, formato)
        except (TypeError, ValueError):
            continue
    return None


def task(payload: dict, *, parcial: bool = False) -> dict:
    """Valida uma task. `parcial=True` só exige os campos enviados."""
    dados: dict = {}
    erros: list[str] = []

    if not parcial or 'title' in payload:
        title = (payload.get('title') or '').strip()
        if not title:
            erros.append('Título é obrigatório')
        elif len(title) < Settings.MIN_TITLE_LENGTH:
            erros.append('Título muito curto')
        elif len(title) > Settings.MAX_TITLE_LENGTH:
            erros.append('Título muito longo')
        else:
            dados['title'] = title

    if 'description' in payload:
        dados['description'] = payload.get('description') or ''

    if not parcial or 'status' in payload:
        status = payload.get('status', 'pending')
        if status not in Settings.VALID_STATUSES:
            erros.append('Status inválido')
        else:
            dados['status'] = status

    if not parcial or 'priority' in payload:
        priority = payload.get('priority', Settings.DEFAULT_PRIORITY)
        if not isinstance(priority, int) or isinstance(priority, bool):
            erros.append('Prioridade inválida')
        elif not Settings.PRIORITY_MIN <= priority <= Settings.PRIORITY_MAX:
            erros.append(f'Prioridade deve ser entre {Settings.PRIORITY_MIN} e {Settings.PRIORITY_MAX}')
        else:
            dados['priority'] = priority

    if 'due_date' in payload:
        value = payload.get('due_date')
        if value in (None, ''):
            dados['due_date'] = None
        else:
            parsed = parse_date(value)
            if parsed is None:
                erros.append('Formato de data inválido. Use YYYY-MM-DD')
            else:
                dados['due_date'] = parsed

    if 'tags' in payload:
        tags = payload.get('tags')
        dados['tags'] = ','.join(tags) if isinstance(tags, list) else tags

    for campo in ('user_id', 'category_id'):
        if campo in payload:
            valor = payload.get(campo)
            if valor is not None and (not isinstance(valor, int) or isinstance(valor, bool)):
                erros.append(f'{campo} deve ser inteiro')
            else:
                dados[campo] = valor

    _erros(erros)
    return dados


def user(payload: dict, *, parcial: bool = False) -> dict:
    import re

    email_re = re.compile(r'^[a-zA-Z0-9+_.-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    dados: dict = {}
    erros: list[str] = []

    if not parcial or 'name' in payload:
        name = (payload.get('name') or '').strip()
        if not name:
            erros.append('Nome é obrigatório')
        else:
            dados['name'] = name

    if not parcial or 'email' in payload:
        email = (payload.get('email') or '').strip().lower()
        if not email:
            erros.append('Email é obrigatório')
        elif not email_re.match(email):
            erros.append('Email inválido')
        else:
            dados['email'] = email

    if not parcial or 'password' in payload:
        password = payload.get('password') or ''
        if not password:
            erros.append('Senha é obrigatória')
        elif len(password) < Settings.MIN_PASSWORD_LENGTH:
            erros.append(f'Senha deve ter no mínimo {Settings.MIN_PASSWORD_LENGTH} caracteres')
        else:
            dados['password'] = password

    if not parcial or 'role' in payload:
        role = payload.get('role', 'user')
        if role not in Settings.VALID_ROLES:
            erros.append('Role inválido')
        else:
            dados['role'] = role

    if 'active' in payload:
        dados['active'] = bool(payload['active'])

    _erros(erros)
    return dados


def category(payload: dict, *, parcial: bool = False) -> dict:
    dados: dict = {}
    erros: list[str] = []

    if not parcial or 'name' in payload:
        name = (payload.get('name') or '').strip()
        if not name:
            erros.append('Nome é obrigatório')
        elif len(name) > 100:
            erros.append('Nome muito longo')
        else:
            dados['name'] = name

    if 'description' in payload:
        dados['description'] = payload.get('description') or ''

    if 'color' in payload:
        color = payload.get('color') or Settings.DEFAULT_COLOR
        if not (len(color) == 7 and color.startswith('#')):
            erros.append('Cor deve estar no formato #RRGGBB')
        else:
            dados['color'] = color

    _erros(erros)
    return dados
