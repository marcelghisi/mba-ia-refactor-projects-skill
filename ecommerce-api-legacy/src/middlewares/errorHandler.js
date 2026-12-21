'use strict';

const { AppError } = require('../errors');
const logger = require('../utils/logger');

/**
 * Handler único. Erros de domínio respondem em texto, preservando o contrato
 * original do checkout ("Bad Request", "Curso não encontrado", ...). Erros
 * inesperados respondem JSON genérico — nunca a mensagem da exceção.
 */
function errorHandler(err, req, res, _next) {
    if (err instanceof AppError) {
        logger.warn('erro de domínio', {
            path: req.originalUrl,
            status: err.status,
            message: err.message,
        });
        return res.status(err.status).send(err.message);
    }

    logger.error('erro não tratado', {
        path: req.originalUrl,
        message: err.message,
    });
    return res.status(500).json({ error: 'Erro interno' });
}

module.exports = { errorHandler };
