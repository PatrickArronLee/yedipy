# Publishing

## Build Locally

```shell
python -m pip install -e ".[dev]"
python -m build
python -m twine check dist/*
```

## TestPyPI

```shell
python -m twine upload --repository testpypi dist/*
```

Verify the upload in a fresh virtual environment so the editable install cannot satisfy the check. Replace `0.1.1` with the version you just uploaded.

```shell
python -m venv .venv-testpypi
```

Activate it with `source .venv-testpypi/bin/activate` on macOS or Linux, or `.\.venv-testpypi\Scripts\Activate.ps1` in PowerShell. Install dependencies from PyPI and download only the YediPy wheel from TestPyPI. Use an empty download directory and no extra indexes.

```shell
python -m pip install --index-url https://pypi.org/simple/ "pydantic>=2.11"
python -m pip --isolated download --index-url https://test.pypi.org/simple/ --no-deps --no-cache-dir --only-binary=:all: --dest .venv-testpypi/wheels "yedipy==0.1.1"
python -m pip hash dist/yedipy-0.1.1-py3-none-any.whl .venv-testpypi/wheels/yedipy-0.1.1-py3-none-any.whl
```

Only proceed if the two SHA-256 hashes match.

```shell
python -m pip install --no-index --no-deps .venv-testpypi/wheels/yedipy-0.1.1-py3-none-any.whl
python -m pip check
```

## PyPI Trusted Publishing

The included GitHub Actions workflow publishes when a GitHub release is published. Before using it:

1. Push this directory to its intended GitHub repository.
2. Configure that repository and the `publish.yml` workflow as a trusted publisher in PyPI, or create a pending publisher for the project name `yedipy`.
3. Create and publish a GitHub release with the intended version tag.

The workflow builds the distribution, checks it with Twine, and uploads it using GitHub's OpenID Connect identity. It does not require a PyPI token in the repository.