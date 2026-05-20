"""Tests for SDK decorators, including version validation."""

import pytest
from src.sdk.decorators import agent, task, on_event, validate_version


class TestValidateVersion:
    def test_valid_semver(self):
        assert validate_version("1.0.0") == "1.0.0"
        assert validate_version("0.1.0") == "0.1.0"
        assert validate_version("10.20.30") == "10.20.30"
        assert validate_version("0.0.0") == "0.0.0"
        assert validate_version("999.999.999") == "999.999.999"

    def test_valid_semver_with_pre_release(self):
        assert validate_version("1.0.0-alpha") == "1.0.0-alpha"
        assert validate_version("1.0.0-alpha.1") == "1.0.0-alpha.1"
        assert validate_version("1.0.0-rc.1") == "1.0.0-rc.1"
        assert validate_version("1.0.0-beta.2") == "1.0.0-beta.2"

    def test_valid_semver_with_build_metadata(self):
        assert validate_version("1.0.0+build.42") == "1.0.0+build.42"
        assert validate_version("1.0.0+20260521") == "1.0.0+20260521"

    def test_valid_semver_with_pre_release_and_build(self):
        assert validate_version("1.0.0-alpha.1+build.100") == "1.0.0-alpha.1+build.100"

    def test_invalid_version_missing_patch(self):
        with pytest.raises(ValueError, match="valid semantic version"):
            validate_version("1.0")

    def test_invalid_version_just_major(self):
        with pytest.raises(ValueError, match="valid semantic version"):
            validate_version("1")

    def test_invalid_version_leading_zero_major(self):
        with pytest.raises(ValueError, match="valid semantic version"):
            validate_version("01.0.0")

    def test_invalid_version_non_numeric(self):
        with pytest.raises(ValueError, match="valid semantic version"):
            validate_version("abc.def.ghi")

    def test_invalid_version_empty_string(self):
        with pytest.raises(ValueError, match="valid semantic version"):
            validate_version("")

    def test_invalid_version_type(self):
        with pytest.raises(TypeError, match="version must be a string"):
            validate_version(123)

    def test_invalid_version_none(self):
        with pytest.raises(TypeError, match="version must be a string"):
            validate_version(None)


class TestAgentDecoratorWithVersion:
    def test_agent_valid_version_default(self):
        @agent(name="test-agent")
        class MyAgent:
            pass

        assert MyAgent.__agent_config__["version"] == "1.0.0"

    def test_agent_valid_version_custom(self):
        @agent(name="test-agent", version="2.3.4")
        class MyAgent:
            pass

        assert MyAgent.__agent_config__["version"] == "2.3.4"

    def test_agent_invalid_version_raises(self):
        with pytest.raises(ValueError, match="valid semantic version"):
            @agent(name="test-agent", version="2.3")
            class MyAgent:
                pass

    def test_agent_config_fields(self):
        @agent(name="my-agent", version="3.0.0-rc.1", description="Test agent")
        class MyAgent:
            pass

        config = MyAgent.__agent_config__
        assert config["name"] == "my-agent"
        assert config["version"] == "3.0.0-rc.1"
        assert config["description"] == "Test agent"


class TestTaskDecorator:
    def test_task_config_defaults(self):
        @task()
        async def sample_task():
            return 42

        assert sample_task.__task_config__["name"] == "sample_task"
        assert sample_task.__task_config__["retries"] == 0
        assert sample_task.__task_config__["timeout"] == 300

    def test_task_config_custom(self):
        @task(name="custom-task", retries=3, timeout=600)
        async def sample_task():
            return 42

        config = sample_task.__task_config__
        assert config["name"] == "custom-task"
        assert config["retries"] == 3
        assert config["timeout"] == 600

    def test_task_invoke(self):
        @task(name="test-task", timeout=5)
        async def greet(name: str) -> str:
            return f"Hello, {name}!"

        import asyncio
        result = asyncio.run(greet("World"))
        assert result == "Hello, World!"

    def test_task_timeout(self):
        @task(name="timeout-task", timeout=1)
        async def slow_task():
            import asyncio
            await asyncio.sleep(10)
            return "done"

        import asyncio
        with pytest.raises(TimeoutError, match="timed out after 1s"):
            asyncio.run(slow_task())


class TestOnEventDecorator:
    def test_event_handler_registered(self):
        @on_event("task.completed")
        async def handler():
            return "handled"

        assert handler.__event_handler__ == "task.completed"

    def test_event_handler_called(self):
        @on_event("task.completed")
        async def handler(data: str) -> str:
            return f"Processed: {data}"

        import asyncio
        result = asyncio.run(handler("test-data"))
        assert result == "Processed: test-data"
