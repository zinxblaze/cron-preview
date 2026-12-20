# cron-preview

Preview the next run times for a five-field cron expression in a named IANA time zone. It is a read-only calculator: it does not install jobs, execute commands, or modify your crontab.

## Install

Requires Python 3.10 or newer. The runtime has no third-party dependencies when the operating system provides an IANA time-zone database. On Windows, install the optional `windows-tzdata` extra if `zoneinfo` cannot find time zones.

```sh
python -m pip install .
# On Windows, when needed: python -m pip install .[windows-tzdata]
cron-preview '30 9 * * MON-FRI' --tz Europe/Paris --count 5
```

Run without installing:

```sh
python -m cron_preview '0 */6 * * *' --tz UTC
```

## Examples

```sh
# Every weekday at 09:30 in Paris
cron-preview '30 9 * * MON-FRI' --tz Europe/Paris

# At 08:00 on the first and fifteenth, plus every Friday
cron-preview '0 8 1,15 * FRI' --tz America/New_York

# Preview from an exact, unambiguous instant
cron-preview '@daily' --tz Asia/Tokyo --after '2026-12-19T17:00:00+01:00'
```

## Supported syntax

The parser supports the traditional five fields, in this order:

1. minute: `0-59`
2. hour: `0-23`
3. day of month: `1-31`
4. month: `1-12` or `JAN`-`DEC`
5. day of week: `0-7` or `SUN`-`SAT` (Sunday is both `0` and `7`)

Each field supports `*`, comma-separated values, inclusive ranges, and positive steps such as `*/15`, `1-10/2`, and `MON-FRI`. The aliases `@yearly`, `@annually`, `@monthly`, `@weekly`, `@daily`, `@midnight`, and `@hourly` are supported. `@reboot`, seconds fields, `L`, `W`, `#`, and implementation-specific extensions are not supported.

When both day-of-month and day-of-week are restricted, this tool uses the traditional cron OR rule: a run occurs when either field matches. This matches the common crontab semantics documented by Debian's cron manual.

## Daylight saving time

The search iterates real instants in UTC and converts each one into the requested time zone. A local wall-clock time that does not exist during a spring-forward transition is skipped. When the clock repeats an hour in autumn, both real instants are shown separately. The output includes both local time and UTC time so repeated wall-clock values are distinguishable.

`--after` must include an explicit UTC offset, for example `2026-12-19T17:00:00+01:00`. This avoids guessing which side of a repeated local time was intended. By default, the tool uses the current instant.

## Options

```text
cron-preview EXPRESSION [--tz IANA_NAME] [--count 1..50]
                       [--after ISO_8601_WITH_OFFSET] [--max-years 1..20]
```

The default search horizon is eight years to accommodate infrequent schedules such as leap-day jobs. A request that cannot find enough occurrences in that horizon returns an error rather than silently presenting too few results.

## Development

```sh
python -m unittest discover -s tests -v
```

Tests cover parsing, day-field semantics, weekday names, aliases, invalid expressions, timezone conversion, and both sides of daylight-saving transitions.

## References

- [Debian cron crontab(5) manual](https://manpages.debian.org/unstable/cron/crontab.5.en.html)
- [Python `zoneinfo` documentation](https://docs.python.org/3/library/zoneinfo.html)

## License

MIT. See [LICENSE](LICENSE).

Sparse schedules skip UTC days when none of the adjacent local dates can match. Numeric fields and steps accept ASCII decimal digits only.
