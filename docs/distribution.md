# Publishing ForkBridge

GitHub attaches the wheel and source distribution to a published release after the release workflow verifies the version and tests the wheel. Wait for both assets to appear before selecting the release for PyPI.

## PyPI trusted publisher

In the [PyPI publishing settings](https://pypi.org/manage/account/publishing/), configure a pending GitHub publisher with the following values.

| PyPI field | Value |
| --- | --- |
| PyPI project name | `forkbridge` |
| Owner | `kexyz254` |
| Repository | `forkbridge` |
| Workflow filename | `publish-pypi.yml` |
| Environment | `pypi` |

For an existing project, configure the publisher in the project's settings instead. In the GitHub repository settings, limit deployments in the `pypi` environment to the main branch. Then run **Publish to PyPI** from `main` with the GitHub release tag as input. GitHub authenticates to PyPI with OpenID Connect and uploads the two validated assets.

## GitHub Action

Repositories can reference the action by its release tag or commit SHA. A Marketplace listing is a separate GitHub release setting that requires the repository owner's Marketplace agreement and two-factor authentication. See [GitHub's publishing instructions](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/publish-in-github-marketplace).
