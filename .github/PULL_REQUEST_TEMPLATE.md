## Summary

<!-- Describe what this change does and why. Link any related issue. -->

## Type of change

- [ ] Bug fix
- [ ] New feature or world-generation improvement
- [ ] Performance improvement
- [ ] Documentation or localization
- [ ] Packaging / CI / build

## Checklist

- [ ] Appropriate checks pass: `make check` for code/package changes (`make desktop` if UI/Tauri code changed); content/link checks for documentation only (`docs/build_content_reference.py --check` if content catalog changed).
- [ ] Every commit is signed off (`git commit -s`, Developer Certificate of Origin).
- [ ] No game files, derived rasters, logs, saves, generated worlds, or maintainer local logs (`experiments/INSTALLED.md`) are included. Documentation screenshots follow the redaction policy in `docs/legal.md`.
- [ ] If generated output changes: golden digests and the cycle's pending epoch are updated cleanly (`docs/adr/0003-versioning.md`); frozen epochs are preserved and the release version is not bumped in ordinary PRs.
- [ ] Documentation and `CHANGELOG.md` (*Unreleased*) are updated where needed.
- [ ] Any newly reversed EU5 format is documented in `docs/research/interoperability.md`.
