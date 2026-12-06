# CatchDev launch and company playbook

Follow these steps **in this order**, one at a time. Do not pay for a company, cloud platform, trademark, or enterprise feature just because it appears later here. Each stage has evidence to collect before moving on.

> **Company reality:** publishing CatchDev does not create a legal company. Release open-source software and learn from users first. Registration becomes relevant when you choose a jurisdiction, understand founder/tax obligations, and have a genuine commercial reason. If you are under the age of legal majority where you live, involve a parent/guardian and a qualified local professional before signing contracts, opening business accounts, accepting investment, or incorporating.

## 0. Before step 1: accounts, tools, and safety

You need:

- A GitHub account with access to `soham131345/catchdev`.
- Git, Python 3.9–3.13, and a terminal. Node.js 22 is needed only for the website.
- A PyPI account only at step 4; configure two-factor authentication first.
- A code editor and a private place for notes about prospects and expenses.

On Windows, use **WSL2 with Ubuntu**; CatchDev v0.3 supports Linux and macOS. These commands assume a bash-compatible terminal. Replace `python` with `python3` if necessary.

```bash
git --version
python --version
node --version       # website only
npm --version        # website only
mkdir -p ~/projects
cd ~/projects
git clone https://github.com/soham131345/catchdev.git
cd catchdev
git status
git branch --show-current
```

If the completed files from the supplied source archive are not yet on GitHub, extract the archive, open a terminal in its `CatchDev` directory, and connect it to the empty GitHub repository:

```bash
git init
git branch -M main
git remote add origin https://github.com/soham131345/catchdev.git
git status
```

If `origin` already exists, inspect it with `git remote -v` rather than adding another. **Do not paste access tokens into files or shell commands.** Use GitHub's browser/device login or credential manager. Do not commit `.env`, credentials, private prospect data, raw customer logs, or evidence containing sensitive paths/messages. Review `git status` and `git diff --cached` before every commit.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
catch --version
```

Expected: the version prints without a traceback. `.venv` must remain untracked.

## 1. Push the completed repository

Run the local checks before publishing:

```bash
python -m pytest --cov=catchdev --cov-report=term
python -m pip check
rm -rf dist
python -m build
python -m twine check dist/*
```

Expected: all tests pass, coverage meets the 75% branch-aware gate, dependencies are consistent, and both distributions pass Twine. Coverage is a test-suite measurement, not proof of correctness or security.

Run the no-network differential demo. Its intentional regressions must return exit `1`:

```bash
python demo/differential_demo.py
status=$?
echo "demo exit: $status"
test "$status" -eq 1
```

Inspect what will be committed:

```bash
git status
git diff
find . -maxdepth 3 -type f \( -name '.env' -o -name '*.pem' -o -name '*.key' \) -print
```

Stop if tests fail, private files appear, evidence contains secrets, or temporary folders are about to be committed. Fix the cause; never rewrite observations or weaken policy merely to get green.

```bash
git add .
git diff --cached --stat
git diff --cached
git commit -m "Complete CatchDev v0.3 differential verification"
git push -u origin main
```

If GitHub rejects the push because remote history exists, **do not force-push**. Run `git pull --rebase origin main`, resolve conflicts, rerun checks, and push. Keep the archive as a backup until the remote is verified.

Checkpoint: in a private browser window, the GitHub repository has the README, GIF, docs, Action, examples, website, and workflows, publicly only if you intended that.

## 2. Make GitHub CI pass

Open **GitHub → repository → Actions**. Enable Actions if asked. The push should start `CI`; if not, make a documentation commit or open a pull request.

The matrix tests Python 3.9, 3.12, and 3.13 on Linux and macOS, then builds and checks distributions. Read the first failing job, download its log, and reproduce its command locally.

```bash
git checkout -b fix/ci-description
# Make the smallest justified change.
python -m pytest --cov=catchdev --cov-report=term
git add -p
git commit -m "Fix CI: describe the actual cause"
git push -u origin fix/ci-description
```

Open a pull request, wait for every job, and merge through GitHub. Do not merge failing checks because “it works locally.” Do not disable the coverage gate or delete a test to hide a defect.

Checkpoint: latest `main` has green CI and the package artifact downloads from the successful package job.

## 3. Test on one real external project

Choose a small project you are authorized to test, with Git history and at least one reproducible check. Start locally, not in production CI.

```bash
cd ~/projects
git clone <AUTHORIZED_PROJECT_URL> catchdev-field-test
cd catchdev-field-test
git fetch origin
python -m venv .venv
source .venv/bin/activate
python -m pip install <PATH_TO_YOUR_CATCHDEV_CHECKOUT>
catch init
```

Edit `.catchdev.toml` to use the project's real checks, then:

```bash
git rev-parse --verify origin/main
catch list-checks
catch verify --base origin/main --redact-logs
status=$?
echo "CatchDev exit: $status"
```

Interpret `0` as policy-allowed observations, `1` as policy failure, `2` as infrastructure/configuration error, `3` as insufficient evidence, and `4` as a missing bound exception. `0` is not a guarantee of bug-free code.

On a disposable branch, introduce one harmless intentional test failure and confirm `NEW`; revert afterward. Test an inherited failure if available. Record elapsed time, setup friction, confusing wording, unknown results, and the maintainer's expectations.

Stop if base/current environments are incomparable, services cannot be reproduced, commands mutate shared systems, or logs expose secrets. Review artifacts before sharing.

Checkpoint: another maintainer can reproduce the run and correctly explain `NEW`, `PRE_EXISTING`, and `UNKNOWN` without your help.

## 4. Publish v0.3.0 and PyPI

Only release after steps 1–3 are green:

```bash
cd ~/projects/catchdev
git checkout main
git pull --ff-only origin main
grep -n 'version = ' pyproject.toml
cat CHANGELOG.md
python -m pytest --cov=catchdev --cov-report=term
rm -rf dist
python -m build
python -m twine check dist/*
git tag -a v0.3.0 -m "CatchDev v0.3.0"
git push origin v0.3.0
```

On GitHub choose **Releases → Draft a new release**, select `v0.3.0`, title it `CatchDev v0.3.0`, and paste the curated changelog. Explain limits and supported platforms. Never attach private logs.

For PyPI, prefer **Trusted Publishing/OIDC** from an explicit GitHub release workflow over a long-lived token. Configure the exact repository, workflow filename, and environment in PyPI. The release workflow should build tagged artifacts and use `pypa/gh-action-pypi-publish` with only required `id-token: write` permission. Never republish different files as `0.3.0`; PyPI filenames are immutable.

Test a fresh installation:

```bash
python -m venv /tmp/catchdev-release-check
source /tmp/catchdev-release-check/bin/activate
python -m pip install --upgrade pip
python -m pip install catchdev==0.3.0
catch --version
python -m pip check
cd ~/projects/catchdev
python demo/differential_demo.py
test "$?" -eq 1
```

Checkpoint: GitHub and PyPI show `0.3.0`, fresh installation works, and docs match. For a serious defect, yank with a clear reason, publish a fixed patch, and disclose impact; never silently replace artifacts.

## 5. Present the new demo and polish GitHub

The repository includes `demo/demo.gif`, its generator, the no-network demo, and the product README. Confirm the GIF renders and shows v0.2, not only legacy affected-test selection.

Checklist:

- First sentence explains base/current differential verification plainly.
- GIF is legible without full-screen viewing.
- Installation, starter configuration, outcomes, and exits are easy to find.
- README links the complete guide, Action guide, examples, security policy, and this playbook.
- Suggested repository description: `Differential verification for every check: separate new regressions from inherited failures.`
- Add relevant topics: `developer-tools`, `testing`, `regression-testing`, `ci-cd`, `sarif`, `pytest`.
- Add a social-preview image only if you have rights to it.
- Pin the repository and link its release and website.

Ask two people to watch without narration. If they cannot explain the problem CatchDev solves, improve the explanation instead of adding effects.

Checkpoint: a new visitor can run the local demo without asking you for missing files.

## 6. Deploy the GitHub Pages website

`website/` uses React, Three.js, original local Lottie animations, and the GIF. `.github/workflows/pages.yml` deploys it. No server, database, paid host, or custom domain is required.

```bash
cd ~/projects/catchdev/website
npm ci
npm audit --audit-level=high
npm run build
npm run preview
```

Open Vite's local URL. Test desktop/mobile, navigation, outcome buttons, FAQ, copy buttons, GIF, both Lottie sections, and browser console. Stop for build failures, broken links, or high-severity audit findings; do not bypass the audit.

Enable Pages:

1. Push website and workflow changes to `main` if needed.
2. Open **Settings → Pages**.
3. Under **Build and deployment → Source**, choose **GitHub Actions**, not “Deploy from a branch.”
4. Open **Actions → Deploy product website to GitHub Pages** and wait for build and deploy. If needed, use **Run workflow**.
5. Open the job's deployment URL, normally `https://soham131345.github.io/catchdev/`.
6. Hard-refresh and test in a private window. Relative Vite assets are intentional for project Pages.

If it says Pages is not enabled, repeat the source setting. If assets 404, confirm `website/vite.config.ts` has `base: './'` and `public/.nojekyll` exists. Do not call it live before this public check succeeds.

A custom domain is optional and later. Use only one you control, configure GitHub's documented DNS records, and enforce HTTPS after certificate issuance.

Checkpoint: public URL loads without console errors, interactions work, and GitHub README points to it.

## 7. Personally onboard five developers or teams

Find five people with real repositories, not five anonymous signups. Good sources are maintainers you know, local developer groups, open-source projects that accept contributions, and small teams with visible CI friction. Ask permission; do not scrape personal details or spam.

Use the same 45-minute onboarding:

1. **Before (5 min):** language, checks, CI, base branch, and worst regression problem.
2. **Install (5 min):** use a disposable/local environment.
3. **Configure (10 min):** translate one existing check into a manifest.
4. **Run (10 min):** verify a real PR and inspect evidence together.
5. **Explain (10 min):** let them interpret outcomes and exits without prompting.
6. **After (5 min):** ask what nearly stopped them and whether they would use it next PR.

Keep a private, consent-based log of date, project type, setup time, result, exact confusion, and return usage. Do not collect secrets or proprietary code. Offer a setup guide instead of taking credentials.

Checkpoint: five onboardings, at least one successful second run without you, and a ranked list of repeated friction. Five conversations are learning evidence, not market proof.

## 8. Fix repeated setup and comprehension problems

Group notes by frequency and severity. Fix only what you can reproduce or multiple users independently describe. Likely fixes are a clearer starter manifest, missing-base error, shorter documentation, or tested example—not a huge new subsystem.

```bash
git checkout main
git pull --ff-only origin main
git checkout -b fix/user-onboarding-description
# Add a regression test or documentation check first where practical.
python -m pytest --cov=catchdev --cov-report=term
git add -p
git commit -m "Clarify onboarding: specific observed problem"
git push -u origin fix/user-onboarding-description
```

Open a PR, wait for CI, and ask the affected user to test the branch. Measure whether setup time and repeated questions fall. Release stable fixes as patches.

Never “fix” an accurate `UNKNOWN`, `INFRA`, or `FAIL` by relabeling it. Do not silently change semantics for one user; version contracts and migration notes when needed.

Checkpoint: top three repeated blockers have fixes verified by their reporters.

## 9. Launch publicly

Launch after product, demo, website, and onboarding are stable. Tell one clear story: regression problem, base/current comparison, real result, limitations, and the 60-second demo.

1. Publish a short article showing real before/after verification.
2. Post GitHub and website to communities whose self-promotion rules permit it.
3. Ask the five users for honest feedback, not scripted praise.
4. Submit to relevant developer-tool newsletters/directories where appropriate.
5. Answer with evidence and acknowledge unsupported cases.
6. Track successful installs, repeat usage, issues, and qualitative replies—not impressions alone.

Triage launch issues: reproduce, thank reporters, state unknowns, and avoid dates you cannot meet. Never fabricate testimonials, benchmarks, customer logos, download counts, or security claims.

Checkpoint: strangers can install and evaluate without a walkthrough, and you can handle issues without breaking users.

## 10. Sell integration and support first

Services create revenue before a SaaS control plane. You sell expertise, not a pretense that the runner is hosted software.

Three offers:

- **Fixed-scope setup:** one repository, an agreed number of checks, local/CI configuration, documentation, and handover.
- **Verification audit:** inspect flaky/inherited failures and produce a prioritized report; never guarantee zero defects.
- **Monthly support:** agreed response window, maintenance, and capped hours. A response window is not 24/7 resolution.

Before quoting, define scope, exclusions, deliverables, timeline, price/currency, expenses, payment schedule, IP, confidentiality, liability, and termination. Use an agreement appropriate to your jurisdiction. Never accept production credentials by chat; use the customer's approved least-privilege process.

Start with a paid pilot only after the prospect confirms problem and budget. Invoice through lawful local means, keep records, and account for taxes. An unpaid design conversation is not revenue.

Checkpoint: one customer pays for a scoped outcome and would give a truthful reference. Until then, minimize costs and continue discovery.

## 11. Collect recurring team requirements

After teams use CatchDev, hold structured interviews. Ask them to show their workflow, not “Would you buy my idea?”

Record:

- How many repositories and developers need visibility?
- What evidence must be retained, for how long, and under which residency/access rules?
- Who needs dashboards, PR comparisons, alerts, audit exports, or exception approvals?
- Which identity provider, CI system, and procurement process are involved?
- What does the current problem cost, and who owns budget?
- Will they sign a paid pilot or letter of intent with concrete scope?

Separate repeated needs from one-off wishes. Do not keep identifiable interview data longer than necessary; get consent before quoting.

Checkpoint: multiple independent teams request compatible shared-history/collaboration capability and at least one commits budget. Otherwise stay with the open-source tool and services.

## 12. Build shared history and team functionality only after demand

CatchDev v0.3 does **not** include a hosted team platform. Do not advertise one until it exists and is tested.

Once step 11 shows real demand, write a narrow PRD for the smallest paid workflow—for example, authenticated organization workspaces, uploaded evidence, run history, and role-aware project access. Keep the local runner useful without the paid service.

Design before implementation:

- Data model and tenant isolation.
- Authentication and authorization.
- Encryption in transit/at rest, retention, deletion, export, and backups.
- Artifact/log redaction and safe handling of uploaded content.
- Audit events, rate limits, abuse controls, and incident response.
- Unit, integration, authorization, migration, restore, and load tests.
- Pricing meter, limits, cancellation, and transparent data handling.

Start with a private design-partner pilot and synthetic data until real data is approved. A local file of rows is not multi-tenant SaaS; enforce tenancy server-side. Never claim SOC 2, ISO 27001, GDPR compliance, or enterprise security merely because features exist.

Checkpoint: paying pilots repeatedly use the workflow, tests prove tenant separation, and retention/deletion matches contracts.

## 13. Approach enterprise design partners

Approach enterprises after showing real usage and a reliable core. Target teams whose requirements match your capabilities. A design partner is not automatically a customer or endorsement.

Bring:

- Two-page security/architecture overview and explicit support matrix.
- Demo using non-sensitive data.
- Current controls and current gaps.
- Scoped pilot with success criteria, duration, responsibilities, and price.
- Truthful data-processing, subprocessor, hosting, retention, support, and incident-contact details.

Ask procurement what is mandatory: SSO/SAML, SCIM, RBAC, audit logs, DPA, penetration test, insurance, residency, accessibility, or vendor assessments. Record each requirement and who pays. Do not build an enterprise suite on vague interest.

Checkpoint: a named partner agrees in writing to a scoped pilot, supplies required controls, and has a buyer and success criterion.

## 14. Build SSO, RBAC, and compliance only when genuinely required

These create ongoing security obligations and are not in CatchDev v0.3. Implement only for contracted demand:

1. **Organization/project RBAC:** server-enforced roles, deny-by-default, cross-tenant tests.
2. **Enterprise SSO:** standards-based SAML/OIDC through reviewed libraries/provider; account linking, domain verification, logout, recovery.
3. **Auditability:** protected operational audit design, synchronized time, restricted access, retention, export.
4. **Governance:** SCIM if required, exception approvals, retention, DPA/subprocessors, incident response, deletion.
5. **Independent assurance:** threat modeling, dependency/container scanning, external penetration testing, and remediation before claims.

SSO is not authorization, a digest is not a signature, and an audit table is not compliance certification. Hire specialists where needed. Publish only demonstrable controls.

Checkpoint: partner acceptance tests pass, findings are fixed, documents match behavior, and someone operates the service.

## 15. Decide whether and when to establish the company

You can complete steps 1–10 without incorporation. Revisit when you have paying customers, co-founders, employees, liability concerns, investment discussions, or a customer requiring a registered vendor.

1. **Check brand/name.** Search official registers, domains, and trademark databases. Availability is not legal clearance.
2. **Choose jurisdiction/structure with advice.** Compare founder residence, customers, tax residence, liability, reporting, cost, and banking—not internet fashion.
3. **Write founder terms before money.** Ownership, contributions, vesting if applicable, decisions, IP assignment, departure, deadlock, disputes.
4. **Use official registration channels.** Confirm director/shareholder eligibility, address, beneficial-owner filings, licenses, and age restrictions. Minors need local guidance; never misstate age or authority.
5. **Separate money and records.** Appropriate business account, bookkeeping, invoices, receipts, tax registrations, and filing reminders. Never mix spending.
6. **Prepare commercial documents.** Service agreements, contractor/IP terms, privacy notice, paid-service terms, DPA where needed, and security contact. Local counsel should review consequential contracts.
7. **Protect basics.** MFA, least privilege, encrypted backups, access inventory, disclosure process, offboarding. Assess insurance if customers require it.
8. **Revisit trademarks when justified.** A domain, GitHub name, or registration does not itself grant trademark rights.

Registration is not validation and does not make an unfinished product enterprise-ready. Keep monthly records of revenue, expenses, taxes, runway, commitments, and security obligations.

## Your immediate next action

Start at **step 1**, not step 15. Open the completed source, run tests, commit, and push. Then check Actions. After each checkpoint, record evidence and advance. The path is: **working release → real use → repeated demand → paid services → paid team product → enterprise controls**. Company formation is a separate legal/business decision, not a reward automatically unlocked by publishing code.
