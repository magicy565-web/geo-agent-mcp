# Third-party notices

## GEO Optimizer

The optional site-audit adapter integrates the `geo-optimizer-skill` Python package from:

- Repository: https://github.com/Auriti-Labs/geo-optimizer-skill
- Package: https://pypi.org/project/geo-optimizer-skill/
- License: MIT

The package is an optional dependency installed with:

```bash
pip install -e ".[geo-audit]"
```

GEO Agent MCP calls the package's public `run_full_audit` function through a small adapter. The GEO Optimizer source is not vendored into this repository. Its license and copyright notices remain with the upstream package.

The adapter stores the audit provider/version, timestamp, score summary, findings and recommendations as the workflow's audit-step result. Audit scores are diagnostic signals, not probabilities of ChatGPT inclusion or ranking.
