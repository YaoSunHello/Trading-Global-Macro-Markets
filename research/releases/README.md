# Versioned research releases

This is the central home for future finalized research:

```text
research/releases/<study-id>/<release-version>/
    manifest.yaml
    methodology.md
    report.pdf (or the explicitly reviewed report format)
    charts/
    validation/
    models/ (only when fitted artifacts are used)
```

**No existing study has been retroactively approved under this workflow.**
The discovery index is [../studies.yaml](../studies.yaml); its historical
findings and reviews remain at their original paths. Existing sealed runs and
reviewed label/report baselines are not the same thing as new-policy research
approval or live-trading approval.

Start with [the release manifest](../templates/release_manifest.yaml).
Candidates must remain `status: candidate` until the human review and all
[promotion criteria](../../docs/REUSE_FIRST_RESEARCH.md#promotion-to-approved-research)
are satisfied. A passing run cannot promote itself. Register the new version
in the study index only after review.

Each release must retain the question/references/method, recoverable code and
dependency versions, exact data/component identities, reproduction command,
styled final report/charts, validation/robustness/limitations, and review date
and applicability conditions. Store required evidence here or reference a
durable protected immutable archive by path and hash; never depend on a
disposable exploratory directory.

After publication, do not edit a released version or its artifact manifest.
Publish a new version for revised evidence/conclusions; record which earlier
release it supersedes and why. Hash inventories detect accidental edits;
human/Git review enforces this policy. No automated approval service or
write-once storage system is implemented.
