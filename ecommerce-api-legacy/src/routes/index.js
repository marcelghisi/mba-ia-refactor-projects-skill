'use strict';

const express = require('express');
const { makeCheckoutController } = require('../controllers/checkout.controller');
const { makeReportController } = require('../controllers/report.controller');
const { makeDeleteUserController } = require('../controllers/user.controller');
const { adminAuth } = require('../middlewares/adminAuth');

/** Só mapeamento de URL e de guarda. */
function buildRoutes(deps) {
    const router = express.Router();

    router.post('/checkout', makeCheckoutController(deps));
    router.get(
        '/admin/financial-report',
        adminAuth(deps.config),
        makeReportController(deps),
    );
    router.delete('/users/:id', adminAuth(deps.config), makeDeleteUserController(deps));

    return router;
}

module.exports = { buildRoutes };
