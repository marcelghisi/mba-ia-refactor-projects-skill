'use strict';

const config = require('./config');
const logger = require('./utils/logger');
const { open, initSchema } = require('./db/connection');
const { createApp } = require('./app');

async function main() {
    const db = open(config.database.path);
    await initSchema(db);

    const deps = { db, config, logger };
    const app = createApp(deps);

    app.listen(config.port, () => {
        logger.info('LMS API ouvindo', { port: config.port });
    });
}

main().catch((err) => {
    logger.error('falha no boot', { message: err.message });
    process.exit(1);
});
