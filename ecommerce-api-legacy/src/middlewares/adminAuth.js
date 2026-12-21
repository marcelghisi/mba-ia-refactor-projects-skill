'use strict';

const { UnauthorizedError } = require('../errors');

/**
 * Guarda de rotas administrativas.
 *
 * O original não tinha nenhuma: qualquer um lia o faturamento e apagava contas.
 * A rota passa a exigir `X-Admin-Token`. Se ADMIN_TOKEN não estiver definido,
 * a aplicação recusa o acesso em vez de abrir — falhar fechado é o padrão.
 */
function adminAuth(config) {
    return function guard(req, res, next) {
        const token = req.get('X-Admin-Token');
        if (!config.adminToken || token !== config.adminToken) {
            return next(new UnauthorizedError('Credencial administrativa inválida'));
        }
        return next();
    };
}

module.exports = { adminAuth };
