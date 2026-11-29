# Unbroker distribution retirement

Hebri no longer supplies the Unbroker optional skill. The previous skill described
its code as MIT and its BADBOOL-derived broker dataset as CC BY-NC-SA 4.0. That
dataset licence does not grant commercial-use permission. Removing this skill is
a distribution decision pending suitable permission or an independently sourced
replacement; it is not a determination that a past use breached the licence.

The retirement removes the entire `optional-skills/security/unbroker/` tree,
including its 22 broker JSON files, downloader, scripts and instructions. Although
some records described their source as `curated` or `field_verified`, those labels
alone did not establish separate commercial rights. The desktop staging walker
also excludes the retired path if an upstream update restores it.

The supplied Skills Hub must not reinstall this skill through an official alias,
live upstream fallback or cached index entry. Existing application-managed copies
must not become discoverable again after an upgrade. Users' personal dossiers,
evidence, ledgers and encryption identities must be preserved; the Unbroker data
directory is not a disposable broker cache.

The existing startup/update skill-sync step archives unchanged, receipt-identified
Unbroker installations under the profile's `skills/.archive/retired/` directory.
It leaves the installation receipt and all personal data intact. Modified copies
are not moved automatically; they require manual review. Supplied copies identified
by receipts or the legacy package fingerprint are excluded from skill discovery
and explicit skill loading. Independently authored skills with the same name are
unaffected.

Stop existing Unbroker processes and scheduled tasks before upgrading, and start
new conversations afterward. Retirement cannot revoke instructions already loaded
into a running conversation or control arbitrary user-created shell commands.

## Scope and possible replacement

This change addresses Unbroker only. It does not change other components' licences
or establish that every dependency in Hebri has been cleared for commercial use.
Required notices for retained code remain in place.

A future replacement may reuse MIT code with its required notices, but must use
broker data with documented rights for the intended distribution and service use.
It must not silently import BADBOOL or reuse an old BADBOOL cache. Alternatively,
obtain written permission from the relevant rights holders covering the intended
commercial distribution, hosted use, modifications and updates. Changing labels,
formats or attribution is not a substitute for the necessary permission.

## Release verification

The pull request does not publish a release or modify existing download links.
Before distributing a corrected release:

- Run the staging regression and Skills Hub/runtime retirement tests.
- Build Windows, macOS and Linux installers from the reviewed commit. Inspect
  their extracted contents, including `resources/hebri-source` and embedded
  catalogues, for the excluded skill and broker dataset.
- Check a fresh installation: Unbroker is not offered by the supplied catalogue;
  official aliases and cached entries cannot reinstall it. Unrelated skills must
  still install and run normally.
- Check an upgrade with previously installed Unbroker copies and a populated
  `brokers-cache/badbool.json`: the supplied runtime must not activate the retired
  skill or refresh the dataset. Preserve and verify user dossiers and evidence.
- Review existing Unbroker-specific scheduled tasks before restarting automated
  work. A previously configured direct shell command is not the Skills Hub loader.
- Direct commercial downloads and update feeds to the corrected release and
  retire affected commercial download links. This does not rewrite old Git
  history or retroactively change already distributed copies.

These checks are release work, not evidence that an unreleased pull request has
already changed users' installations or production.

## References

- [Previous Unbroker licence declaration](https://github.com/Synapsek-Labs/hebri/blob/0a1bb501a9b426e27baff1dccb33ea0870cb5b3b/optional-skills/security/unbroker/README.md#credits-and-license)
- [CC BY-NC-SA 4.0 legal code](https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.en)
