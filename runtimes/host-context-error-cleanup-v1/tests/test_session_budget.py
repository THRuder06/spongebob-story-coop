"""Offline timing boundaries, not a long-duration or remote gameplay test."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from session_budget import run_seconds, connected_limit

class SessionBudget(unittest.TestCase):
    def test_caps_and_lease_margin(self):
        # Approved R2 contract is bounded explicitly; legacy30m mode is rejected.
        self.assertEqual(run_seconds('host','remote',False,900),900)
        self.assertEqual(run_seconds('client','remote',False,300),300)
        self.assertEqual(run_seconds('client','identity',False,100),100)
        for role,case,seconds in [('baseline','remote',240),('client','identity',240),('host','remote',900)]:
            with self.assertRaises(ValueError):run_seconds(role,case,True,seconds)
        with self.assertRaises(ValueError):run_seconds('host','remote',False,901)
    def test_connected_not_ticket_time(self):
        self.assertFalse(connected_limit(2000,None,True))
        self.assertFalse(connected_limit(1899.99,100,True))
        self.assertTrue(connected_limit(1900,100,True))
        self.assertTrue(connected_limit(2100,100,True))
        self.assertFalse(connected_limit(2100,100,False))
        with self.assertRaises(ValueError):connected_limit(99,100,True)

if __name__=='__main__':unittest.main()
