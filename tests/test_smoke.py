def test_health(api):
    response = api.get("/health")
    assert response.status_code == 200


def test_whoami(api, auth_headers):
    response = api.get("/whoami", headers=auth_headers)
    assert response.status_code == 200