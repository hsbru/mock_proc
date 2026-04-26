from app import db


class SleepStudy(db.Model):
    __tablename__ = 'sleep_studies'

    id = db.Column(db.Integer, primary_key=True)
    state = db.Column(db.JSON, nullable=False, default=dict)
    last_process_token = db.Column(db.String(256), nullable=True)


class Engagement(db.Model):
    __tablename__ = 'engagements'

    id = db.Column(db.Integer, primary_key=True)
    state = db.Column(db.JSON, nullable=False, default=dict)
    note = db.Column(db.Text)
    reference = db.Column(db.String(255))
    last_process_token = db.Column(db.String(256), nullable=True)
