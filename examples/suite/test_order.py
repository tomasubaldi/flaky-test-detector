"""Two tests that share module-level state: the second one only passes after the first."""
REGISTRY = []


def test_a_registers_a_user():
    REGISTRY.append("ada")
    assert REGISTRY == ["ada"]


def test_b_expects_a_registered_user():
    assert REGISTRY, "test_b relies on test_a having run first"
