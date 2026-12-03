V2.2.3 DEV — extract over V2.2.2. No new SQL migration. Keep existing secrets.
Navigation: white background, navy/royal blue primary, gray/sky blue secondary.
Roastery: Orders (including reorder suggestions), Labels (Pending Order/Standalone), Roasts (history and standalone recording), Catalog (presets and green inventory).
Coffee completion: fixed dollar discount allocated proportionally across line prices, with six decimal precision to reduce multi-bag rounding differences. Manual prices remain editable. Existing RPC unchanged.
Preparation now reruns after save and retains last PDF for reprint. Approved PDF artwork unchanged.
Validation: Python syntax and archive integrity checked; live Streamlit/Supabase, mobile layout, printer and transaction reconciliation require DEV testing before deployment.
