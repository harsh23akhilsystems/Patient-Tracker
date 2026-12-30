---
name: run-checks
description: Run all tests and code checks for this project safely. Use after any code change or when asked to test.
---

# Run the checks

```bash
./scripts/test.sh --fast   # backend rules, API and frontend: about 30 seconds
./scripts/test.sh          # the same, then every browser journey in Chrome: about 2 minutes
```

The script starts its own temporary MongoDB and removes it. Never point tests at port 27018: that is
the live data, and heavy test runs have crashed it before.

- Read the summary lines for all parts. "ALL CHECKS PASSED" appears only if every part passed.
- Many timeouts on simple steps mean the computer is overloaded. Check `uptime` and `free -h`, then run again.
- Not covered: a real phone, a real WhatsApp message, the real Cloudflare address.
