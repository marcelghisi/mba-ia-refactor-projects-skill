'use strict';

const userService = require('../services/user.service');
const { ValidationError } = require('../errors');

function makeDeleteUserController(deps) {
    return async function deleteUser(req, res, next) {
        try {
            const id = Number(req.params.id);
            if (!Number.isInteger(id) || id <= 0) {
                throw new ValidationError('ID inválido');
            }
            await userService.deleteUser(deps, id);
            // Mensagem original alterada: as matrículas e pagamentos não ficam
            // mais órfãos, então o aviso não faz sentido.
            return res.status(200).send('Usuário deletado.');
        } catch (err) {
            return next(err);
        }
    };
}

module.exports = { makeDeleteUserController };
