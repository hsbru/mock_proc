import json
from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, abort, flash, current_app
from flask_login import login_required, current_user
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
from app import db
from app.models.process import ProcessInstance, Task
from app.models.workflow import Edge
from app.services.entity_registry import ENTITY_REGISTRY

_TOKEN_SALT = 'process-token'
_TOKEN_MAX_AGE = 60  # seconds


def _make_process_token(task_id: int) -> str:
    s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    return s.dumps(task_id, salt=_TOKEN_SALT)


def _decode_process_token(token: str) -> int:
    """Return task_id. Raises SignatureExpired or BadSignature on failure."""
    s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    return s.loads(token, salt=_TOKEN_SALT, max_age=_TOKEN_MAX_AGE)

bp = Blueprint('process', __name__)


@bp.before_request
@login_required
def require_login():
    pass


def _resolve_uis(task: Task) -> list:
    """Return the UI list for a task — from its stored snapshot, or registry fallback."""
    if task.uis:
        try:
            return json.loads(task.uis)
        except (ValueError, TypeError):
            pass
    entry = ENTITY_REGISTRY.get(task.process.object_type, {})
    return entry.get('uis', {}).get(task.step.name.lower(), [])


@bp.route('/tasks')
def task_list():
    now = datetime.utcnow()

    # Release tasks whose claim token has expired
    expired = (Task.query
               .filter_by(status=Task.STATUS_PENDING)
               .filter(Task.ready_at != None, Task.ready_at <= now)
               .all())
    if expired:
        for t in expired:
            t.assigned_to_id = None
            t.process_token = None
            t.ready_at = None
        db.session.commit()

    tasks = (Task.query
             .filter_by(status=Task.STATUS_PENDING)
             .filter(
                 (Task.assigned_to_id == None) |
                 (Task.assigned_to_id == current_user.id)
             )
             .order_by(Task.created_at.asc())
             .all())
    return render_template('tasks/list.html', tasks=tasks)


@bp.route('/tasks/<int:task_id>/claim', methods=['POST'])
def claim_task(task_id):
    task = Task.query.get_or_404(task_id)
    if task.status != Task.STATUS_PENDING:
        abort(400)
    task.assigned_to_id = current_user.id
    task.process_token = _make_process_token(task_id)
    task.ready_at = datetime.utcnow() + timedelta(seconds=_TOKEN_MAX_AGE)
    db.session.commit()
    return redirect(url_for('process.task_form', process_token=task.process_token))


@bp.route('/tasks/form')
def task_form():
    process_token = request.args.get('process_token', '')
    try:
        task_id = _decode_process_token(process_token)
    except SignatureExpired:
        flash('This task form has expired. Please re-open the task.', 'warning')
        return redirect(url_for('process.task_list'))
    except BadSignature:
        abort(403)
    task = Task.query.filter_by(
        id=task_id,
        process_token=process_token,
        status=Task.STATUS_PENDING,
    ).first_or_404()
    edges = Edge.query.filter_by(source_step_id=task.step_id).all()
    uis = _resolve_uis(task)
    return render_template('tasks/form.html', task=task, edges=edges, uis=uis,
                           process_token=process_token)


@bp.route('/tasks/submit', methods=['POST'])
def submit_task():
    from app.models.domain import Engagement
    from app.messaging import publish_task_action

    process_token = request.form.get('process_token', '')
    action_name = request.form.get('action_name', '')

    try:
        task_id = _decode_process_token(process_token)
    except SignatureExpired:
        flash('This task form has expired. Please re-open the task.', 'warning')
        return redirect(url_for('process.task_list'))
    except BadSignature:
        abort(403)

    task = Task.query.filter_by(
        id=task_id,
        process_token=process_token,
        status=Task.STATUS_PENDING,
    ).first_or_404()

    # Apply business object updates synchronously (idempotent via last_process_token)
    if action_name != 'Cancel' and task.process.object_type == 'Engagement':
        eng = Engagement.query.get(task.process.object_id)
        if eng is not None and eng.last_process_token != process_token:
            ui_name = request.form.get('ui_name', '')
            if ui_name == 'Add Note':
                eng.note = request.form.get('note', '')
            elif ui_name == 'Add Reference':
                eng.reference = request.form.get('reference', '')
            eng.last_process_token = process_token
            db.session.commit()

    # Hand off task completion to the worker via the message bus
    edge_id = request.form.get('edge_id', type=int)
    publish_task_action(
        current_app.config['BROKER_URL'],
        process_token=process_token,
        action_name=action_name,
        edge_id=edge_id,
    )

    return redirect(url_for('process.task_list'))


@bp.route('/workflows/<int:workflow_id>/start', methods=['POST'])
def start(workflow_id):
    from app.engine import start_process
    from app.models.workflow import Workflow
    from app.services.entity_registry import ENTITY_REGISTRY
    workflow = Workflow.query.get_or_404(workflow_id)
    object_type = workflow.object_type or request.form.get('object_type', '').strip()
    if object_type not in ENTITY_REGISTRY:
        abort(400)
    start_process(workflow_id, object_type)
    return redirect(url_for('process.task_list'))
