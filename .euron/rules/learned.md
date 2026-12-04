<!-- Written by Euron Code after each task. It is rewritten automatically: put your own rules in
     another file in .euron/rules/. -->

# Learned in this project

- Tests: `cd /Users/bipin/Desktop/luck/backend && python3 -m pytest tests/ -x --tb=short -q -W ignore::DeprecationWarning 2>&1 | …` works here (passed 96x, last 2026-12-04). Use it to verify changes.
- Tests: `cd /Users/bipin/Desktop/luck/backend && python3 -m pytest tests/ -x --tb=short -q 2>&1 | head -80` works here (passed 24x, last 2026-11-27). Use it to verify changes.
- Tests: `cd /Users/bipin/Desktop/luck/backend && python3 -m pytest tests/test_settings.py tests/test_auth.py tests/test_health.p…` has failed 2x and never passed; check why before relying on it.
- Lint / type check: `cd /Users/bipin/Desktop/luck/frontend && npx tsc --noEmit --pretty 2>&1 | head -80` works here (passed 2x, last 2026-11-29). Use it to verify changes.
- Lint / type check: `cd /Users/bipin/Desktop/luck/frontend && cat node_modules/.package-lock.json 2>/dev/null | head -5; echo "---"; for pkg…` works here (passed 1x, last 2026-11-23). Use it to verify changes.
- Build: `cd /Users/bipin/Desktop/luck/frontend && npm run build 2>&1 | tail -15` works here (passed 8x, last 2026-12-03). Use it to verify changes.
- Build: `cd /Users/bipin/Desktop/luck/frontend && npm run build 2>&1 | tail -10` works here (passed 7x, last 2026-12-03). Use it to verify changes.

## Security (from .euron/security/assessment.md)
- This code base has had: sql built from a string (SEC020). Use parameterised queries (placeholders + parameters), never f-strings, % or + in SQL. Do not add more; fix the existing ones when you touch those files.
- This code base has had: hard-coded password or secret (SEC004). Move the value to an environment variable or secret manager; never commit real credentials. Do not add more; fix the existing ones when you touch those files.
- This code base has had: weak hash (md5/sha-1) (SEC060). Use SHA-256 for integrity and bcrypt/argon2/scrypt for passwords. Do not add more; fix the existing ones when you touch those files.
