'use strict';

/**
 * Uma query para o relatório inteiro.
 *
 * O original fazia 1 + N + 2N consultas aninhadas e montava o array conforme
 * os callbacks terminavam — a ordem do resultado dependia do timing.
 */
async function financialRows(db) {
    return db.all(
        `SELECT c.id AS course_id, c.title AS course,
                u.name AS student, p.amount AS paid, p.status AS status
         FROM courses c
         LEFT JOIN enrollments e ON e.course_id = c.id
         LEFT JOIN users u ON u.id = e.user_id
         LEFT JOIN payments p ON p.enrollment_id = e.id
         ORDER BY c.id, e.id`,
    );
}

module.exports = { financialRows };
