# Maintaining PyPI Version

These are the steps, to be run by the maintainer, for making a new Python
package release.

1. Rev `__version__` in **sphinx_sitemap/\_\_init\_\_.py**.
2. Update **CHANGELOG.rst**
3. Create a tag and push to GitHub:

       git tag -a vX.Y.Z -m "Release vX.Y.Z"
       git push --tags origin master

Pushing the tag triggers the **release** workflow, which:

- Checks that the tag matches `__version__`
- Builds the sdist and wheel
- Publishes to PyPI using
  [trusted publishing](https://docs.pypi.org/trusted-publishers/) (no API token)
- Signs the distributions with Sigstore and attaches them, with their
  `.sigstore.json` bundles, to a GitHub release
