# GAME SELLER

A Flask website for a gaming-account marketplace. Admins upload listing photos and set every price manually. Customers can request an account or submit a trade-in for manual review.

## Run locally
1. Install Python 3.10 or newer.
2. In this folder run:
   ```bash
   python -m venv venv
   ```
3. Activate the environment:
   - Windows: `venv\Scripts\activate`
   - macOS/Linux: `source venv/bin/activate`
4. Install packages: `pip install -r requirements.txt`
5. Set an admin password and secret key (recommended):
   - macOS/Linux:
     ```bash
     export ADMIN_USERNAME=admin
     export ADMIN_PASSWORD='choose-a-strong-password'
     export SECRET_KEY='a-long-random-secret'
     ```
   - Windows PowerShell:
     ```powershell
     $env:ADMIN_USERNAME="admin"
     $env:ADMIN_PASSWORD="choose-a-strong-password"
     $env:SECRET_KEY="a-long-random-secret"
     ```
6. Start: `python app.py`
7. Visit `http://127.0.0.1:5000`; admin login is at `/admin/login`.

If no environment variables are set, the development fallback login is `admin` / `ChangeMe123!`. Change it before any public deployment.

## Deploy
The included `render.yaml` is a starting point for Render. Create a new Web Service from this folder/repository and configure:
- `ADMIN_USERNAME`
- `ADMIN_PASSWORD` (choose your own strong password)
- `SECRET_KEY` (long random value)

The persistent disk is important: it stores the SQLite database and uploaded account pictures. Persistent disks may require a paid hosting plan; check the host's current pricing and storage rules before deploying. Do not assume a free host will preserve uploaded files or database data.

## Admin
- Open `/admin/login`.
- Add account listings with a picture, game, title, level, emotes, skins, details and price.
- Change listing status to Available, Reserved or Sold.
- Review customer requests and trade-in submissions.
- Enter trade-in values and final balances manually. The website does not calculate or approve any amount automatically.

## Important
Only list, buy, or transfer accounts where the relevant game's publisher permits the transfer. The site is a request and listing manager; it does not itself transfer game accounts or process payments.


## Orders and OPay payments
Customers can submit a buy request from an account page. The admin reviews the request, enters the amount manually, and approves or declines it. OPay details are shown only on an approved order page. Customers submit a transfer reference, and the admin must verify the transfer in OPay before changing the order to Paid or Completed. This website does not receive, hold, or automatically verify funds.

The default OPay details are configured for the seller. To change them, set `OPAY_ACCOUNT_NAME`, `OPAY_ACCOUNT_NUMBER`, and `OPAY_BANK_NAME` as hosting environment variables.
