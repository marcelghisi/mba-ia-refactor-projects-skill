'use strict';

const courseModel = require('../models/course.model');
const userModel = require('../models/user.model');
const enrollmentModel = require('../models/enrollment.model');
const paymentModel = require('../models/payment.model');
const auditLogModel = require('../models/auditLog.model');
const { hashPassword, verifyPassword } = require('../utils/password');
const {
    ValidationError,
    NotFoundError,
    PaymentDeclinedError,
    UnauthorizedError,
} = require('../errors');

/**
 * Fluxo de checkout: validar → identificar/criar usuário → decidir pagamento
 * → matricular, registrar pagamento e auditar em uma transação.
 *
 * A regra de pagamento continua sendo o comportamento original (prefixo do
 * cartão), mas agora está nomeada e isolada aqui, não no handler HTTP.
 */
async function checkout(payload, { db, config, logger }) {
    const { usr, eml, pwd, c_id, card } = payload || {};

    if (!usr || !eml || !c_id || !card) {
        throw new ValidationError('Bad Request');
    }

    const course = await courseModel.findActiveById(db, c_id);
    if (!course) {
        throw new NotFoundError('Curso não encontrado');
    }

    const existing = await userModel.findByEmail(db, eml);
    let userId;

    if (existing) {
        const { ok, needsUpgrade } = await verifyPassword(pwd || '', existing.pass);
        if (!ok) {
            throw new UnauthorizedError('Credenciais inválidas');
        }
        // Só regrava o hash quando há senha em mãos. `pwd` pode ser undefined
        // em um payload legado; passar undefined para scrypt estoura TypeError.
        if (needsUpgrade && pwd) {
            await userModel.updatePassword(db, existing.id, await hashPassword(pwd));
        }
        userId = existing.id;
    } else {
        if (!pwd) {
            throw new ValidationError('Senha é obrigatória');
        }
        userId = await userModel.create(db, {
            name: usr,
            email: eml,
            pass: await hashPassword(pwd),
        });
    }

    const approved = String(card).startsWith(config.payment.approvedPrefix);
    const status = approved ? config.status.paid : config.status.denied;

    logger.info('checkout', {
        course_id: course.id,
        user_id: userId,
        status,
        card_last4: String(card).slice(-4),
    });

    if (!approved) {
        throw new PaymentDeclinedError('Pagamento recusado');
    }

    const enrollmentId = await db.transaction(async () => {
        const id = await enrollmentModel.create(db, { userId, courseId: course.id });
        await paymentModel.create(db, {
            enrollmentId: id,
            amount: course.price,
            status,
        });
        await auditLogModel.create(db, `Checkout curso ${course.id} por ${userId}`);
        return id;
    });

    return { msg: 'Sucesso', enrollment_id: enrollmentId };
}

module.exports = { checkout };
