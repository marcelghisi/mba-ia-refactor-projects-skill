'use strict';

const crypto = require('crypto');
const { promisify } = require('util');

const scrypt = promisify(crypto.scrypt);
const KEY_LENGTH = 64;
const PREFIX = 'scrypt';

/** Hash com salt por senha, usando só a stdlib. */
async function hashPassword(plain) {
    const salt = crypto.randomBytes(16).toString('hex');
    const derived = await scrypt(plain, salt, KEY_LENGTH);
    return `${PREFIX}$${salt}$${derived.toString('hex')}`;
}

/**
 * Verifica a senha.
 *
 * Retorna `{ ok, needsUpgrade }`. Valores legados (o antigo badCrypto em
 * base64) não têm salt e não são verificáveis de forma segura — quando batem,
 * o chamador deve regravar o hash.
 */
async function verifyPassword(plain, stored) {
    if (typeof stored !== 'string') {
        return { ok: false, needsUpgrade: false };
    }
    if (!stored.startsWith(`${PREFIX}$`)) {
        const ok = stored === plain;
        return { ok, needsUpgrade: ok };
    }

    const [, salt, hash] = stored.split('$');
    const derived = await scrypt(plain, salt, KEY_LENGTH);
    const expected = Buffer.from(hash, 'hex');
    const ok = expected.length === derived.length
        && crypto.timingSafeEqual(expected, derived);
    return { ok, needsUpgrade: false };
}

module.exports = { hashPassword, verifyPassword };
