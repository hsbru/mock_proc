from flask import Blueprint, render_template, request, redirect, url_for, jsonify, abort
from flask_login import login_required
from app import db
from app.models.domain import Engagement
from app.models.process import ProcessInstance

bp = Blueprint('engagement', __name__)


@bp.before_request
@login_required
def require_login():
    pass


@bp.route('/engagements')
def index():
    engagements = Engagement.query.order_by(Engagement.id.desc()).all()
    process_counts = {
        row[0]: row[1]
        for row in db.session.query(
            ProcessInstance.object_id,
            db.func.count(ProcessInstance.id)
        )
        .filter_by(object_type='Engagement')
        .group_by(ProcessInstance.object_id)
        .all()
    }
    return render_template('engagements/list.html',
                           engagements=engagements,
                           process_counts=process_counts)


@bp.route('/engagements', methods=['POST'])
def create():
    note = request.form.get('note', '').strip() or None
    reference = request.form.get('reference', '').strip() or None
    eng = Engagement(state={}, note=note, reference=reference)
    db.session.add(eng)
    db.session.commit()
    return redirect(url_for('engagement.index'))


@bp.route('/engagements/<int:eng_id>', methods=['PATCH'])
def update(eng_id):
    eng = Engagement.query.get_or_404(eng_id)
    data = request.get_json(force=True)
    eng.note = (data.get('note') or '').strip() or None
    eng.reference = (data.get('reference') or '').strip() or None
    db.session.commit()
    return jsonify({'success': True})


@bp.route('/engagements/<int:eng_id>', methods=['DELETE'])
def delete(eng_id):
    eng = Engagement.query.get_or_404(eng_id)
    ProcessInstance.query.filter_by(object_type='Engagement', object_id=eng_id).delete()
    db.session.delete(eng)
    db.session.commit()
    return jsonify({'success': True})
