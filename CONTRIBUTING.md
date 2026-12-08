# Contributing

This is a portfolio project, developed openly but maintained by a single author.
External contributions are welcome for bug reports and documentation fixes.

## Development workflow

1. Fork and clone the repository.
2. Run `make demo` to start PostgreSQL, install dependencies and run the
   whole pipeline once (defaults in `docker-compose.yml`, override them
   with the `POSTGRES_*` environment variables).
3. Run `make test` before opening a pull request.
4. Run `make lint` to check code style (Ruff).

## Commit convention

This repository follows [Conventional Commits](https://www.conventionalcommits.org/):
`feat:`, `fix:`, `docs:`, `test:`, `chore:`, `refactor:`.

## Code of conduct

Be respectful and constructive. No confidential, proprietary, or personal data
should ever be added to this repository — synthetic or public data only.
