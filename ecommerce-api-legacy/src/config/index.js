'use strict';

/** Configuração via ambiente. Nenhum segredo vive no código. */
const optional = (name, fallback) => process.env[name] || fallback;

module.exports = {
    port: Number(optional('PORT', 3000)),
    environment: optional('NODE_ENV', 'development'),
    database: {
        path: optional('DATABASE_PATH', ':memory:'),
    },
    payment: {
        gatewayKey: optional('PAYMENT_GATEWAY_KEY', ''),
        // A regra "cartão começando com 4 é aprovado" é de mentira, mas é o
        // comportamento original. Fica nomeada, não solta no handler.
        approvedPrefix: '4',
    },
    status: {
        paid: 'PAID',
        denied: 'DENIED',
    },
    adminToken: optional('ADMIN_TOKEN', ''),
    corsOrigins: optional('CORS_ORIGINS', '')
        .split(',')
        .map((origin) => origin.trim())
        .filter(Boolean),
};
