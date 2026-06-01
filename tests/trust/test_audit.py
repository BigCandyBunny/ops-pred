"""Append-only, hash-chained audit trail — tamper-evident traceability.

Every agentic decision/action is appended as an entry whose hash chains to the
previous one (genesis → e0 → e1 → …). Any mutation, reorder, or deletion breaks
the chain, so `verify_chain` can pin-point the first compromised entry. This is
the EU-AI-Act traceability evidence the rest of the trust layer writes into.
"""
from dataclasses import replace

from ops_pred.trust.audit import (
    AuditEntry,
    AuditTrail,
    GENESIS_HASH,
    VerifyResult,
    verify_chain,
)

TS = "2026-06-01T12:00:00+00:00"


def _trail_with(n, **kw):
    t = AuditTrail()
    for i in range(n):
        t.append(
            actor=kw.get("actor", "agent"),
            action=kw.get("action", "create_work_order"),
            payload={"well": "A-12", "i": i},
            timestamp=TS,
        )
    return t


def test_empty_trail_verifies_vacuously():
    t = AuditTrail()
    assert len(t) == 0
    assert t.verify().ok is True


def test_append_returns_entry_and_grows_trail():
    t = AuditTrail()
    e = t.append(actor="agent", action="recommend", payload={"x": 1}, timestamp=TS)
    assert isinstance(e, AuditEntry)
    assert len(t) == 1
    assert t.entries[0] == e


def test_seq_starts_at_zero_and_increments():
    t = _trail_with(3)
    assert [e.seq for e in t.entries] == [0, 1, 2]


def test_genesis_entry_links_to_genesis_hash():
    t = _trail_with(1)
    assert t.entries[0].prev_hash == GENESIS_HASH


def test_each_entry_links_to_previous_hash():
    t = _trail_with(3)
    e0, e1, e2 = t.entries
    assert e1.prev_hash == e0.entry_hash
    assert e2.prev_hash == e1.entry_hash


def test_entry_hash_is_nonempty_and_unique_per_entry():
    t = _trail_with(3)
    hashes = [e.entry_hash for e in t.entries]
    assert all(len(h) == 64 for h in hashes)
    assert len(set(hashes)) == 3


def test_payload_round_trips():
    t = AuditTrail()
    e = t.append(actor="agent", action="execute", payload={"cost_eur": 500},
                 timestamp=TS)
    assert e.payload == {"cost_eur": 500}


def test_intact_chain_verifies():
    t = _trail_with(5)
    r = t.verify()
    assert isinstance(r, VerifyResult)
    assert r.ok is True
    assert r.broken_seq is None


def test_tampered_payload_breaks_verification():
    t = _trail_with(4)
    tampered = list(t.entries)
    tampered[2] = replace(tampered[2], payload={"well": "EVIL"})
    r = verify_chain(tampered)
    assert r.ok is False
    assert r.broken_seq == 2


def test_deleted_entry_breaks_linkage():
    t = _trail_with(4)
    tampered = list(t.entries)
    del tampered[1]  # now seq jumps 0, 2, 3 and links break
    r = verify_chain(tampered)
    assert r.ok is False


def test_reordered_entries_break_verification():
    t = _trail_with(4)
    e = list(t.entries)
    reordered = [e[0], e[2], e[1], e[3]]
    r = verify_chain(reordered)
    assert r.ok is False


def test_verification_is_deterministic_across_instances():
    # Same inputs -> same chain hashes, so an external verifier can reproduce them.
    a = _trail_with(3)
    b = _trail_with(3)
    assert [e.entry_hash for e in a.entries] == [e.entry_hash for e in b.entries]
