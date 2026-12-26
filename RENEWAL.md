# Signed rules renewal

The weekly maintenance path extends the manual publication process described in the README. Regular pushes run validation only. Publication is restricted to the original repository, main branch, existing enable switch and protected environments.

## Weekly checks

Every Monday at 03:17 UTC, [the publication workflow](.github/workflows/publish.yml) checks the last signed manifest on the published branch. It verifies the public key pinned by the client, the immutable release, bundle and notices. It compares an unsigned rebuild with the previous content, including ordering, enablement, retirement, engine range and licence hashes. Differences require a separately reviewed manual release.

When at most ten days remain, including recovery from expiry, the workflow requests approval in the existing rules-publish environment. A healthy release with more time left never requests signing. The scheduled run has no authority to approve itself.

After approval, the workflow rechecks the main revision and the prior signed envelope. It calculates a new 31-day UTC interval from the signing run, advances the sequence by one, and uses the immutable name `renew-<sequence>`. It verifies the signed bytes against the pre-sign preview before the normal append-only commit and Pages deployment. The client trust key and the per-source versions stay unchanged.

## Operations

- To test a check, run the workflow manually on main with mode `check` and leave the release fields empty. This path cannot sign or deploy.
- For reviewed content changes, select `publish` and supply a new version, a strictly higher sequence, and both UTC timestamps. Manual runs always require separate approval. Review any external approval policy before resuming unattended maintenance.
- When the release branch advances but Pages deployment fails, review and retry the failed deployment of the existing artifact. Do not overwrite release paths. Compare the live latest.json and the corresponding immutable files after deployment.
- Monitor scheduled runs and pending deployments. If the schedule is disabled through repository inactivity, review the baseline and re-enable the workflow. A missed deadline does not disable installed rules.
- To stop publication, set the existing `RULES_PUBLISH_ENABLED` switch to false and cancel pending runs. Keep the signing key restricted to the existing protected environment.
