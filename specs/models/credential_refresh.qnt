// Formal state machine for REQ-CRED-004 (pre-implementation specification).
// Models competing workers, lease acquisition/expiry, conditional write (CAS),
// and out-of-band user reauthorization.
module credential_refresh {
  pure val WORKERS: Set[str] = Set("w1", "w2")

  type Phase = str // "idle" | "locked" | "loaded" | "refreshed" | "done" | "aborted"

  var db_version: int
  var db_expired: bool
  var lock_holder: str // "" when free
  var lease_valid: bool

  var phase: str -> Phase
  var obs_version: str -> int
  var returned_expired: str -> bool
  var stale_overwrite_happened: bool

  action init = all {
    db_version' = 1,
    db_expired' = true,
    lock_holder' = "",
    lease_valid' = false,
    phase' = WORKERS.mapBy(_ => "idle"),
    obs_version' = WORKERS.mapBy(_ => 0),
    returned_expired' = WORKERS.mapBy(_ => false),
    stale_overwrite_happened' = false,
  }

  action acquire_lock(w: str): bool = all {
    phase.get(w) == "idle",
    lock_holder == "",
    lock_holder' = w,
    lease_valid' = true,
    phase' = phase.set(w, "locked"),
    db_version' = db_version,
    db_expired' = db_expired,
    obs_version' = obs_version,
    returned_expired' = returned_expired,
    stale_overwrite_happened' = stale_overwrite_happened,
  }

  action load_under_lock(w: str): bool = all {
    phase.get(w) == "locked",
    obs_version' = obs_version.set(w, db_version),
    if (not(db_expired)) all {
      // Reload saw fresh credentials: return immediately and release if still owner.
      phase' = phase.set(w, "done"),
      returned_expired' = returned_expired.set(w, false),
      lock_holder' = if (lock_holder == w) "" else lock_holder,
      lease_valid' = if (lock_holder == w) false else lease_valid,
    } else all {
      phase' = phase.set(w, "loaded"),
      returned_expired' = returned_expired,
      lock_holder' = lock_holder,
      lease_valid' = lease_valid,
    },
    db_version' = db_version,
    db_expired' = db_expired,
    stale_overwrite_happened' = stale_overwrite_happened,
  }

  action pre_refresh_lease_check(w: str): bool = all {
    phase.get(w) == "loaded",
    if (lock_holder == w and lease_valid) all {
      phase' = phase.set(w, "refreshed"),
      returned_expired' = returned_expired,
    } else all {
      // INV-CRED-02: fail closed on lease loss.
      phase' = phase.set(w, "aborted"),
      returned_expired' = returned_expired,
    },
    db_version' = db_version,
    db_expired' = db_expired,
    lock_holder' = lock_holder,
    lease_valid' = lease_valid,
    obs_version' = obs_version,
    stale_overwrite_happened' = stale_overwrite_happened,
  }

  action post_refresh_cas(w: str): bool = all {
    phase.get(w) == "refreshed",
    if (not(lock_holder == w and lease_valid)) all {
      // Pre-commit lease check aborts before touching the store.
      phase' = phase.set(w, "aborted"),
      db_version' = db_version,
      db_expired' = db_expired,
      returned_expired' = returned_expired,
      stale_overwrite_happened' = stale_overwrite_happened,
    } else if (obs_version.get(w) == db_version) all {
      // Conditional write succeeds only when stored version matches loaded snapshot.
      db_version' = db_version + 1,
      db_expired' = false,
      phase' = phase.set(w, "done"),
      returned_expired' = returned_expired.set(w, false),
      stale_overwrite_happened' = stale_overwrite_happened,
    } else all {
      // CAS failed: reload latest state; never overwrite newer state.
      db_version' = db_version,
      db_expired' = db_expired,
      if (not(db_expired)) all {
        phase' = phase.set(w, "done"),
        returned_expired' = returned_expired.set(w, false),
      } else all {
        phase' = phase.set(w, "aborted"),
        returned_expired' = returned_expired,
      },
      stale_overwrite_happened' = stale_overwrite_happened,
    },
    lock_holder' = if (lock_holder == w) "" else lock_holder,
    lease_valid' = if (lock_holder == w) false else lease_valid,
    obs_version' = obs_version,
  }

  // Adversarial environment events: lease expiry or out-of-band user reauth.
  action lose_lease: bool = all {
    lock_holder != "",
    lease_valid,
    lease_valid' = false,
    lock_holder' = "",
    db_version' = db_version,
    db_expired' = db_expired,
    phase' = phase,
    obs_version' = obs_version,
    returned_expired' = returned_expired,
    stale_overwrite_happened' = stale_overwrite_happened,
  }

  action external_reauth: bool = all {
    db_version' = db_version + 1,
    db_expired' = false,
    lock_holder' = lock_holder,
    lease_valid' = lease_valid,
    phase' = phase,
    obs_version' = obs_version,
    returned_expired' = returned_expired,
    stale_overwrite_happened' = stale_overwrite_happened,
  }

  action step = any {
    nondet w = oneOf(WORKERS)
    any {
      acquire_lock(w),
      load_under_lock(w),
      pre_refresh_lease_check(w),
      post_refresh_cas(w),
    },
    lose_lease,
    external_reauth,
  }

  // INV-CRED-02: No worker ever returns an expired credential.
  val no_expired_return = WORKERS.forall(w => not(returned_expired.get(w)))

  // INV-CRED-03: Conditional persistence never overwrites a newer store version.
  val no_stale_overwrite = not(stale_overwrite_happened)
}
