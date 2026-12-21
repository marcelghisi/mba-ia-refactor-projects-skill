'use strict';

const userModel = require('../models/user.model');
const { NotFoundError } = require('../errors');

/** Remove o usuário e as dependências, em uma transação. */
async function deleteUser({ db }, id) {
    const changes = await userModel.deleteWithCascade(db, id);
    if (changes === 0) {
        throw new NotFoundError('Usuário não encontrado');
    }
    return changes;
}

module.exports = { deleteUser };
