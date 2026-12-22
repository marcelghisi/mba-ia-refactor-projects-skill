'use strict';

const reportModel = require('../models/report.model');

/**
 * Relatório financeiro por curso.
 *
 * Uma query só, agrupada em memória. O array de saída segue a ordem dos cursos,
 * então o resultado é determinístico — o original dependia da ordem em que os
 * callbacks terminavam.
 */
async function financialReport({ db, config }) {
    const rows = await reportModel.financialRows(db);
    const porCurso = new Map();

    for (const row of rows) {
        if (!porCurso.has(row.course_id)) {
            porCurso.set(row.course_id, {
                course: row.course,
                revenue: 0,
                students: [],
            });
        }
        const curso = porCurso.get(row.course_id);
        if (!row.student) continue;

        if (row.status === config.status.paid) {
            curso.revenue += row.paid || 0;
        }
        curso.students.push({
            student: row.student,
            paid: row.paid || 0,
        });
    }

    return [...porCurso.values()];
}

module.exports = { financialReport };
