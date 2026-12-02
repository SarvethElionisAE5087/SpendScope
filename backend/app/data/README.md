# Bundled data

## common_passwords_top_100000.txt

The 100,000 most common passwords from breach data. It is used by
`app/core/security.py` to reject common passwords at registration and password change
(docs/SECURITY.md §2, backlog T-102).

| | |
|---|---|
| Source | SecLists, `Passwords/Common-Credentials/Pwdb_top-100000.txt` |
| Repository | https://github.com/danielmiessler/SecLists |
| Commit | `c4a05c45d5d2120bad53a2e9decdb860b0b516d3` (2026-12-02) |
| SHA-256 | `07f876a616f08fb2cc5c3e0ce04e4a6d1123380580472b0997baebc4e8226977` |
| Size | 828,498 bytes, 100,000 unique lines, UTF-8, LF line endings |
| Licence | MIT, Copyright (c) 2018 Daniel Miessler; full text in `SecLists-LICENSE.txt` |
| Downloaded | 2026-12-02, with the product owner's approval |

The file is stored exactly as downloaded. `.gitattributes` turns off line-ending conversion
for it, and `tests/test_security.py` checks its SHA-256, so an accidental edit fails the
tests. To update it, download the same path at a newer commit, then update the commit,
hash and size in this table and in the test.

Only entries that are at least 10 characters long after Unicode normalisation are loaded
(9,453 lines, which become 9,084 distinct entries once letter case is ignored). Shorter
passwords are already rejected by the length rule. Matching ignores letter case and Unicode
form.
