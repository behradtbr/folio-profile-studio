import pytest
from fastapi.testclient import TestClient
from backend.app import create_app

@pytest.fixture
def app(tmp_path):
    return create_app(tmp_path)

@pytest.fixture
def client(app):
    with TestClient(app, headers={'X-Requested-With':'profile-studio'}) as c:
        yield c

def register(client, email='one@example.test', name='Alex Morgan'):
    result=client.post('/api/register',json={'name':name,'email':email,'password':'a-long-test-passphrase'})
    assert result.status_code==201, result.text
    csrf=client.get('/api/session').json()['csrf']
    client.headers['X-CSRF-Token']=csrf
    return client
