'use strict';

const checkoutService = require('../services/checkout.service');

/** Traduz HTTP para o serviço. Nenhuma regra de negócio aqui. */
function makeCheckoutController(deps) {
    return async function checkout(req, res, next) {
        try {
            const result = await checkoutService.checkout(req.body, deps);
            return res.status(200).json(result);
        } catch (err) {
            return next(err);
        }
    };
}

module.exports = { makeCheckoutController };
