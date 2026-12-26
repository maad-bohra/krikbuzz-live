from app.seed_demo_users import DEMO_USERS, seed


def test_demo_logins_work_and_roles_are_right(world):
    with world.session() as db:
        assert seed(db) == ["demo_fan", "demo_admin"]
        assert seed(db) == []  # running it again changes nothing
    tokens = {}
    for username, email, password, role in DEMO_USERS:
        reply = world.client.post("/api/auth/login", json={"email": email, "password": password})
        assert reply.status_code == 200 and reply.json()["user"]["role"] == role
        tokens[role] = {"Authorization": f"Bearer {reply.json()['access_token']}"}
    assert world.client.get("/api/admin/users/activity", headers=tokens["admin"]).status_code == 200
    assert world.client.get("/api/admin/users/activity", headers=tokens["fan"]).status_code == 403
