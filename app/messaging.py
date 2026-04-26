from kombu import Connection, Exchange, Queue

EXCHANGE = Exchange('workflow', type='direct', durable=True)
TASK_QUEUE = Queue('task.actions', EXCHANGE, routing_key='task.action', durable=True)


def get_connection(broker_url: str) -> Connection:
    return Connection(broker_url)


def publish_task_action(broker_url: str, process_token: str, action_name: str,
                        edge_id: int = None) -> None:
    with get_connection(broker_url) as conn:
        with conn.Producer() as producer:
            producer.publish(
                {
                    'process_token': process_token,
                    'action_name': action_name,
                    'edge_id': edge_id,
                },
                exchange=EXCHANGE,
                routing_key='task.action',
                declare=[TASK_QUEUE],
                serializer='json',
            )
