import os

basedir = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-prod')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Swap to amqp://guest:guest@localhost// for RabbitMQ in production
    BROKER_URL = os.environ.get(
        'BROKER_URL',
        f'sqla+sqlite:///{os.path.join(os.path.abspath(os.path.dirname(__file__)), "workflow.db")}',
    )


class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        f'sqlite:///{os.path.join(basedir, "workflow.db")}',
    )


config = {
    'development': DevelopmentConfig,
    'default': DevelopmentConfig,
}
