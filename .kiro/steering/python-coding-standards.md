---
inclusion: fileMatch
fileMatchPattern: "**/*.py"
---

<!------------------------------------------------------------------------------------
   Add rules to this file or a short description and have Kiro refine them for you.
   
   Learn about inclusion modes: https://kiro.dev/docs/steering/#inclusion-modes
-------------------------------------------------------------------------------------> 


# Python Coding Standards

## Naming Conventions

- Use `snake_case` for variables, functions, and module names
- Use `PascalCase` for classes
- Use `UPPER_SNAKE_CASE` for constants
- Use descriptive names that explain purpose (avoid single letters except in loops)
- Prefix private methods/attributes with single underscore: `_internal_method`
- Avoid double underscore prefix unless name mangling is specifically needed
- Use meaningful variable names: `user_count` not `uc`, `max_retries` not `mr`

## Code Style

- Follow PEP 8 guidelines strictly
- Use Ruff for code formatting and linting (line length: 140 characters)
- Use type hints for all public functions and class methods
- Maximum line length: 140 characters (configured in pyproject.toml)
- Use f-strings for string formatting, not % or .format()
- Avoid wildcard imports (`from module import *`)
- Use absolute imports from `src/` package
- When creating a blank line do include any blank whitespace

## Type Hints

- Always include type hints for function parameters and return values
- Use `Optional[Type]` for nullable values
- Use `Union[Type1, Type2]` for multiple possible types
- Use `List[Type]`, `Dict[KeyType, ValueType]`, `Set[Type]` for collections
- Use `Any` sparingly and only when truly necessary
- For async functions, use `async def` with proper return type hints

```python
# Good
async def fetch_user(user_id: str) -> Optional[User]:
    """Fetch user by ID."""
    pass

# Bad
async def fetch_user(user_id):
    pass
```

## File Structure

- One class per file for large classes (>200 lines)
- Group related functions in modules
- Use `__init__.py` files for package organization (keep minimal)
- Separate tests in `tests/` directory mirroring `water_supply/` structure
- Keep files focused and under 500 lines when possible
- Order: imports, constants, classes, functions

## Import Organization

```python
# Standard library imports
import os
import sys
from typing import Optional, List

# Third-party imports
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# Local application imports
from water_supply.core.config import settings
from water_supply.models.supply import WaterSupply
```

## Documentation

- Use docstrings for all public functions, classes, and modules
- Follow Google docstring style consistently
- Include type information in docstrings
- Document exceptions that can be raised
- Add inline comments for complex logic only

```python
def process_query(query: str, max_results: int = 10) -> List[SearchResult]:
    """Process search query and return results.

    Args:
        query: The search query string
        max_results: Maximum number of results to return (default: 10)

    Returns:
        List of SearchResult objects ordered by relevance

    Raises:
        ValueError: If query is empty or max_results is negative
        SearchError: If search service is unavailable
    """
    pass
```

## Error Handling

- Use specific exception types, not bare `except:`
- Create custom exceptions for domain-specific errors
- Always log exceptions with context
- Use `raise ... from e` to preserve exception chain
- Clean up resources with context managers or try/finally

```python
# Good
try:
    result = await search_service.query(text)
except SearchServiceError as e:
    logger.error(f"Search failed for query: {text}", exc_info=True)
    raise SearchError("Unable to complete search") from e

# Bad
try:
    result = await search_service.query(text)
except:
    pass
```

## Async/Await Best Practices

- Use `async def` for I/O-bound operations
- Always `await` async functions
- Use `asyncio.gather()` for concurrent operations
- Don't mix sync and async code without proper handling
- Use async context managers (`async with`) for resources

```python
# Good - concurrent execution
results = await asyncio.gather(
    fetch_user(user_id),
    fetch_preferences(user_id),
    fetch_history(user_id)
)

# Bad - sequential execution
user = await fetch_user(user_id)
prefs = await fetch_preferences(user_id)
history = await fetch_history(user_id)
```

## Configuration Management

- Use environment variables for configuration
- Never hardcode secrets or credentials
- Use Pydantic Settings for configuration validation
- Provide sensible defaults where appropriate
- Document all configuration options

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    """Application settings loaded from environment."""

    aws_region: str = "us-east-1"
    opensearch_host: str
    opensearch_port: int = 443
    log_level: str = "INFO"

    class Config:
        env_file = ".env"
```

## Testing Standards

- Write tests for all business logic
- Use pytest fixtures for common setup
- Mock external dependencies (AWS, etc.)
- Use descriptive test names: `test_should_return_error_when_query_empty`
- Organize tests with markers: `@pytest.mark.unit`, `@pytest.mark.integration`
- Aim for >80% code coverage
- Test both success and failure paths

```python
@pytest.mark.unit
async def test_should_validate_query_length():
    """Test that queries exceeding max length are rejected."""
    long_query = "x" * 1001
    with pytest.raises(ValidationError):
        await validate_query(long_query)
```

## Logging Best Practices

- Use structured logging with JSON format
- Include context in log messages (user_id, request_id, etc.)
- Use appropriate log levels: DEBUG, INFO, WARNING, ERROR, CRITICAL
- Never log sensitive data (passwords, tokens, PII)
- Log exceptions with `exc_info=True` for stack traces

```python
logger.info(
    "Agent execution completed",
    extra={
        "conversation_id": conv_id,
        "duration_ms": duration,
        "tool_count": len(tools_used)
    }
)
```

## Security Best Practices

- Validate all user inputs with Pydantic models
- Sanitize data before logging or storing
- Use parameterized queries for database operations
- Never execute user-provided code
- Keep dependencies updated (use `pip-audit` or `safety`)
- Use secrets management (AWS SSM, not environment variables in production)

## Performance Optimization

- Use async/await for I/O operations
- Implement caching for frequently accessed data
- Use connection pooling for external services
- Profile code before optimizing (don't guess)
- Avoid N+1 queries
- Use generators for large datasets

```python
# Good - generator for memory efficiency
def process_large_dataset(items: List[Item]) -> Generator[Result, None, None]:
    for item in items:
        yield process_item(item)

# Bad - loads everything into memory
def process_large_dataset(items: List[Item]) -> List[Result]:
    return [process_item(item) for item in items]
```

## Code Organization Principles

- Keep functions small and focused (single responsibility)
- Avoid deep nesting (max 3-4 levels)
- Extract complex conditions into named variables or functions
- Use early returns to reduce nesting
- Prefer composition over inheritance
- Keep classes cohesive (related methods and data)
- Avoid imports within functions

```python
# Good - early return reduces nesting
def process_request(request: Request) -> Response:
    if not request.is_valid():
        return error_response("Invalid request")

    if not user.has_permission():
        return error_response("Unauthorized")

    return success_response(process(request))

# Bad - deep nesting
def process_request(request: Request) -> Response:
    if request.is_valid():
        if user.has_permission():
            return success_response(process(request))
        else:
            return error_response("Unauthorized")
    else:
        return error_response("Invalid request")
```

## Dependency Management

- Pin exact versions in requirements.txt
- Use requirements-dev.txt for development dependencies
- Keep dependencies minimal (avoid bloat)
- Regularly update dependencies for security patches
- Document why each major dependency is needed

## SonarQube Code Quality

This project uses SonarQube for code quality analysis. Address all issues before merging:

### Common Sonar Issues to Fix

**Security Hotspots:**
- Never log sensitive data (passwords, tokens, API keys)
- Validate all user inputs
- Use parameterized queries
- Avoid hardcoded credentials

**Code Smells:**
- Reduce cognitive complexity (max 15)
- Remove duplicate code blocks
- Fix unused imports and variables
- Avoid too many parameters (max 7)
- Keep functions under 50 lines

**Bugs:**
- Fix potential null pointer exceptions
- Handle all exception cases
- Close resources properly (use context managers)
- Fix type inconsistencies

**Coverage:**
- Maintain >90% code coverage
- Test both success and failure paths
- Mock external dependencies in unit tests

### Running Sonar Locally

```bash
# Run tests with coverage
pytest --cov=src --cov-report=xml

# View sonar-project.properties for configuration
cat sonar-project.properties
```

### Addressing Sonar Findings

1. Review Sonar report in CI/CD pipeline
2. Fix critical and high-severity issues first
3. Address code smells that impact maintainability
4. Add tests to improve coverage
5. Document any accepted technical debt

## Code Review Checklist

Before submitting code, verify:
- [ ] All functions have type hints
- [ ] All public functions have docstrings
- [ ] Tests are written and passing
- [ ] No hardcoded secrets or credentials
- [ ] Error handling is comprehensive
- [ ] Logging is appropriate and doesn't expose sensitive data
- [ ] Code follows naming conventions
- [ ] Imports are organized correctly
- [ ] Ruff has been run (format and check)
- [ ] No commented-out code or debug prints
- [ ] **All Sonar issues addressed or documented**
- [ ] **Pre-commit hooks pass**

## Pre-commit Hooks

### Setup

```bash
# Install pre-commit
pip install pre-commit

# Install hooks
pre-commit install

# Run manually on all files
pre-commit run --all-files
```

### Troubleshooting Hook Failures

**Hook execution failed with exit code 1:**

```bash
# 1. Run hooks manually to see detailed errors
pre-commit run --all-files

# 2. Fix specific issues:

# Trailing whitespace - auto-fixed by hook
# Just re-run: git add . && git commit

# Ruff formatting issues
ruff format src/ tests/
ruff check --fix src/ tests/
# Fix reported issues manually

# 3. Stage fixes and commit again
git add .
git commit -m "Fix pre-commit issues"
```

**Common Hook Errors:**
- **Exit code 1**: Formatting or linting violations found
- **No output captured**: File syntax errors or missing dependencies
- **Import errors**: Virtual environment not activated

**Skip hooks (emergency only):**
```bash
# Not recommended - only for emergencies
git commit --no-verify
```

**Update hooks:**
```bash
# Update to latest hook versions
pre-commit autoupdate
```

