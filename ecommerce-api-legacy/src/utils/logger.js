'use strict';

/**
 * Logger estruturado com redaction.
 *
 * O projeto original logava o número do cartão e a chave do gateway. Aqui a
 * redaction acontece na borda, então nenhum chamador pode vazar por descuido.
 */
const CARD_RE = /\b\d{12,19}\b/g;
const EMAIL_RE = /[\w.+-]+@[\w-]+\.[\w.]+/g;
const KEY_RE = /(pk|sk)_(live|test)_[A-Za-z0-9]+/g;

function redact(value) {
    if (typeof value !== 'string') return value;
    return value
        .replace(CARD_RE, '[card]')
        .replace(EMAIL_RE, '[email]')
        .replace(KEY_RE, '[key]');
}

function write(level, message, fields = {}) {
    const entry = {
        ts: new Date().toISOString(),
        level,
        message: redact(message),
        ...Object.fromEntries(
            Object.entries(fields).map(([k, v]) => [k, redact(v)]),
        ),
    };
    const line = JSON.stringify(entry);
    if (level === 'error') console.error(line);
    else console.log(line);
}

module.exports = {
    redact,
    info: (message, fields) => write('info', message, fields),
    warn: (message, fields) => write('warn', message, fields),
    error: (message, fields) => write('error', message, fields),
};
