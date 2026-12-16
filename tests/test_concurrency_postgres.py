"""Financial concurrency controls, verified on PostgreSQL.

These tests run only when the database is PostgreSQL (set DB_ENGINE=postgres and the DB_* variables in .env).
They are skipped on SQLite, because SQLite does not support row-level locks (SELECT ... FOR UPDATE). The
evidence for the report is the output of this module against PostgreSQL.

They use real threads and committed data (TransactionTestCase), because a normal test transaction would hide the
race from the other connections.
"""
from concurrent.futures import ThreadPoolExecutor
import unittest

from django.db import connection
from django.test import TransactionTestCase

from transactions.services import TransferError, check_ledger, post_transfer
from wallets.models import Wallet

from .helpers import make_users, make_wallet

POSTGRES = connection.vendor == "postgresql"


@unittest.skipUnless(POSTGRES, "PostgreSQL only: set DB_ENGINE=postgres to run the concurrency verification")
class PostgresConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.u = make_users()

    def _send(self, sender_pk, receiver_pk, amount):
        try:
            sender = Wallet.objects.get(pk=sender_pk)
            receiver = Wallet.objects.get(pk=receiver_pk)
            post_transfer(sender, receiver, amount, "concurrent")
            return "ok"
        except TransferError as exc:
            return str(exc)
        finally:
            connection.close()  # this worker thread only; the main thread keeps its connection

    def test_twenty_concurrent_debits_never_overdraw(self):
        # Sender has 100,000 paisa. Twenty concurrent transfers of 10,000 each total 200,000. Exactly ten may
        # succeed. The rest must be refused for insufficient balance. The balance must end at 0, never below.
        sender = make_wallet(self.u["customer"], 100_000)
        receiver = make_wallet(self.u["other"], 0)
        with ThreadPoolExecutor(max_workers=20) as pool:
            results = list(pool.map(lambda _: self._send(sender.pk, receiver.pk, 10_000), range(20)))
        accepted = results.count("ok")
        refused = [r for r in results if r != "ok"]
        self.assertEqual(accepted, 10)
        self.assertEqual(len(refused), 10)
        self.assertTrue(all("Insufficient balance" in r for r in refused), refused)
        sender.refresh_from_db()
        receiver.refresh_from_db()
        self.assertEqual(sender.balance_paisa, 0)
        self.assertEqual(receiver.balance_paisa, 100_000)
        self.assertEqual(check_ledger(), [])

    def test_opposite_direction_transfers_do_not_deadlock_or_lose_money(self):
        # A->B and B->A at the same time take the two row locks in opposite orders. The fixed lock order
        # (lowest primary key first) must stop a deadlock. Totals must still reconcile.
        a = make_wallet(self.u["customer"], 1_000_000)
        b = make_wallet(self.u["other"], 1_000_000)
        jobs = [(a.pk, b.pk, 1_000) if i % 2 == 0 else (b.pk, a.pk, 1_000) for i in range(30)]
        with ThreadPoolExecutor(max_workers=10) as pool:
            results = list(pool.map(lambda j: self._send(*j), jobs))
        self.assertEqual(results.count("ok"), 30, results)
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertEqual(a.balance_paisa + b.balance_paisa, 2_000_000)
        self.assertEqual(check_ledger(), [])

    def test_lost_update_is_not_possible_with_stale_objects(self):
        # Two Python objects read the same balance before either writes. The locked re-read inside the
        # transaction must still apply both debits.
        sender = make_wallet(self.u["customer"], 100_000)
        receiver = make_wallet(self.u["other"], 0)
        stale_a = Wallet.objects.get(pk=sender.pk)
        stale_b = Wallet.objects.get(pk=sender.pk)
        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(post_transfer, stale_a, receiver, 10_000, "a")
            f2 = pool.submit(post_transfer, stale_b, receiver, 10_000, "b")
            f1.result()
            f2.result()
        sender.refresh_from_db()
        self.assertEqual(sender.balance_paisa, 80_000)
        self.assertEqual(check_ledger(), [])
