# ZYRON Watches

Flask store with Supabase (Postgres and Storage), deployed on Vercel.

1. Supabase: create a project and a **public** Storage bucket named `uploads`.
2. Copy `.env.example` to `.env` and fill it in. Use the Transaction pooler connection string.
3. Local: `pip install -r requirements.txt`, then `python app.py`.
4. Vercel: import the repo and add the same variables plus `HTTPS=1` and `TRUSTED_PROXIES=1`.

Tables are created automatically on first start. Admin panel: `/admin`.
