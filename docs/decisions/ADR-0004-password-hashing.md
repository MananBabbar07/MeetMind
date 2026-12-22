# ADR-0004: Password Hashing Algorithm

- **Status:** Accepted
- **Context:** User passwords must be stored securely against offline brute-force and GPU cracking attacks.
- **Options considered:**
  - *Argon2id (`argon2-cffi`)* — Pros: PHC winner, memory-hard against GPU/ASIC attacks, supports automatic parameter rehashing checks. Cons: higher memory usage (~64 MiB per concurrent hash).
  - *bcrypt* — Pros: widely deployed. Cons: 72-byte input truncation and less memory-hard than Argon2id.
  - *PBKDF2* — Pros: stdlib available. Cons: weak resistance against modern GPU cracking.
- **Decision:** Use Argon2id via `argon2-cffi` (`time_cost=2`, `memory_cost=65536`, `parallelism=2`) with `check_needs_rehash` on login.
- **Why:** Industry best practice for new password stores with minimal complexity.
- **Consequences:** Login/register allocate 64 MiB per hash operation; parameters can be tuned upward transparently on future logins without breaking existing hashes.
- **Revisit-when:** Load testing shows authentication CPU/RAM saturation (adjust cost parameters or offload to dedicated auth workers).
