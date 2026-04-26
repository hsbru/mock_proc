import json
from flask import Blueprint, render_template, request, redirect, url_for, jsonify, abort
from flask_login import login_required
from app import db
from app.models.workflow import Workflow, Step, Edge

bp = Blueprint('workflow', __name__)


@bp.before_request
@login_required
def require_login():
    pass


@bp.route('/')
def index():
    from app.services.entity_registry import ENTITY_REGISTRY
    workflows = Workflow.query.order_by(Workflow.created_at.desc()).all()
    return render_template('workflows/list.html', workflows=workflows,
                           entity_registry=ENTITY_REGISTRY)


@bp.route('/workflows', methods=['POST'])
def create_workflow():
    from app.services.entity_registry import ENTITY_REGISTRY
    name = request.form.get('name', '').strip()
    description = request.form.get('description', '').strip()
    object_type = request.form.get('object_type', '').strip() or None
    if not name:
        abort(400)
    if object_type and object_type not in ENTITY_REGISTRY:
        abort(400)
    workflow = Workflow(name=name, description=description or None, object_type=object_type)
    db.session.add(workflow)
    db.session.commit()
    return redirect(url_for('workflow.detail', workflow_id=workflow.id))


@bp.route('/workflows/<int:workflow_id>')
def detail(workflow_id):
    from app.services.entity_registry import ENTITY_REGISTRY
    workflow = Workflow.query.get_or_404(workflow_id)
    return render_template('workflows/detail.html', workflow=workflow,
                           entity_registry=ENTITY_REGISTRY)


@bp.route('/workflows/<int:workflow_id>', methods=['DELETE'])
def delete_workflow(workflow_id):
    workflow = Workflow.query.get_or_404(workflow_id)
    db.session.delete(workflow)
    db.session.commit()
    return jsonify({'success': True})


@bp.route('/workflows/<int:workflow_id>/steps', methods=['POST'])
def add_step(workflow_id):
    workflow = Workflow.query.get_or_404(workflow_id)
    name = request.form.get('name', '').strip()
    description = request.form.get('description', '').strip()
    step_type = request.form.get('step_type', 'task').strip()
    impl_type = request.form.get('impl_type', '').strip() or None
    entity_type = request.form.get('entity_type', '').strip() or None
    ui_name = request.form.get('ui_name', '').strip() or None
    if not name:
        abort(400)
    if impl_type and impl_type not in Step.IMPL_TYPES:
        abort(400)
    step = Step(
        workflow_id=workflow.id,
        name=name,
        description=description or None,
        step_type=step_type,
        impl_type=impl_type,
        entity_type=entity_type,
        ui_name=ui_name,
    )
    db.session.add(step)
    db.session.commit()
    return redirect(url_for('workflow.detail', workflow_id=workflow_id))


@bp.route('/workflows/<int:workflow_id>/steps/<int:step_id>', methods=['PATCH'])
def update_step(workflow_id, step_id):
    step = Step.query.filter_by(id=step_id, workflow_id=workflow_id).first_or_404()
    data = request.get_json(force=True)
    name = (data.get('name') or '').strip()
    if not name:
        abort(400)
    impl_type = (data.get('impl_type') or '').strip() or None
    if impl_type and impl_type not in Step.IMPL_TYPES:
        abort(400)
    step.name = name
    step.description = (data.get('description') or '').strip() or None
    step.step_type = (data.get('step_type') or 'task').strip()
    step.impl_type = impl_type
    step.entity_type = (data.get('entity_type') or '').strip() or None
    step.ui_name = (data.get('ui_name') or '').strip() or None
    db.session.commit()
    return jsonify({'success': True})


@bp.route('/workflows/<int:workflow_id>/steps/<int:step_id>', methods=['DELETE'])
def delete_step(workflow_id, step_id):
    step = Step.query.filter_by(id=step_id, workflow_id=workflow_id).first_or_404()
    Edge.query.filter(
        (Edge.source_step_id == step_id) | (Edge.target_step_id == step_id)
    ).delete()
    db.session.delete(step)
    db.session.commit()
    return jsonify({'success': True})


@bp.route('/workflows/<int:workflow_id>/edges', methods=['POST'])
def add_edge(workflow_id):
    Workflow.query.get_or_404(workflow_id)
    source_id = request.form.get('source_step_id', type=int)
    target_id = request.form.get('target_step_id', type=int)
    name = request.form.get('name', '').strip()
    condition = request.form.get('condition', '').strip()
    state_updates_raw = request.form.get('state_updates', '').strip()

    if not source_id or not target_id or source_id == target_id:
        abort(400)

    Step.query.filter_by(id=source_id, workflow_id=workflow_id).first_or_404()
    Step.query.filter_by(id=target_id, workflow_id=workflow_id).first_or_404()

    state_updates = None
    if state_updates_raw:
        try:
            parsed = json.loads(state_updates_raw)
            if isinstance(parsed, dict) and parsed:
                state_updates = json.dumps(parsed)
        except (ValueError, TypeError):
            abort(400)

    edge = Edge(
        workflow_id=workflow_id,
        source_step_id=source_id,
        target_step_id=target_id,
        name=name or None,
        condition=condition or None,
        state_updates=state_updates,
    )
    db.session.add(edge)
    db.session.commit()
    return redirect(url_for('workflow.detail', workflow_id=workflow_id))


@bp.route('/workflows/<int:workflow_id>/edges/<int:edge_id>', methods=['PATCH'])
def update_edge(workflow_id, edge_id):
    edge = Edge.query.filter_by(id=edge_id, workflow_id=workflow_id).first_or_404()
    data = request.get_json(force=True)

    source_id = data.get('source_step_id')
    target_id = data.get('target_step_id')
    if source_id and target_id:
        if source_id == target_id:
            abort(400)
        Step.query.filter_by(id=source_id, workflow_id=workflow_id).first_or_404()
        Step.query.filter_by(id=target_id, workflow_id=workflow_id).first_or_404()
        edge.source_step_id = source_id
        edge.target_step_id = target_id

    edge.name = (data.get('name') or '').strip() or None
    edge.condition = (data.get('condition') or '').strip() or None

    state_updates_raw = (data.get('state_updates') or '').strip()
    if state_updates_raw:
        try:
            parsed = json.loads(state_updates_raw)
            edge.state_updates = json.dumps(parsed) if isinstance(parsed, dict) and parsed else None
        except (ValueError, TypeError):
            abort(400)
    else:
        edge.state_updates = None

    db.session.commit()
    return jsonify({'success': True})


@bp.route('/workflows/<int:workflow_id>/edges/<int:edge_id>', methods=['DELETE'])
def delete_edge(workflow_id, edge_id):
    edge = Edge.query.filter_by(id=edge_id, workflow_id=workflow_id).first_or_404()
    db.session.delete(edge)
    db.session.commit()
    return jsonify({'success': True})


@bp.route('/api/workflows/<int:workflow_id>/graph')
def graph_data(workflow_id):
    workflow = Workflow.query.get_or_404(workflow_id)
    return jsonify(workflow.to_graph())
