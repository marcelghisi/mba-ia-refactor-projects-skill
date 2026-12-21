'use strict';

const PUBLIC_COLUMNS = 'id, name, email';

async function findById(db, id) {
    return db.get(`SELECT ${PUBLIC_COLUMNS} FROM users WHERE id = ?`, [id]);
}

async function findByEmail(db, email) {
    return db.get(
        `SELECT ${PUBLIC_COLUMNS}, pass FROM users WHERE email = ?`,
        [email],
    );
}

async function create(db, { name, email, pass }) {
    const { lastID } = await db.run(
        'INSERT INTO users (name, email, pass) VALUES (?, ?, ?)',
        [name, email, pass],
    );
    return lastID;
}

async function updatePassword(db, id, pass) {
    await db.run('UPDATE users SET pass = ? WHERE id = ?', [pass, id]);
}

/**
 * Remove o usuário e tudo que depende dele, na mesma transação.
 * O original deletava só a linha e deixava matrículas e pagamentos órfãos.
 */
async function deleteWithCascade(db, id) {
    return db.transaction(async () => {
        await db.run(
            'DELETE FROM payments WHERE enrollment_id IN'
            + ' (SELECT id FROM enrollments WHERE user_id = ?)',
            [id],
        );
        await db.run('DELETE FROM enrollments WHERE user_id = ?', [id]);
        const { changes } = await db.run('DELETE FROM users WHERE id = ?', [id]);
        return changes;
    });
}

module.exports = { findById, findByEmail, create, updatePassword, deleteWithCascade };
