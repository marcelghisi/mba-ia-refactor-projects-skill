'use strict';

const express = require('express');
const { buildRoutes } = require('./routes');
const { errorHandler } = require('./middlewares/errorHandler');

/**
 * Composition root. Recebe as dependências e devolve o app configurado.
 * Não chama listen — isso é responsabilidade de server.js, o que permite
 * instanciar a aplicação em teste sem ocupar porta.
 */
function createApp(deps) {
    const app = express();
    app.use(express.json());
    app.use('/api', buildRoutes(deps));
    app.use(errorHandler);
    return app;
}

module.exports = { createApp };
