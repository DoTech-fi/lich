import pytest

from lich_core.container import Container


class Repo:
    pass


class Service:
    def __init__(self, repo: Repo):
        self.repo = repo


def test_register_and_resolve_singleton():
    c = Container()
    repo = Repo()
    c.register(Repo, repo)
    assert c.resolve(Repo) is repo
    assert c.resolve(Repo) is repo  # same instance every time


def test_register_factory_is_lazy_and_cached():
    c = Container()
    calls = []
    c.register_factory(Repo, lambda: (calls.append(1), Repo())[1])
    assert calls == []
    first = c.resolve(Repo)
    second = c.resolve(Repo)
    assert first is second
    assert calls == [1]


def test_factory_can_depend_on_container():
    c = Container()
    c.register(Repo, Repo())
    c.register_factory(Service, lambda: Service(c.resolve(Repo)))
    assert c.resolve(Service).repo is c.resolve(Repo)


def test_resolve_unregistered_raises_lookup_error():
    with pytest.raises(LookupError, match="Repo"):
        Container().resolve(Repo)


def test_contains():
    c = Container()
    assert Repo not in c
    c.register(Repo, Repo())
    assert Repo in c


def test_factory_failure_is_retryable():
    from lich_core import Container

    c, state = Container(), {"n": 0}

    def flaky():
        state["n"] += 1
        if state["n"] == 1:
            raise RuntimeError("boom")
        return "ok"

    c.register_factory(str, flaky)
    with pytest.raises(RuntimeError):
        c.resolve(str)
    assert c.resolve(str) == "ok"
