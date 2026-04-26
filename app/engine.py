import json
from datetime import datetime
from app import db

_MAX_AUTO_STEPS = 50  # guard against cycles


def start_process(workflow_id, object_type):
    from app.models.workflow import Workflow, Step
    from app.models.process import ProcessInstance
    from app.models.domain import SleepStudy, Engagement

    workflow = Workflow.query.get_or_404(workflow_id)

    if object_type == 'SleepStudy':
        obj = SleepStudy(state={})
    elif object_type == 'Engagement':
        obj = Engagement(state={})
    else:
        raise ValueError(f'Unknown object type: {object_type}')

    db.session.add(obj)
    db.session.flush()

    process = ProcessInstance(
        workflow_id=workflow_id,
        object_type=object_type,
        object_id=obj.id,
        status=ProcessInstance.STATUS_RUNNING,
    )
    db.session.add(process)
    db.session.flush()

    start = (Step.query
             .filter_by(workflow_id=workflow_id, step_type='start')
             .first()
             or (workflow.steps[0] if workflow.steps else None))

    if start:
        _enter_step(process, start)
    else:
        process.status = ProcessInstance.STATUS_COMPLETED

    db.session.commit()
    return process


def complete_task(task_id, edge_id=None):
    from app.models.process import Task
    from app.models.workflow import Edge

    task = Task.query.get_or_404(task_id)
    if task.status != Task.STATUS_PENDING:
        return

    task.status = Task.STATUS_COMPLETED
    task.completed_at = datetime.utcnow()

    process = task.process
    outgoing = Edge.query.filter_by(source_step_id=task.step_id).all()

    if not outgoing:
        process.status = process.STATUS_COMPLETED
    elif len(outgoing) == 1:
        _traverse(process, outgoing[0])
    elif edge_id:
        edge = Edge.query.filter_by(id=edge_id, source_step_id=task.step_id).first()
        if not edge:
            raise ValueError('Invalid edge for this step')
        _traverse(process, edge)
    else:
        raise ValueError('Multiple outgoing edges — edge_id required')

    db.session.commit()


def _traverse(process, edge):
    _apply_state_updates(process, edge)
    _enter_step(process, edge.target_step)


def _enter_step(process, step, depth=0):
    from app.models.process import ProcessInstance, Task
    from app.models.workflow import Edge

    if depth > _MAX_AUTO_STEPS:
        process.status = ProcessInstance.STATUS_STOPPED
        return

    process.current_step_id = step.id

    if step.step_type == 'end':
        process.status = ProcessInstance.STATUS_COMPLETED
        process.current_step_id = None
        return

    if step.impl_type == 'UI':
        uis = _get_step_uis(process.object_type, step.name, step.ui_name)
        db.session.add(Task(
            process_instance_id=process.id,
            step_id=step.id,
            uis=json.dumps(uis) if uis else None,
        ))
        return

    # Non-UI step: auto-advance; if multiple outgoing edges, create a task for the user to pick
    outgoing = Edge.query.filter_by(source_step_id=step.id).all()

    if not outgoing:
        process.status = ProcessInstance.STATUS_COMPLETED
        return

    if len(outgoing) == 1:
        _apply_state_updates(process, outgoing[0])
        _enter_step(process, outgoing[0].target_step, depth + 1)
    else:
        # Decision point with multiple edges — surface as a user task
        db.session.add(Task(process_instance_id=process.id, step_id=step.id))


def _get_step_uis(object_type: str, step_name: str, ui_name: str = None) -> list:
    """Return JSON-serialisable UI list for the given object type and step name.

    If ui_name is given, return only the matching UI (searched across all step keys).
    """
    from app.services.entity_registry import ENTITY_REGISTRY
    entry = ENTITY_REGISTRY.get(object_type, {})
    if ui_name:
        for step_uis in entry.get('uis', {}).values():
            for u in step_uis:
                if u.get('name') == ui_name:
                    return [u]
        return []
    return entry.get('uis', {}).get(step_name.lower(), [])


def _apply_state_updates(process, edge):
    if not edge.state_updates:
        return
    updates = edge.state_updates_dict
    if not updates:
        return
    from app.models.domain import SleepStudy, Engagement
    obj = (SleepStudy.query.get(process.object_id)
           if process.object_type == 'SleepStudy'
           else Engagement.query.get(process.object_id))
    if obj is not None:
        state = dict(obj.state or {})
        state.update(updates)
        obj.state = state
