import pytest

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome=yield
    if call.when=="call":
        item.failed=outcome.get_result().failed
