# Contributing to arb-radar-oss

Thank you for helping improve `arb-radar-oss`. Please follow these core rules before submitting changes:

1. **Pure Python Standard Library Only**: Do not add third-party runtime dependencies to `arb_radar_oss/`. Every module must pass the stdlib-only AST check.
2. **Strictly Read-Only**: Never add order execution, automated betting, exchange auth signing, wallet/private-key code, or outbound HTTP `POST` requests.
3. **Exact Deterministic Oracles**: Every pricing, Kelly sizing, or allocation formula must include deterministic unit tests with strict tolerance checks (`<= 1e-9` for floats, `== 0.0` for integer-cent accounting identities).
4. **Local Verification**: Run `pytest -v tests/` and `python -m arb_radar_oss.cli self-test` before opening a pull request.
