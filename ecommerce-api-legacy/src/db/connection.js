'use strict';

const sqlite3 = require('sqlite3');

/**
 * Wrapper promise sobre o sqlite3. O driver é callback-based; sem isso o
 * fluxo de checkout vira a pirâmide de callbacks que o projeto original tinha.
 */
function open(path) {
    const handle = new sqlite3.Database(path);
    // Sem isto, o ON DELETE CASCADE declarado no schema nunca é aplicado.
    handle.run('PRAGMA foreign_keys = ON');

    const db = {
        run(sql, params = []) {
            return new Promise((resolve, reject) => {
                handle.run(sql, params, function onRun(err) {
                    if (err) return reject(err);
                    return resolve({ lastID: this.lastID, changes: this.changes });
                });
            });
        },
        get(sql, params = []) {
            return new Promise((resolve, reject) => {
                handle.get(sql, params, (err, row) => (err ? reject(err) : resolve(row)));
            });
        },
        all(sql, params = []) {
            return new Promise((resolve, reject) => {
                handle.all(sql, params, (err, rows) => (err ? reject(err) : resolve(rows)));
            });
        },
        exec(sql) {
            return new Promise((resolve, reject) => {
                handle.exec(sql, (err) => (err ? reject(err) : resolve()));
            });
        },
        close() {
            return new Promise((resolve, reject) => {
                handle.close((err) => (err ? reject(err) : resolve()));
            });
        },
        /** Executa `fn` dentro de BEGIN/COMMIT, com ROLLBACK em qualquer falha. */
        async transaction(fn) {
            await db.run('BEGIN');
            try {
                const result = await fn();
                await db.run('COMMIT');
                return result;
            } catch (err) {
                await db.run('ROLLBACK');
                throw err;
            }
        },
    };

    return db;
}

const SCHEMA = `
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        pass TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS courses (
        id INTEGER PRIMARY KEY,
        title TEXT NOT NULL,
        price REAL NOT NULL,
        active INTEGER NOT NULL DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS enrollments (
        id INTEGER PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        course_id INTEGER NOT NULL REFERENCES courses(id)
    );
    CREATE TABLE IF NOT EXISTS payments (
        id INTEGER PRIMARY KEY,
        enrollment_id INTEGER NOT NULL REFERENCES enrollments(id) ON DELETE CASCADE,
        amount REAL NOT NULL,
        status TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY,
        action TEXT NOT NULL,
        created_at DATETIME
    );
`;

/** Dados de exemplo com domínio reservado. Senha hasheada na criação. */
const SEED_USERS = [
    { name: 'Leonan', email: 'leonan@example.com', pass: '123' },
];
const SEED_COURSES = [
    { title: 'Clean Architecture', price: 997.0, active: 1 },
    { title: 'Docker', price: 497.0, active: 1 },
];

async function initSchema(db) {
    await db.exec(SCHEMA);
    const userCount = await db.get('SELECT COUNT(*) AS n FROM users');
    if (userCount.n === 0) {
        const { hashPassword } = require('../utils/password');
        for (const user of SEED_USERS) {
            await db.run(
                'INSERT INTO users (name, email, pass) VALUES (?, ?, ?)',
                [user.name, user.email, await hashPassword(user.pass)],
            );
        }
        for (const course of SEED_COURSES) {
            await db.run(
                'INSERT INTO courses (title, price, active) VALUES (?, ?, ?)',
                [course.title, course.price, course.active],
            );
        }
        await db.run('INSERT INTO enrollments (user_id, course_id) VALUES (1, 1)');
        await db.run(
            "INSERT INTO payments (enrollment_id, amount, status) VALUES (1, 997.0, 'PAID')",
        );
    }
}

module.exports = { open, initSchema };
