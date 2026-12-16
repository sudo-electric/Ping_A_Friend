# GitHub repository security configuration

Configured October 27, 2026; settings rechecked November 4, 2026 for
`sudo-electric/Ping_A_Friend`. These controls live
in GitHub repository settings; copying the source does not copy those settings.
The repository is intentionally public, confirmed by the user. Its visibility
does not expose a running installation or make private data a repository input.

## Enabled controls

- **Dependabot alerts:** GitHub can identify known vulnerable dependencies.
- **Dependabot security updates:** fixes are proposed as pull requests rather than
  automatically merged. Weekly pip and Docker update checks are also configured
  in `.github/dependabot.yml`.
- **Secret scanning and push protection:** supported secret patterns are scanned,
  and detected secrets can block a push. This is not a complete detector for
  personal names, addresses, arbitrary passwords, or every possible token format.
- **Private vulnerability reporting:** researchers can use the private advisory
  form linked in the root `SECURITY.md`.
- **CodeQL default setup:** GitHub-managed code scanning is configured with the
  default query suite and both remote/local threat models. The initial setup/analyses
  completed successfully October 27. The configured
  schedule is weekly, with GitHub-managed event triggers. Enabled configuration
  alone does not prove any later scan succeeded or has no findings.
- **Default-branch history protection:** an active ruleset blocks force pushes and
  branch deletion. Ordinary commits can still be pushed directly; pull-request
  reviews, status-check gates, signed commits, and automatic merging were not
  imposed.
- **Existing Actions token restrictions retained:** default workflow token access
  is read-only and workflows cannot approve pull requests. Workflows may explicitly
  request additional permissions where needed. No new custom Actions workflow or
  application/provider credentials were uploaded.

## Review and maintenance

Review findings under the repository's **Security** tab. Review update pull
requests before merging; keep `requirements.txt` and `requirements-runtime.txt` in sync,
then run the Python/JavaScript checks. The prior dependency audit is a dated
snapshot, not a replacement for ongoing alerts.

Keep live `config.json`, `data/`, credentials, transfer exports, local environments,
and build outputs out of Git. `.gitignore` prevents ordinary accidental additions;
it does not stop a forced add or erase secrets from earlier commits. If a real
secret is exposed, revoke/rotate it at its issuer and address the Git history.
Do not bypass a scanner alert without determining what it found.

Account MFA, recovery methods, personal token scope, collaborator access, GitHub
billing, and unrelated repositories were not changed. Additional GitHub products,
validity checks, non-provider secret patterns, and stricter branch/Actions policies
are not implied by the enabled controls above.

GitHub documentation:

- [Repository security settings](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-security-and-analysis-settings-for-your-repository)
- [Dependabot security updates](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependabot-security-updates)
- [CodeQL default setup](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/configure-code-scanning/configure-code-scanning)
- [Rulesets API](https://docs.github.com/en/rest/repos/rules)

## Historical initial CodeQL review — October 27, 2026

The first setup run succeeded for Python and JavaScript/TypeScript. Its 27 findings
were reviewed using the analysis traces and the cited source locations:

- 23 `py/path-injection` findings originate in local process environment overrides
  (`PAF_*`, `XDG_DATA_HOME`, `LOCALAPPDATA`) or the operator's `--data-dir` argument.
  Those settings intentionally choose the installation's storage location. No
  dashboard request controls them. They execute with the same OS account's access,
  and the documented threat model does not treat that account/process environment
  as a hostile lower-privilege input. File permissions/symlink checks remain in
  place. These are classified as false positives for the intended local interface.
- Four `js/code-injection` findings are in the test harness, which deliberately
  evaluates fixed repository JavaScript files in Node's VM for regression tests.
  File paths are constants relative to the test directory; no HTTP input or
  uploaded script reaches those calls. The harness is not an untrusted-code sandbox.
  These are classified as false positives, not exclusions for future findings.

The individual alerts retain review comments on GitHub. Scanning and both threat
models remain enabled; no query, source directory, or test directory was excluded.
Dependency and secret-alert counts were zero at that October 27 check. These dated
results do not guarantee that later pushes or newly published advisories will remain clean.

## Security follow-up — November 4, 2026

GitHub reported Dependabot alert 1 for development-only pytest 8.3.5
([GHSA-6w46-j5rx-g56g](https://github.com/advisories/GHSA-6w46-j5rx-g56g)). The pin
was updated to patched 9.0.3; all 106 Python and 15 JavaScript cases passed. A fresh
pip-audit check of runtime/development/build requirements reported no known
vulnerabilities and no skipped dependencies on this platform. GitHub resolves
dependency alerts after it processes the updated manifest; they are not dismissed
manually to hide an affected version. The development dependency is not bundled
in the distributed application.

Repository settings were read back: dependency security updates, secret scanning
and push protection, CodeQL (remote/local threat models), private reporting, and
branch force-push/deletion protections remain enabled. Default Actions tokens stay
read-only and cannot approve pull requests. Open CodeQL/secret alert counts were
zero when checked. These are dated checks, not a guarantee against future issues.

GitHub's pip graph updater initially failed to fetch the custom `requirements.lock`
include. The exact same pinned runtime set is now `requirements-runtime.txt`, a
requirements filename fetched by Dependabot. Development/build includes, native
launchers, Docker, license collection and documentation use the new name. The
rename changes no runtime package versions and leaves installed private data alone.

## December 16 review

Six dependency PRs were inspected. Source review integrates #1–#5 as a compatible
tested set. #2 (pydantic-core alone) must not be merged independently of the matching
Pydantic update. Docker PR#6 proposes Python3.15 and is not adopted without a
dedicated container/interpreter test. No dependency PR was blindly auto-merged.

GitHub alert reads returned zero open secret-scanning and code-scanning findings.
Three open dependency records describe the same OpenTelemetry parser issue, fixed
by1.45.2 in this review branch; these remain open against main until integration.
The new Tests and publication checks workflow runs the full Python suite, browser
logic tests, dependency audit and generic source/history scan with read-only token
permissions and pinned action SHAs. Dependabot also checks GitHub Actions weekly.
No private installation profile is present or required in CI.

Repository settings were re-read December16: public visibility, Dependabot security
updates, secret scanning and push protection remain enabled; the default-branch
history ruleset remains active. Non-provider secret-pattern and validity checks
remain disabled, as previously documented; no broader claim is made.
