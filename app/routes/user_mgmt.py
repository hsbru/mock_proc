from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, jsonify, abort, flash
from flask_login import login_required, current_user
from app import db
from app.models.user import User

bp = Blueprint('user_mgmt', __name__)


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated


@bp.route('/users')
@login_required
@admin_required
def index():
    users = User.query.order_by(User.created_at.asc()).all()
    return render_template('users/list.html', users=users)


@bp.route('/users', methods=['POST'])
@login_required
@admin_required
def create():
    username = request.form.get('username', '').strip()
    email = request.form.get('email', '').strip() or None
    password = request.form.get('password', '')
    role = request.form.get('role', User.ROLE_USER)
    if not username or not password:
        abort(400)
    if role not in User.ROLES:
        abort(400)
    if User.query.filter_by(username=username).first():
        flash(f'Username "{username}" is already taken.', 'danger')
        return redirect(url_for('user_mgmt.index'))
    if email and User.query.filter_by(email=email).first():
        flash(f'Email "{email}" is already in use.', 'danger')
        return redirect(url_for('user_mgmt.index'))
    user = User(username=username, email=email, role=role)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return redirect(url_for('user_mgmt.index'))


@bp.route('/users/<int:user_id>', methods=['PATCH'])
@login_required
@admin_required
def update(user_id):
    user = User.query.get_or_404(user_id)
    data = request.get_json(force=True)

    new_email = (data.get('email') or '').strip() or None
    new_role = data.get('role', user.role)
    new_active = data.get('is_active', user.is_active)
    new_password = (data.get('password') or '').strip()

    if new_role not in User.ROLES:
        abort(400)
    if new_email and new_email != user.email:
        if User.query.filter_by(email=new_email).first():
            return jsonify({'error': 'Email already in use'}), 409

    user.email = new_email
    user.role = new_role
    user.is_active = bool(new_active)
    if new_password:
        user.set_password(new_password)
    db.session.commit()
    return jsonify({'success': True})


@bp.route('/users/<int:user_id>', methods=['DELETE'])
@login_required
@admin_required
def delete(user_id):
    if user_id == current_user.id:
        return jsonify({'error': 'Cannot delete your own account'}), 400
    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    return jsonify({'success': True})
