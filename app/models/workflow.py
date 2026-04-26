import json
from datetime import datetime
from app import db


class Workflow(db.Model):
    __tablename__ = 'workflows'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    object_type = db.Column(db.String(50), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    steps = db.relationship('Step', backref='workflow', lazy=True, cascade='all, delete-orphan')
    edges = db.relationship('Edge', backref='workflow', lazy=True, cascade='all, delete-orphan')

    def to_graph(self):
        return {
            'nodes': [
                {
                    'id': s.id,
                    'label': s.name,
                    'title': '\n'.join(filter(None, [s.description, s.impl_type, s.entity_type])),
                    'group': s.step_type,
                }
                for s in self.steps
            ],
            'edges': [
                {
                    'id': e.id,
                    'from': e.source_step_id,
                    'to': e.target_step_id,
                    'label': e.name or '',
                    'title': e.tooltip,
                }
                for e in self.edges
            ],
        }


class Step(db.Model):
    __tablename__ = 'steps'

    IMPL_TYPES = ('UI', 'REST', 'Merge')

    id = db.Column(db.Integer, primary_key=True)
    workflow_id = db.Column(db.Integer, db.ForeignKey('workflows.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    step_type = db.Column(db.String(50), default='task')
    impl_type = db.Column(db.String(20))
    entity_type = db.Column(db.String(50))
    ui_name = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Edge(db.Model):
    __tablename__ = 'edges'

    id = db.Column(db.Integer, primary_key=True)
    workflow_id = db.Column(db.Integer, db.ForeignKey('workflows.id'), nullable=False)
    source_step_id = db.Column(db.Integer, db.ForeignKey('steps.id'), nullable=False)
    target_step_id = db.Column(db.Integer, db.ForeignKey('steps.id'), nullable=False)
    name = db.Column(db.String(100))
    condition = db.Column(db.Text)
    state_updates = db.Column(db.Text)  # JSON dict: {"key": "value", ...}
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    source_step = db.relationship('Step', foreign_keys=[source_step_id])
    target_step = db.relationship('Step', foreign_keys=[target_step_id])

    @property
    def state_updates_dict(self) -> dict:
        if not self.state_updates:
            return {}
        try:
            return json.loads(self.state_updates)
        except (ValueError, TypeError):
            return {}

    @property
    def tooltip(self) -> str:
        parts = []
        if self.condition:
            parts.append(f'if: {self.condition}')
        updates = self.state_updates_dict
        if updates:
            parts.append('sets: ' + ', '.join(f'{k} = {v}' for k, v in updates.items()))
        return '\n'.join(parts)
