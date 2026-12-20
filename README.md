# fhir-ig-workflows

Shared GitHub Actions workflows for building and publishing FHIR Implementation Guides created from [IneraFHIRTemplate](https://github.com/Inera-AB/IneraFHIRTemplate).

An IG repo keeps only short caller workflows that point here. Fixes and improvements to the build and release flow are made once, in this repo, and reach every IG that uses the same major version.

## Workflows

| Workflow | What it does | Caller permissions |
|---|---|---|
| `build.yml` | Branch build. Deploys `main` to the root and other branches to `branches/<branch>/` of the IG repo's own GitHub Pages; updates the IG's entry in the IG catalog | `contents: write` |
| `release.yml` | Publishes a release with IG Publisher's publication mode (`-go-publish`) into the shared web root, at `https://fhir.inera.se/ig/<name>/<version>/` (`<name>` is the third part of the package id). A tag publishes to `web-repo`, a manual run on a branch to `test-web-repo` | `contents: read` |
| `validate.yml` | Runs SUSHI and keeps the output as an artifact | — |
| `pr-qa.yml` | Builds the IG of a pull request and posts the QA summary as a comment | `contents: read`, `pull-requests: write` |
| `cleanup.yml` | Removes a deleted branch's build directory from `gh-pages` | `contents: write` |

They use five composite actions from this repo:

- `actions/setup-ig-tools`: Node.js and SUSHI, Java, Ruby and Jekyll, the FHIR package cache and the IG Publisher
- `actions/qa-comment`: the QA comment on pull requests
- `actions/history-assets`: copies the history template's styles and scripts into an IG folder in the web root, which the publisher only does on a first publication
- `actions/inera-dependencies`: puts the Inera packages an IG depends on (package ids starting with `inera.`) into the FHIR package cache, from the release on fhir.inera.se or else from the dependency's CI build, since Inera's packages are not on packages.fhir.org yet. Used by `setup-ig-tools` and `validate.yml`
- `actions/package-feed-exclude`: removes an IG's packages from the web root's package feed (used by `release.yml` with `package-feed: false`)

## Using them from an IG repo

An IG repo has five callers, one per workflow. They come with [IneraFHIRTemplate](https://github.com/Inera-AB/IneraFHIRTemplate/tree/main/.github/workflows) when the repo is created with *Use this template*. Setting up the repo (Actions write permissions, `FHIR_PORTAL_TOKEN`, GitHub Pages, the `develop` branch) is described in the template's README under [Creating a new IG from this template](https://github.com/Inera-AB/IneraFHIRTemplate#creating-a-new-ig-from-this-template).

```yaml
# .github/workflows/publish.yml
name: Build and publish IG
on:
  push:
    branches: [main, develop, 'feature/**', 'support/**']
  workflow_dispatch:
permissions:
  contents: write
jobs:
  build:
    uses: Inera-AB/fhir-ig-workflows/.github/workflows/build.yml@v1
    secrets: inherit
```

```yaml
# .github/workflows/release.yml
name: Publish release
on:
  push:
    tags:
      - '[0-9]+.[0-9]+.[0-9]+'
      - '[0-9]+.[0-9]+.[0-9]+-*'
  workflow_dispatch:
permissions:
  contents: read
jobs:
  release:
    uses: Inera-AB/fhir-ig-workflows/.github/workflows/release.yml@v1
    secrets: inherit
```

The template's own `release.yml` also has `with: package-feed: false`, which keeps the template out of the FHIR package registry. An IG made from the template removes those two lines.

```yaml
# .github/workflows/validate.yml
name: Validate FSH
on:
  push:
    branches-ignore: [main]
  pull_request:
permissions:
  contents: read
jobs:
  validate:
    uses: Inera-AB/fhir-ig-workflows/.github/workflows/validate.yml@v1
```

```yaml
# .github/workflows/pr-qa.yml
name: IG Publisher QA on PR
on:
  pull_request:
    types: [opened, synchronize, reopened]
permissions:
  contents: read
  pull-requests: write
jobs:
  qa:
    uses: Inera-AB/fhir-ig-workflows/.github/workflows/pr-qa.yml@v1
```

```yaml
# .github/workflows/cleanup.yml
name: Cleanup branch build
on:
  delete:
permissions:
  contents: write
jobs:
  cleanup:
    uses: Inera-AB/fhir-ig-workflows/.github/workflows/cleanup.yml@v1
```

Inputs with their defaults are listed at the top of each workflow. The ones a caller is most likely to change:

| Input | Workflows | Default |
|---|---|---|
| `tx-server` | `build`, `release`, `pr-qa` | `https://tx.fhir.org/r4` in `build` and `release`; `n/a` (no terminology server) in `pr-qa`. An R5 IG uses `https://tx.fhir.org/r5` in all three: without a server, the QA build reports false errors on R5 core value sets such as `SearchParameter.base` |
| `web-repo` | `release` | `inera-ab/fhir-portal` |
| `test-web-repo` | `release` | `inera-ab/fhir-portal-test` |
| `catalog-repo` | `build` | `inera-ab/fhir-portal` |
| `publisher-version` | `build`, `release`, `pr-qa` | Empty: the IG Publisher version this release of fhir-ig-workflows pins, currently 3.0.4. An IG leaves it out; set it only to try a newer release or to stay on an older one for a while. `latest` takes the newest IG Publisher release |
| `package-feed` | `release` | `true`. `false` keeps the IG out of the package feed, and so out of the FHIR package registry (packages.fhir.org), while it is still published on the web site. For a template or a demo IG. (Inera's package feed is not registered in FHIR/ig-registry yet; that happens when the first real IG is published) |

### Secrets

`release.yml` and `build.yml` write to the web repos with a token from the organisation's GitHub App (`actions/web-token`):

| Secret | Content |
|---|---|
| `FHIR_PORTAL_APP_ID` | The GitHub App's id. |
| `FHIR_PORTAL_APP_KEY` | The GitHub App's private key (the whole `.pem` file). |
| `FHIR_PORTAL_TOKEN` | Optional fallback: a fine-grained PAT with **Contents: Read and write** on the web repos. Used only when the app secrets are not set, and the run then warns. To be removed. |

The app has **Contents: Read and write** and is installed only on the web repos (`inera-ab/fhir-portal`, `inera-ab/fhir-portal-test`). Its secrets are organisation secrets, available to the IG repos that may publish; `secrets: inherit` passes them on. A token is fetched right before it is used, since an app token is valid for one hour and a publication run can take longer.

Repos outside the organisation pass their own token explicitly:

```yaml
jobs:
  release:
    uses: Inera-AB/fhir-ig-workflows/.github/workflows/release.yml@v1
    with:
      web-repo: example-org/fhir-site
      test-web-repo: example-org/fhir-site-test
    secrets:
      FHIR_PORTAL_TOKEN: ${{ secrets.WEB_TOKEN }}
```

The process for IG authors (branches, versions, releases, registration) is described in Swedish in the template's [`docs/`](https://github.com/Inera-AB/IneraFHIRTemplate/tree/main/docs).

The web repo needs the files IG Publisher's publication mode expects in its web root (`publish-setup.json`, feeds, `package-registry.json`, `templates/`); see [inera-ab/fhir-portal](https://github.com/Inera-AB/fhir-portal).

## Versions

Callers pin a major version: `@v1`. `v1` is a moving tag that points to the latest `v1.x.y` release.

- A fix or a backwards-compatible addition: tag `v1.x.y` and move `v1` to it. Every caller on `@v1` gets it on its next run.
- A change that needs callers to change (a new required input, a renamed workflow, a different web root layout): release as `v2`. Callers move to `@v2` when they are ready.

The workflows refer to the composite actions in this repo by the same major version (`@v1`). A new major version updates those references too.

Before moving `v1`, test the change from an IG repo against the test web root: point a branch's caller at the commit (`@<sha>`) and run *Publish release* manually on that branch. A change to a composite action is only picked up if the workflow's reference to it points at the same commit while testing.

## Upgrading the IG Publisher

Every IG builds and publishes with the IG Publisher version set as `PINNED_PUBLISHER_VERSION` in `actions/setup-ig-tools/action.yml`, not with the newest release. A new IG Publisher release can change what gets published, and a published version is never published again, so a new release reaches the IGs only after it has been tried:

1. Run *Test: ny IG Publisher-version* in [fhir-portal-test](https://github.com/Inera-AB/fhir-portal-test) with the new version. It builds a test IG with the pinned and the new version and shows the differences in QA messages and on every page.
2. Raise `PINNED_PUBLISHER_VERSION` in a pull request here.
3. Point a branch of an IG repo (IneraFHIRTemplate, and an R5 IG such as tjanstekatalog) at the pull request's commit (`@<sha>`), open a pull request there and compare the QA comment with the one from the current version, then run *Publish release* manually on the branch and check the pages in the test web root.
4. Merge, tag `v1.x.y` and move `v1` to it (see [Versions](#versions)). Every IG on `@v1` uses the new version from its next run.

To try a newer IG Publisher in a single IG before that, set `publisher-version` in its callers, and remove it again once the pinned version has caught up.

## Development

```bash
node --test actions/qa-comment/*.test.js
(cd actions/package-feed-exclude && python3 -m unittest test_remove_feed_items)
actionlint
```

The `Test` workflow runs both on every push and pull request.
