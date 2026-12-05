# Architecture

## V0.1

A small Python application with two interfaces:

- FastAPI REST API for integration with external agents and services.
- MCP stdio server for tool-oriented agent access.

Both interfaces call the same application services. GEO skills are versioned Markdown files. Organization/site configuration is validated with Pydantic and persisted through SQLAlchemy. SQLite is the local default; PostgreSQL is supported through DATABASE_URL.

## Deliberate limits

- One configured organization context per deployment in V0.1.
- A single bearer token is used for initial agent access.
- No autonomous website publishing.
- No background workflow engine yet.
- Review is a skill and workflow stage in V0.1; the independent review service is V0.3.
- The current config table is organization/site scoped and ready for a later tenant identity migration, but authentication is not yet multi-tenant.

## Extension boundary

Technical audit and AI visibility measurement are adapters. The project should integrate selected capabilities from GEO Optimizer and Limelit rather than copying entire applications.
