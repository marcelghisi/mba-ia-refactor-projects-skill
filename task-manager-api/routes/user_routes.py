"""Rotas de usuário e login."""
from flask import Blueprint, jsonify, request

from services import user_service
from utils.auth import login_required
from utils.pagination import limites

user_bp = Blueprint('users', __name__)


@user_bp.route('/users', methods=['GET'])
@login_required
def get_users():
    limit, offset = limites()
    return jsonify(user_service.listar(limit, offset)), 200


@user_bp.route('/users/<int:user_id>', methods=['GET'])
@login_required
def get_user(user_id):
    return jsonify(user_service.obter_com_tasks(user_id)), 200


@user_bp.route('/users', methods=['POST'])
@login_required
def create_user():
    usuario = user_service.criar(request.get_json(silent=True) or {})
    return jsonify(usuario.to_dict()), 201


@user_bp.route('/users/<int:user_id>', methods=['PUT'])
@login_required
def update_user(user_id):
    usuario = user_service.atualizar(user_id, request.get_json(silent=True) or {})
    return jsonify(usuario.to_dict()), 200


@user_bp.route('/users/<int:user_id>', methods=['DELETE'])
@login_required
def delete_user(user_id):
    user_service.deletar(user_id)
    return jsonify({'message': 'Usuário deletado com sucesso'}), 200


@user_bp.route('/users/<int:user_id>/tasks', methods=['GET'])
@login_required
def get_user_tasks(user_id):
    return jsonify(user_service.tasks_do_usuario(user_id)), 200


@user_bp.route('/login', methods=['POST'])
def login():
    return jsonify(user_service.login(request.get_json(silent=True) or {})), 200
