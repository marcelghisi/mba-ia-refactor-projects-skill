"""Notificações por e-mail.

As credenciais vêm de configuração. Sem SMTP configurado o serviço apenas
registra a intenção e devolve False — não quebra o fluxo do chamador.
"""
import logging
import smtplib

from config.settings import Settings
from utils.time import utcnow

logger = logging.getLogger(__name__)


class NotificationService:
    def __init__(self, settings=Settings):
        self.notifications: list[dict] = []
        self.email_host = settings.SMTP_HOST
        self.email_port = settings.SMTP_PORT
        self.email_user = settings.SMTP_USER
        self.email_password = settings.SMTP_PASSWORD

    @property
    def configured(self) -> bool:
        return bool(self.email_host and self.email_user and self.email_password)

    def send_email(self, to: str, subject: str, body: str) -> bool:
        if not self.configured:
            logger.info('smtp não configurado; e-mail não enviado', extra={'to_id': to})
            return False

        try:
            with smtplib.SMTP(self.email_host, self.email_port) as server:
                server.starttls()
                server.login(self.email_user, self.email_password)
                message = f'Subject: {subject}\n\n{body}'
                server.sendmail(self.email_user, to, message)
            logger.info('e-mail enviado')
            return True
        except Exception:
            logger.exception('falha ao enviar e-mail')
            return False

    def notify_task_assigned(self, user, task) -> None:
        self.send_email(
            user.email,
            f'Nova task atribuída: {task.title}',
            f"Olá {user.name},\n\nA task '{task.title}' foi atribuída a você."
            f'\n\nPrioridade: {task.priority}\nStatus: {task.status}',
        )
        self.notifications.append({
            'type': 'task_assigned',
            'user_id': user.id,
            'task_id': task.id,
            'timestamp': utcnow(),
        })

    def notify_task_overdue(self, user, task) -> None:
        self.send_email(
            user.email,
            f'Task atrasada: {task.title}',
            f"Olá {user.name},\n\nA task '{task.title}' está atrasada!"
            f'\n\nData limite: {task.due_date}',
        )

    def get_notifications(self, user_id: int) -> list[dict]:
        return [n for n in self.notifications if n['user_id'] == user_id]
