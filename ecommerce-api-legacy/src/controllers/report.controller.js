'use strict';

const reportService = require('../services/report.service');

function makeReportController(deps) {
    return async function financialReport(req, res, next) {
        try {
            const report = await reportService.financialReport(deps);
            return res.status(200).json(report);
        } catch (err) {
            return next(err);
        }
    };
}

module.exports = { makeReportController };
