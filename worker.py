"""
Task action worker.

Consumes messages from the task.actions queue and drives the workflow engine.

Usage:
    python worker.py

Broker is read from BROKER_URL env var (default: sqla+sqlite:///workflow.db).
Swap to amqp://guest:guest@localhost// for RabbitMQ.
"""
import logging
from datetime import datetime

from app import create_app, db
from app.messaging import TASK_QUEUE, get_connection

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
log = logging.getLogger(__name__)

flask_app = create_app()


def handle_message(body: dict, message) -> None:
    process_token = body.get('process_token', '')
    action_name = body.get('action_name', '')
    edge_id = body.get('edge_id')

    log.info('Received action=%r token=%s...', action_name, process_token[:12])

    with flask_app.app_context():
        from app.models.process import ProcessInstance, Task

        task = Task.query.filter_by(
            process_token=process_token,
            status=Task.STATUS_PENDING,
        ).first()

        if task is None:
            log.warning('No pending task found for token %s... — skipping', process_token[:12])
            message.ack()
            return

        try:
            if action_name == 'Cancel':
                task.status = Task.STATUS_COMPLETED
                task.completed_at = datetime.utcnow()
                task.process.status = ProcessInstance.STATUS_STOPPED
                db.session.commit()
                log.info('Task %d cancelled', task.id)
            else:
                from app.engine import complete_task
                complete_task(task.id, edge_id)
                log.info('Task %d completed, engine advanced', task.id)
        except Exception as exc:
            log.error('Failed to process task %d: %s', task.id, exc)
            db.session.rollback()
            message.reject(requeue=True)
            return

    message.ack()


def main() -> None:
    broker_url = flask_app.config['BROKER_URL']
    log.info('Worker starting — broker: %s', broker_url)

    with get_connection(broker_url) as conn:
        log.info('Connected. Listening on queue %r ...', TASK_QUEUE.name)
        with conn.Consumer(TASK_QUEUE, callbacks=[handle_message], accept=['json']):
            while True:
                try:
                    conn.drain_events(timeout=2)
                except TimeoutError:
                    pass
                except KeyboardInterrupt:
                    log.info('Shutting down.')
                    break


if __name__ == '__main__':
    main()
