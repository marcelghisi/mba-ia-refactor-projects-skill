"""Rotas de relatório e categoria."""
from flask import Blueprint, jsonify, request

from services import category_service, report_service
from utils.auth import login_required

report_bp = Blueprint('reports', __name__)


@report_bp.route('/reports/summary', methods=['GET'])
@login_required
def summary_report():
    return jsonify(report_service.summary()), 200


@report_bp.route('/reports/user/<int:user_id>', methods=['GET'])
@login_required
def user_report(user_id):
    return jsonify(report_service.user_report(user_id)), 200


@report_bp.route('/categories', methods=['GET'])
@login_required
def get_categories():
    return jsonify(category_service.listar()), 200


@report_bp.route('/categories', methods=['POST'])
@login_required
def create_category():
    categoria = category_service.criar(request.get_json(silent=True) or {})
    return jsonify(categoria.to_dict()), 201


@report_bp.route('/categories/<int:cat_id>', methods=['PUT'])
@login_required
def update_category(cat_id):
    categoria = category_service.atualizar(cat_id, request.get_json(silent=True) or {})
    return jsonify(categoria.to_dict()), 200


@report_bp.route('/categories/<int:cat_id>', methods=['DELETE'])
@login_required
def delete_category(cat_id):
    category_service.deletar(cat_id)
    return jsonify({'message': 'Categoria deletada'}), 200
