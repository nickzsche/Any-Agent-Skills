---
name: robots-txt-access-check
description: Use when you must tell whether a crawler (Googlebot, GPTBot, any bot) may fetch a URL under a robots.txt, when a page is blocked or crawled against expectation, or before a robots.txt change ships.
---

# Robots.txt Access Check

Decides ALLOW or BLOCK for each crawler and URL by RFC 9309, names the line that decided it, and
reports lines that do not do what they seem to. Reading the file from top to bottom gives wrong
answers, and so does Python's `urllib.robotparser` (tested on 3.12):

- **The longest matching rule wins, not the first one.** `allow` wins a tie.
- **A crawler with its own group ignores the `*` group completely.** Adding a `Googlebot` group with
  one rule opens everything that `*` had blocked.
- **A blank line does not end a group, only a rule does.** `User-agent: GPTBot` + `Crawl-delay: 10` + blank +
  `User-agent: CCBot` + `Disallow: /` blocks GPTBot too.
- **`$` anchors the whole URL including the query.** `/*.pdf$` does not block `/a.pdf?v=2`.
- **`Disallow: private/` matches nothing,** since every path starts with `/`.

## When to use

- "Why is this page not crawled?" or "why does this bot still fetch it?"
- Review of a robots.txt change, or of rules for AI crawlers.
- Your own scraper has to respect a site's robots.txt.

Not for: keeping content private (robots.txt is public and voluntary; use authentication), removing
a page from search results (use `noindex` in the page), or finding out which bots really came
(`http-log-attack-triage` reads access logs).

## Inputs

- The robots.txt **as served**, one per scheme, host and port. `https://www.` and `https://` can
  differ.
- `--agent TOKEN`, repeatable: the product token from the crawler's documentation (`Googlebot`), not
  the full `User-Agent` header. Crawlers that fall back to another group take a list:
  `--agent Googlebot-News,Googlebot`. The default is `*`.
- `--url` (repeatable) or `--urls FILE`, one URL or path per line. `--json` for machine output.

## Steps

1. Fetch the file and look at the status first, because it can overrule the content:

   ```bash
   curl -sSL -o robots.txt -w '%{http_code} %{content_type} %{url_effective}\n' https://HOST/robots.txt
   ```

   | Status | Meaning for the crawler (RFC 9309, 2.3.1) |
   |---|---|
   | 200 | use the rules |
   | 400-499 | no rules, everything may be fetched, also for 401 and 403 |
   | 500-599 or timeout | **everything is blocked** until it answers again |

2. Check the URLs that matter: one that must be open, one that must be blocked, and one with a query
   string from each section.

   ```bash
   python3 scripts/robots_check.py --agent Googlebot --agent GPTBot --urls urls.txt robots.txt
   ```

3. Fix `high` findings:

   | Rule | Fix |
   |---|---|
   | `merged-group` | Put a rule in the first group (`Disallow:` with no value allows everything) |
   | `no-slash` | Start the path with `/`, or with `*` |
   | `outside-group` | Move the rule below a `User-agent` line |
   | `misspelled`, `no-colon` | Correct the line; crawlers differ in what they forgive |
   | `unsupported` (noindex) | Send `X-Robots-Tag: noindex` and allow crawling, or the tag is never seen |
   | `not-robots`, `not-utf8`, `too-large` | Serve a UTF-8 text file under 500 KiB |

4. For each `star-not-inherited`, ask if it is intended. If not, copy the missing `Disallow` **and**
   `Allow` lines from `*` into that group.
5. After a change, run the same command on the old and the new file and compare the output with `diff`.

## Expected output

One line per crawler and URL with the deciding group and line, then the findings as
`FILE:LINE [severity] rule: message`. Exit code 1 if there is a high finding, 0 if not, 2 if a file
cannot be read. A BLOCK is an answer, not an error, and does not change the exit code.

## Worked example

`examples/robots.txt` belongs to a shop that wants `/account/` blocked for everyone and only CCBot
blocked completely:

```bash
$ python3 scripts/robots_check.py --agent OtherBot --agent Googlebot --agent GPTBot --urls examples/urls.txt examples/robots.txt
BLOCK  OtherBot  https://shop.example/account/orders  (group *, line 3: disallow: /account/)
ALLOW  OtherBot  https://shop.example/shop/public/tea  (group *, line 5: allow: /shop/public/)
ALLOW  OtherBot  https://shop.example/files/price.pdf?v=2  (group *, no rule matches)
ALLOW  Googlebot  https://shop.example/account/orders  (group googlebot, no rule matches)
ALLOW  Googlebot  https://shop.example/shop/public/tea  (group googlebot, no rule matches)
ALLOW  Googlebot  https://shop.example/files/price.pdf?v=2  (group googlebot, no rule matches)
BLOCK  GPTBot  https://shop.example/account/orders  (group gptbot, line 15: disallow: /)
BLOCK  GPTBot  https://shop.example/shop/public/tea  (group gptbot, line 15: disallow: /)
BLOCK  GPTBot  https://shop.example/files/price.pdf?v=2  (group gptbot, line 15: disallow: /)
examples/robots.txt:8 [medium] star-not-inherited: googlebot obeys only its own group; not blocked for it: /*.pdf$, /account/, /shop/
examples/robots.txt:12 [low] unsupported: crawl-delay is not in RFC 9309 and Google ignores it
examples/robots.txt:14 [high] merged-group: only 'crawl-delay' separates this from user-agent 'gptbot' (line 11); there is no rule in between, so both share the rules below
examples/robots.txt:17 [medium] star-not-inherited: bingbot obeys only its own group; not blocked for it: /*.pdf$, /account/, /shop/
examples/robots.txt:18 [high] no-slash: disallow 'private/' never matches: every path starts with /
examples/robots.txt:19 [high] unsupported: noindex has no effect in robots.txt; send a robots meta tag or X-Robots-Tag, and let the page be crawled
9 decisions, 6 findings, 3 high
$ echo $?
1
```

How to read it:

- **OtherBot** may fetch `/shop/public/tea`: `Allow` on line 5 is longer than `Disallow: /shop/` on
  line 4. The PDF with `?v=2` is open, so line 6 needs to be `/*.pdf` to cover it.
- **Googlebot** may fetch `/account/orders`. Its group on line 8 replaces the `*` group.
- **GPTBot** is blocked everywhere by accident, because its group has no rule and merges with CCBot's.
- **Bingbot** has no working rule at all.

Python's own parser on the same file gets two of these wrong:

```bash
$ python3 -c "from urllib.robotparser import RobotFileParser as R; r=R(); r.parse(open('examples/robots.txt').read().splitlines()); print('OtherBot tea', r.can_fetch('OtherBot','/shop/public/tea')); print('GPTBot tea', r.can_fetch('GPTBot','/shop/public/tea'))"
OtherBot tea False
GPTBot tea True
```

It answers `False` for the tea page (first match) and `True` for GPTBot (blank line ends the group).

## Failure cases

- **The tool says BLOCK, but the page is in the search results.** Blocking stops the fetch, not the
  listing: a linked URL can be indexed without its content. Allow it and serve `noindex`.
- **The tool says ALLOW, but the crawler does not come.** Check the status of robots.txt over the last
  days in the access log. A 5xx blocks everything, and crawlers cache the file for up to 24 hours.
- **The bot ignores a BLOCK.** The rules are voluntary. Verify the bot by reverse DNS, since anybody
  can send its name, then block it in the server or firewall.
- **Google decides differently.** Known differences: Google also accepts a missing colon and some
  misspellings, treats a rule ending in `/index.html` as covering `/`, does not decode `%62` to `b`,
  and its library expects URLs that are already percent-encoded. Use Search Console's
  robots.txt report for the final word on Googlebot.
- **You passed a full header as `--agent`.** `Mozilla/5.0 (compatible; GPTBot/1.2)` matches no group and
  falls back to `*`. Pass `GPTBot`.

## Verify

```bash
$ python3 scripts/robots_check.py --self-test
self-test ok
```

The self-test uses the examples printed in RFC 9309 (sections 2.2 and 5) and in Google's robots.txt
documentation. The engine was also compared with 140 checks from `robots_test.cc` in
`google/robotstxt`: 135 agree, and the other 5 are the differences listed above. After a fix, the
audit must report `0 high`, and the file fetched again from the live host must be identical to the
one you checked (`cmp`).
