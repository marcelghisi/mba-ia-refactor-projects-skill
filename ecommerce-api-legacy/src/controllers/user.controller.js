'use strict';

const userService = require('../services/user.service');

function makeDeleteUserController(deps) {
    return async function deleteUser(req, res, next) {
        try {
            await userService.deleteUser(deps, Number(req.params.id));
            // Mensagem original alterada: as matrículas e pagamentos não ficam
            // mais órfãos, então o aviso não faz sentido.
            return res.status(200).send('Usuário deletado.');
        } catch (err) {
            return next(err);
        }
    };
}

module.exports = { makeDeleteUserController };
