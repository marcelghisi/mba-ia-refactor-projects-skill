"""Rotas de task. Só parse, chamada de serviço e status code."""
from flask import Blueprint, jsonify, request

from errors import ValidacaoError
from services import task_service
from utils.auth import login_required
from utils.pagination import limites

task_bp = Blueprint('tasks', __name__)


def _int_arg(nome: str):
    valor = request.args.get(nome)
    if valor in (None, ''):
        return None
    try:
        return int(valor)
    except ValueError:
        raise ValidacaoError(f'{nome} deve ser inteiro')


@task_bp.route('/tasks', methods=['GET'])
@login_required
def get_tasks():
    limit, offset = limites()
    return jsonify(task_service.listar(limit, offset)), 200


@task_bp.route('/tasks/<int:task_id>', methods=['GET'])
@login_required
def get_task(task_id):
    return jsonify(task_service.obter(task_id).to_dict()), 200


@task_bp.route('/tasks', methods=['POST'])
@login_required
def create_task():
    task = task_service.criar(request.get_json(silent=True) or {})
    return jsonify(task.to_dict()), 201


@task_bp.route('/tasks/<int:task_id>', methods=['PUT'])
@login_required
def update_task(task_id):
    task = task_service.atualizar(task_id, request.get_json(silent=True) or {})
    return jsonify(task.to_dict()), 200


@task_bp.route('/tasks/<int:task_id>', methods=['DELETE'])
@login_required
def delete_task(task_id):
    task_service.deletar(task_id)
    return jsonify({'message': 'Task deletada com sucesso'}), 200


@task_bp.route('/tasks/search', methods=['GET'])
@login_required
def search_tasks():
    limit, offset = limites()
    return jsonify(task_service.buscar(
        termo=request.args.get('q', ''),
        status=request.args.get('status', ''),
        priority=_int_arg('priority'),
        user_id=_int_arg('user_id'),
        limit=limit,
        offset=offset,
    )), 200


@task_bp.route('/tasks/stats', methods=['GET'])
@login_required
def task_stats():
    return jsonify(task_service.stats()), 200
