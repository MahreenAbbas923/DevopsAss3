import pytest
import json
from unittest.mock import patch
from app import app, option_a, option_b


@pytest.fixture
def client():
    app.config['TESTING'] = True

    with app.test_client() as client:
        yield client


# TC-01: Verify homepage
def test_homepage(client):
    response = client.get('/')
    assert response.status_code == 200


# TC-02: Verify voting options
def test_voting_options(client):
    response = client.get('/')

    assert option_a.encode() in response.data
    assert option_b.encode() in response.data


# TC-03: Verify vote submission
@patch('app.get_redis')
def test_vote_submission(mock_redis, client):
    response = client.post('/', data={'vote': 'a'})

    assert response.status_code == 200

    redis_client = mock_redis.return_value
    redis_client.rpush.assert_called_once()

    queue, data = redis_client.rpush.call_args.args

    assert queue == 'votes'
    assert json.loads(data)['vote'] == 'a'
