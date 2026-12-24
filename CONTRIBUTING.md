# Contributing

Create a virtual environment, install `.[dev,api]`, and run `make test`, `make lint`, and `make typecheck`. Web changes also require `cd apps/web && npm ci && npm run build`. Add focused tests and update the matching documentation. Never commit credentials, generated `.next` output, local databases, or benchmark artifacts that are not explicitly intended as fixtures.

Changes to memory behavior should explain how source context, critique, reconstruction, utility, and tenant isolation remain observable and safe.
