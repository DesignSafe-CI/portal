# Client

This repository is a pnpm workspace containing the client application and the
packages in `modules/`.

## Install

```sh
pnpm install
```

## Common commands

```sh
pnpm start             # Start the Vite development server on port 4200
pnpm build             # Build the client application
pnpm test              # Run application tests
pnpm test:workspaces   # Run tests in every module package
pnpm typecheck         # Type-check the application and module projects
pnpm lint              # Lint the workspace
pnpm e2e               # Run Playwright end-to-end tests
```

Run a command for one module with pnpm's workspace filter:

```sh
pnpm --filter @client/workspace test
```

## TypeScript configuration

The `@client/tsconfig` workspace package in `modules/tsconfig` shares compiler
settings through `@client/tsconfig/base.json`, `@client/tsconfig/lib.json`, and
`@client/tsconfig/spec.json`. Every consumer declares it as a `workspace:*`
devDependency; run `pnpm install` after adding a consumer.

`pnpm typecheck` runs `tsc --build` to check both projects. `pnpm tsc -b` at the
root does the same. The application check uses its own compiler options;
per-module configs remain available for editor production checks and optional
standalone typechecking. `pnpm build` runs both root typechecks before Vite.
