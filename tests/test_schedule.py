import unittest
from datetime import datetime, timezone

from cron_preview.schedule import CronExpressionError, CronSchedule, next_runs


class CronParseTests(unittest.TestCase):
    def test_lists_ranges_steps_and_names(self):
        schedule = CronSchedule.parse("*/15 9-17 * JAN,MAR MON-FRI")
        self.assertEqual(schedule.minutes, frozenset({0, 15, 30, 45}))
        self.assertEqual(schedule.hours, frozenset(range(9, 18)))
        self.assertEqual(schedule.months, frozenset({1, 3}))
        self.assertEqual(schedule.days_of_week, frozenset({1, 2, 3, 4, 5}))

    def test_sunday_seven_alias(self):
        schedule = CronSchedule.parse("0 0 * * 7")
        self.assertEqual(schedule.days_of_week, frozenset({0}))

    def test_day_of_month_and_week_use_or_when_both_restricted(self):
        schedule = CronSchedule.parse("0 4 1 * FRI")
        first_of_month = datetime(2027, 2, 1, 4, 0)
        friday = datetime(2027, 2, 5, 4, 0)
        ordinary_day = datetime(2027, 2, 2, 4, 0)
        self.assertTrue(schedule.matches(first_of_month))
        self.assertTrue(schedule.matches(friday))
        self.assertFalse(schedule.matches(ordinary_day))

    def test_common_aliases(self):
        self.assertEqual(CronSchedule.parse("@hourly").hours, frozenset(range(24)))
        self.assertEqual(CronSchedule.parse("@daily").minutes, frozenset({0}))

    def test_rejects_bad_fields_and_unsupported_aliases(self):
        for expression in ["* * * *", "60 * * * *", "*/0 * * * *", "5/2 * * * *", "@reboot"]:
            with self.subTest(expression=expression):
                with self.assertRaises(CronExpressionError):
                    CronSchedule.parse(expression)


class CronPreviewTests(unittest.TestCase):
    def test_returns_next_weekday_runs_in_selected_zone(self):
        after = datetime.fromisoformat("2026-12-18T18:00:00+00:00")
        runs = next_runs("0 9 * * MON-FRI", "Europe/Paris", after, 2)
        self.assertEqual(runs[0].isoformat(), "2026-12-21T09:00:00+01:00")
        self.assertEqual(runs[1].isoformat(), "2026-12-22T09:00:00+01:00")

    def test_skips_nonexistent_spring_forward_time(self):
        after = datetime.fromisoformat("2026-03-08T00:00:00-05:00")
        runs = next_runs("30 2 * * *", "America/New_York", after, 1)
        self.assertEqual(runs[0].strftime("%Y-%m-%d %H:%M %z"), "2026-03-09 02:30 -0400")

    def test_shows_both_instants_in_repeated_fall_back_hour(self):
        after = datetime.fromisoformat("2026-11-01T00:00:00-04:00")
        runs = next_runs("30 1 * * *", "America/New_York", after, 2)
        self.assertEqual([run.strftime("%Y-%m-%d %H:%M %z") for run in runs], [
            "2026-11-01 01:30 -0400", "2026-11-01 01:30 -0500",
        ])
        self.assertEqual([run.fold for run in runs], [0, 1])

    def test_leap_day_across_utc_date_line(self):
        after = datetime(2025, 1, 1, tzinfo=timezone.utc)
        runs = next_runs("0 0 29 2 *", "Pacific/Kiritimati", after, 1)
        self.assertEqual(runs[0].isoformat(), "2028-02-29T00:00:00+14:00")

    def test_python_numeric_syntax_is_rejected(self):
        for token in ("+5", "1_0", "*/+2", "*/1_0"):
            with self.assertRaises(CronExpressionError):
                CronSchedule.parse(f"{token} * * * *")

    def test_requires_offset_aware_after_datetime(self):
        with self.assertRaisesRegex(ValueError, "explicit UTC offset"):
            next_runs("0 9 * * *", "UTC", datetime(2026, 1, 1), 1)


if __name__ == "__main__":
    unittest.main()
