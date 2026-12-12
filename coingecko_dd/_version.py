"""Single source of truth for the package version.

pyproject.toml reads this via setuptools dynamic version, and the HTTP
client sends it in the User-Agent, so the two can never drift apart.
"""

__version__ = "0.2.0"
