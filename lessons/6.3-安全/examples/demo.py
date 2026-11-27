def authorize(actor, resource, action, approval):
    if actor["tenant"] != resource["tenant"]:
        return "denied"
    if action == "read":
        return "allowed"
    if action == "publish" and actor["role"] == "editor":
        expected = (actor["id"], resource["id"], resource["version"])
        return "allowed" if approval == expected else "needs_approval"
    return "denied"


if __name__ == "__main__":
    actor = {"id": "user-1", "tenant": "demo", "role": "editor", "email": "learner@example.invalid"}
    draft = {"tenant": "demo", "id": "draft-1", "version": 2}
    for action, approval in (("read", None), ("publish", ("user-1", "draft-1", 1)),
                            ("publish", ("user-1", "draft-1", 2))):
        outcome = authorize(actor, draft, action, approval)
        print({"actor_id": actor["id"], "resource_id": draft["id"], "action": action, "outcome": outcome})
