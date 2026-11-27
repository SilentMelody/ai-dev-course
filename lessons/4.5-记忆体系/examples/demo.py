class Preferences:
    def __init__(self):
        self.values = {}

    def save(self, user, key, value, expires_at):
        if key not in {"language", "theme"}:
            raise ValueError("未知偏好")
        self.values[user, key] = value, expires_at

    def read(self, user, key, now):
        item = self.values.get((user, key))
        return item[0] if item and now < item[1] else None

    def remove(self, user, key):
        self.values.pop((user, key), None)


if __name__ == "__main__":
    store = Preferences()
    store.save("u1", "language", "zh", 20)
    print(store.read("u1", "language", 10), store.read("u2", "language", 10))
    print(store.read("u1", "language", 20))
    store.remove("u1", "language")
    assert store.read("u1", "language", 10) is None
