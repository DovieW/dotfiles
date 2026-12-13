import datetime as dt
from pathlib import Path
import runpy
import sqlite3
import unittest
from unittest import mock

TRAFFIC = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/dot-traffic'))


class TrafficTests(unittest.TestCase):
    def test_trace_records_basenames_and_preserves_direction(self):
        parse = TRAFFIC['parse_app']
        self.assertEqual(parse('/opt/chrome/chrome/42/1000\t1.25e+03\t320'),
                         (('chrome', '42', '1000'), (320, 1250)))
        self.assertEqual(parse('unknown TCP/0/0\t100\t200'),
                         (('tcp', '0', 'unknown TCP/0/0'), (200, 100)))
        self.assertEqual(parse('unknown UDP/0/0\t100\t200'),
                         (('udp', '0', 'unknown UDP/0/0'), (200, 100)))
        self.assertEqual(parse('bad\x1bname/2/0\t10\t10')[0][:2], ('other', '0'))
        self.assertEqual(parse('203.0.113.10:443/0/0\t10\t10')[0][:2], ('other', '0'))
        for line in ('Unknown connection: more detail', 'random/2/0\tinf\t100'):
            self.assertIsNone(parse(line))

    def test_cumulative_reports_do_not_recount_idle_or_restarted_processes(self):
        deltas = TRAFFIC['app_deltas']
        chrome, tab = ('chrome', '43', '1000'), ('chrome', '45', '1000')
        self.assertEqual(deltas({chrome: (100, 300)}, {chrome: (100, 300)}), ({}, {}))
        self.assertEqual(deltas({chrome: (100, 300)}, {chrome: (150, 20), tab: (5, 10)}),
                         ({'chrome': [55, 10]}, {}))

    def test_shutdown_preserves_unidentified_bytes_in_the_final_trace_frame(self):
        monitor = TRAFFIC['AppMonitor'].__new__(TRAFFIC['AppMonitor'])
        monitor.record = mock.Mock()
        monitor.interface, monitor.network = 'wlan0', 'phone-id'
        monitor.source, monitor.fd = None, 5
        monitor.process = mock.Mock()
        monitor.process.poll.return_value = 0
        monitor.frame, monitor.buffer, monitor.previous = None, b'', {}
        meter = (
            b'Refreshing:\nunknown TCP/0/0\t100\t250\n'
            b'Refreshing:\nunknown TCP/0/0\t125\t290\nunknown UDP/0/0\t50\t30\n'
        )
        with mock.patch('os.read', side_effect=(meter, b'')), mock.patch('time.time', side_effect=(10, 15)):
            monitor.stop(flush=True)
        self.assertEqual(monitor.record.call_args_list, [
            mock.call('wlan0', 'phone-id', 10, {}, {'tcp': [250, 100]}),
            mock.call('wlan0', 'phone-id', 15, {}, {'tcp': [40, 25], 'udp': [30, 50]}),
        ])

    def test_switches_resets_and_tunnel_interfaces_do_not_inflate_hotspot(self):
        recorder = TRAFFIC['Recorder']
        green = ('/active/1', ('green-id', 'green'))
        phone = ('/active/2', ('phone-id', 'phone'))
        worker = mock.Mock()
        worker.return_value.expired.return_value = False
        links = [{'wlan0': (2, rx, tx)} for rx, tx in ((100, 10), (500, 30), (550, 40), (800, 60))]
        links.append({'wlan0': (3, 5, 15)})
        networks = [{'wlan0': value} for value in (green, green, phone, phone, phone)]
        start = dt.datetime(2026, 12, 7, 9, tzinfo=dt.timezone.utc).timestamp()
        with sqlite3.connect(':memory:') as db:
            db.executescript(TRAFFIC['SCHEMA'])
            monitor = recorder(db, mock.Mock(side_effect=networks), worker)
            with mock.patch.dict(recorder.sample.__globals__, {'read_links': mock.Mock(side_effect=links)}), \
                    mock.patch('time.time', side_effect=[start + 10 * i for i in range(5)]), \
                    mock.patch('time.monotonic', side_effect=range(0, 50, 10)):
                for _ in links:
                    monitor.sample()
            monitor.record_apps('wlan0', 'green-id', start + 10, {'remmina': (350, 22)})
            counters = list(db.execute(
                "SELECT network, rx, tx, resets FROM link ORDER BY network"))
            self.assertEqual(counters, [("", 50, 10, 1), ("green-id", 400, 20, 0), ("phone-id", 250, 20, 0)])
            self.assertEqual(list(db.execute("SELECT network, rx, tx FROM app")), [("green-id", 350, 22)])
        self.assertEqual(worker.call_count, 3)
        self.assertEqual(worker.return_value.stop.call_args_list,
                         [mock.call(flush=False), mock.call(flush=False)])


if __name__ == '__main__':
    unittest.main()
