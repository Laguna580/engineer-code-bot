import unittest
from datetime import datetime, timezone

from codes import all_zones, code_for, day_codes, render_table


class CodesTest(unittest.TestCase):
    # Те же контрольные значения — в тесте сайта tests/int/engineerCodes.int.spec.ts
    def test_formula(self):
        for args, code in [
            ((2026, 1, 1, 0), "#*6112"),
            ((2026, 3, 26, 2), "#*8262"),
            ((2026, 12, 22, 12), "#*172212"),
            ((2026, 12, 31, 23), "#*173111"),
        ]:
            self.assertEqual(code_for(datetime(*args)), code)

    def test_china_is_already_tomorrow(self):
        now = datetime(2026, 12, 31, 18, 30, tzinfo=timezone.utc)
        self.assertEqual(day_codes(now)[2], ("02:00", "#*612"))
        zones = {name: (time, code) for name, time, code in all_zones(now)}
        self.assertEqual(zones["UTC+8"], ("02:30", "#*612"))
        self.assertEqual(zones["UTC−11"], ("07:30", "#*17317"))
        self.assertEqual(len(zones), 24)

    def test_table_is_aligned(self):
        now = datetime(2026, 12, 22, 4, tzinfo=timezone.utc)
        lines = render_table(("Пояс", "Время", "Код"), all_zones(now)).split("\n")
        self.assertEqual(len({len(line) for line in lines}), 1)


if __name__ == "__main__":
    unittest.main()
