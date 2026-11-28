"""Payment routes are off by default (in-memory DB, no network, no real Stripe)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import pytest
from flask import Flask
from flask_login import LoginManager
import types
from models import db

# The repo does not contain blueprints.resume_models / secure_storage / email_service,
# so stub them to import the real blueprint file. The guard under test is in that file.
def _stub(name, **attrs):
    m = types.ModuleType(name); m.__dict__.update(attrs); sys.modules[name] = m
_names = ['ResumeProfile', 'ResumeDocument', 'VideoSubmission', 'PaymentTransaction', 'InterviewBooking', 'IdentityVerification']
_stub('blueprints.resume_models', **{n: type(n, (), {}) for n in _names})
_stub('blueprints.secure_storage', secure_storage=object())
_stub('blueprints.email_service', email_service=object())
from blueprints.resume_marketplace import resume_bp

@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv('RESUME_PAYMENTS_ENABLED', raising=False)
    app = Flask(__name__)
    app.config.update(SECRET_KEY='t', TESTING=False, SQLALCHEMY_DATABASE_URI='sqlite:///:memory:')
    db.init_app(app)
    LoginManager(app)
    app.register_blueprint(resume_bp, url_prefix='/resume')
    with app.app_context():
        db.create_all()
    return app.test_client()

def test_webhook_blocked_by_default(client):
    r = client.post('/resume/stripe/webhook', data='{"type":"payment_intent.succeeded","data":{"object":{"id":"x"}}}')
    assert r.status_code == 503

def test_payment_intent_blocked_by_default(client):
    assert client.post('/resume/api/stripe/create-payment-intent', json={}).status_code == 503

@pytest.mark.parametrize('path', ['/resume/purchase/resume/1', '/resume/purchase/video/1'])
def test_purchase_blocked_by_default(client, path):
    assert client.get(path).status_code == 503

def test_interview_booking_blocked_by_default(client):
    assert client.post('/resume/book/interview/1', data={}).status_code == 503

def test_flag_restores_old_behavior(client, monkeypatch):
    monkeypatch.setenv('RESUME_PAYMENTS_ENABLED', '1')
    assert client.get('/resume/purchase/resume/1').status_code != 503  # reaches login_required

def test_non_payment_route_unaffected(client):
    assert client.get('/resume/terms').status_code != 503
