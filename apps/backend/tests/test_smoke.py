import importlib


def test_yada_package_imports() -> None:
    module = importlib.import_module("yada")
    assert module.__name__ == "yada"
