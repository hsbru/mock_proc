import json
from datetime import datetime
from app import db


class ProcessInstance(db.Model):
    __tablename__ = 'process_instances'

    STATUS_RUNNING = 'running'
    STATUS_COMPLETED = 'completed'
    STATUS_STOPPED = 'stopped'

    id = db.Column(db.Integer, primary_key=True)
    workflow_id = db.Column(db.Integer, db.ForeignKey('workflows.id'), nullable=False)
    object_type = db.Column(db.String(50), nullable=False)
    object_id = db.Column(db.Integer, nullable=False)
    current_step_id = db.Column(db.Integer, db.ForeignKey('steps.id'), nullable=True)
    status = db.Column(db.String(20), nullable=False, default=STATUS_RUNNING)
    started_at = db.Column(db.DateTime, default=datetime.utcnow)

    workflow = db.relationship('Workflow')
    current_step = db.relationship('Step', foreign_keys=[current_step_id])
    tasks = db.relationship('Task', backref='process', lazy=True,
                            cascade='all, delete-orphan',
                            order_by='Task.created_at')


class Task(db.Model):
    __tablename__ = 'tasks'

    STATUS_PENDING = 'pending'
    STATUS_COMPLETED = 'completed'

    id = db.Column(db.Integer, primary_key=True)
    process_instance_id = db.Column(db.Integer, db.ForeignKey('process_instances.id'),
                                    nullable=False)
    step_id = db.Column(db.Integer, db.ForeignKey('steps.id'), nullable=False)
    status = db.Column(db.String(20), nullable=False, default=STATUS_PENDING)
    uis = db.Column(db.Text)  # JSON snapshot of available UIs when task was created
    assigned_to_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    process_token = db.Column(db.String(64), nullable=True, unique=True)
    ready_at = db.Column(db.DateTime, nullable=True)  # when the claim token expires and task is open again
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime, nullable=True)

    step = db.relationship('Step')
    assigned_to = db.relationship('User', foreign_keys=[assigned_to_id])

    @property
    def uis_list(self) -> list:
        if not self.uis:
            return []
        try:
            return json.loads(self.uis)
        except (ValueError, TypeError):
            return []
