NawatCORE V2.2 DEV candidate — additive migration, existing V2.1 database required.
1. Stop local Streamlit. Keep .streamlit/secrets.toml and production backup secrets unchanged.
2. Back up the existing DEV database and app files. Extract ZIP over app folder.
3. Run ONLY migration_v22.sql in DEV SQL Editor. Do not rerun older migrations.
4. python -m streamlit run NawatCoreapp.py
5. Test accessory sale, coffee order, partial preparation, ready, completion, cancellation, payment status, backup and reprint. Do not deploy before tests pass.
Coffee orders reserve existing coffee inventory at creation using V2.1 checkout; insufficient stock blocks orders. Revenue recorded only on completion. Payment status is manually recorded. Existing orders and roasts remain intact. New artwork uses a simplified italic signature; old artwork retained for historical reprints. Pending order preset matching requires exact product/preset name; otherwise manually select correct preset. Cross-customer batch allocation UI, immutable PDF snapshots, sticky navigation, complete mobile validation and automated payment verification are not implemented. Existing direct checkout still supports coffee. Historical contacts are not automatically backfilled beyond V2.1 registration. Python syntax checked; no live DB or browser tests performed.
