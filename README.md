# Inventory Management System

Small Flask and SQLite inventory app for maintaining products, searching by name, monitoring low stock, and recording stock-in/out movements.

## Run locally

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5050>. The app creates `inventory.db` and its tables automatically at startup. Set `PORT` to change the port, or set `IMS_DATABASE` to select another SQLite file.

Product stock levels can be changed only through stock in/out. Every movement and balance update is committed as one SQLite transaction. Stock out cannot exceed available inventory. Products with recorded movement history cannot be deleted, preserving transaction records.
